#!/usr/bin/env python3
"""Distribute one out/<N> <标题>/ publish package through AiToEarn MCP.

Default mode is a dry run: it parses the package, builds one payload per
requested platform (title, body with #topics, cover, images) and prints them
as JSON without touching the network.

With ``--publish`` (alias ``--confirm``) it connects to the AiToEarn MCP
endpoint (Streamable HTTP + OAuth, international site aitoearn.ai by default)
and runs the official publish flow:

    list_channel_platforms -> list_channel_accounts
      -> create the platform's publish flow -> publish_channel_task_now
      -> list_channel_publish_records

Every published row is appended to ``out/发布登记.md``.

Channels are never hard-coded: platforms and accounts are whatever the
authorized MCP connection returns at runtime. The bearer token is read from
``AITOEARN_MCP_TOKEN`` and is never written to disk.

Exit codes: 0 success, 2 usage/package error, 3 MCP/auth error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

DEFAULT_ENDPOINT = "https://aitoearn.ai/api/ai/agent/mcp"
ENDPOINT_ENV = "AITOEARN_MCP_URL"
TOKEN_ENV = "AITOEARN_MCP_TOKEN"
REGISTRY_NAME = "发布登记.md"
REGISTRY_HEADER = "| 日期 | 篇目 | 平台 | 链接 | 状态 |\n|---|---|---|---|---|\n"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
SKIP_TAGS = {"script", "style", "svg", "noscript", "figcaption", "template"}
PREFERRED_MODE_WORDS = ("post", "text", "image", "photo", "article", "note", "thread")
EXCLUDED_MODE_WORDS = ("reel", "story", "video", "short")


class PackageError(Exception):
    """The publish package cannot be read or lacks required content."""


class McpError(RuntimeError):
    """The AiToEarn MCP call failed."""


class McpAuthError(McpError):
    """OAuth authorization is missing, expired, or rejected."""


class PublishError(RuntimeError):
    """A live publish step could not be completed."""


def _clean(text: str) -> str:
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


class _BodyParser(HTMLParser):
    """Collect plain-text blocks and local images from an article body."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self.images: list[tuple[str, str]] = []
        self._buffer: list[str] = []
        self._skip = 0
        self._prefix = ""
        self._cells: list[str] = []
        self._cell: list[str] | None = None

    def _flush(self) -> None:
        text = _clean("".join(self._buffer))
        self._buffer = []
        prefix = self._prefix
        self._prefix = ""
        if text:
            self.blocks.append(prefix + text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag in ("h2", "h3", "h4", "h5", "h6"):
            self._flush()
            level = max(2, min(int(tag[1]), 4))
            self._prefix = "#" * level + " "
            self._buffer = []
        elif tag in ("p", "blockquote"):
            self._flush()
        elif tag == "li":
            self._flush()
            self._prefix = "- "
        elif tag == "tr":
            self._flush()
            self._cells = []
        elif tag in ("td", "th"):
            self._cell = []
        elif tag == "br":
            self._buffer.append("\n")
        elif tag == "img":
            attrs_map = {name.lower(): (value or "") for name, value in attrs}
            src = attrs_map.get("src", "").strip()
            if src:
                self.images.append((src, attrs_map.get("alt", "").strip()))

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
            return
        if self._skip:
            return
        if tag in ("td", "th") and self._cell is not None:
            self._cells.append(_clean("".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._cells:
            self._flush()
            self.blocks.append(" | ".join(self._cells))
            self._cells = []
        elif tag in ("p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "div", "section"):
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._cell is not None:
            self._cell.append(data)
            return
        self._buffer.append(data)


class _HeadParser(HTMLParser):
    """Collect <title>, meta description/keywords and the first <h1>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.h1 = ""
        self.meta: dict[str, str] = {}
        self.ld_json: list[str] = []
        self._in_title = False
        self._in_h1 = False
        self._in_ld = False
        self._buf: list[str] = []
        self._ld_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = {name.lower(): (value or "") for name, value in attrs}
        if tag == "title":
            self._in_title = True
            self._buf = []
        elif tag == "h1" and not self.h1:
            self._in_h1 = True
            self._buf = []
        elif tag == "meta":
            key = attrs_map.get("name") or attrs_map.get("property") or ""
            if key and "content" in attrs_map:
                self.meta[key.lower()] = attrs_map["content"]
        elif tag == "script" and attrs_map.get("type", "").lower() == "application/ld+json":
            self._in_ld = True
            self._ld_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._in_title:
            self.title = _clean("".join(self._buf))
            self._in_title = False
        elif tag == "h1" and self._in_h1:
            self.h1 = _clean("".join(self._buf))
            self._in_h1 = False
        elif tag == "script" and self._in_ld:
            self.ld_json.append("".join(self._ld_buf))
            self._in_ld = False

    def handle_data(self, data: str) -> None:
        if self._in_title or self._in_h1:
            self._buf.append(data)
        elif self._in_ld:
            self._ld_buf.append(data)


def normalize_topics(values: list[str] | None) -> list[str]:
    """Strip leading #, trim, drop empties, preserve order, dedupe."""
    topics: list[str] = []
    for raw in values or []:
        for part in re.split(r"[,，\n]", raw):
            tag = part.strip().lstrip("#").strip()
            if tag and tag not in topics:
                topics.append(tag)
    return topics


def _keywords_from_jsonld(blobs: list[str]) -> list[str]:
    found: list[str] = []
    for blob in blobs:
        try:
            data = json.loads(blob)
        except ValueError:
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                keywords = node.get("keywords")
                if isinstance(keywords, str):
                    found.extend(re.findall(r"[^,，]+", keywords))
                elif isinstance(keywords, list):
                    found.extend(str(k) for k in keywords)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    return found


@dataclass
class Package:
    directory: Path
    title: str
    summary: str
    body: str
    topics: list[str]
    cover: str | None
    images: list[str]
    html_name: str


def _pick_html(directory: Path) -> Path:
    candidates = sorted(p for p in directory.glob("*.html") if p.is_file() and not p.name.startswith("~"))
    if not candidates:
        raise PackageError(f"{directory} 里没有 .html 文件，不是有效的发布包")
    name = directory.name
    titled = name.split(" ", 1)[1] if " " in name else name
    for candidate in candidates:
        if candidate.stem == titled:
            return candidate
    return candidates[0]


def load_package(directory: str | Path) -> Package:
    directory = Path(directory)
    if not directory.is_dir():
        raise PackageError(f"发布包不存在：{directory}")
    html_path = _pick_html(directory)
    raw = html_path.read_text(encoding="utf-8", errors="replace")

    head = _HeadParser()
    head.feed(raw)
    if head.h1:
        title = head.h1
    elif head.title:
        title = head.title
    else:
        title = directory.name.split(" ", 1)[1] if " " in directory.name else directory.name

    start = re.search(r"<!--\s*bs-body:start\s*-->", raw, re.IGNORECASE)
    end = re.search(r"<!--\s*bs-body:end\s*-->", raw, re.IGNORECASE)
    if start:
        body_html = raw[start.end(): end.start() if end and end.start() > start.end() else len(raw)]
    else:
        article = re.search(r"<article\b[^>]*>(.*?)</article>", raw, re.IGNORECASE | re.DOTALL)
        body_html = article.group(1) if article else raw

    body_parser = _BodyParser()
    body_parser.feed(body_html)
    body_parser._flush()
    body = _clean("\n\n".join(body_parser.blocks))
    if not body:
        raise PackageError(f"{html_path.name} 里找不到正文")

    summary = (
        head.meta.get("description")
        or head.meta.get("og:description")
        or head.meta.get("twitter:description")
        or ""
    ).strip()
    topics = normalize_topics(
        _keywords_from_jsonld(head.ld_json) + re.findall(r"[^,，]+", head.meta.get("keywords", ""))
    )

    images: list[str] = []
    for src in re.findall(r"<img\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)[\"']", raw, re.IGNORECASE):
        src = src.strip()
        if re.match(r"^(?:https?:)?//", src) or src.startswith("data:"):
            continue
        rel = src.replace("\\", "/")
        if rel not in images and (directory / rel).is_file():
            images.append(rel)
    if not images:
        picture_dir = directory / "图片"
        if picture_dir.is_dir():
            images = [
                f"图片/{p.name}"
                for p in sorted(picture_dir.iterdir())
                if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES
            ]

    cover = next((img for img in images if Path(img).name.startswith("01-")), None)
    if cover is None:
        cover = next((img for img in images if "封面" in Path(img).name), None)
    if cover is None and images:
        cover = images[0]

    return Package(directory, title, summary, body, topics, cover, images, html_path.name)


def build_payload(package: Package, platform: str | None = None, topics: list[str] | None = None) -> dict[str, Any]:
    tags = normalize_topics(topics if topics is not None else package.topics)
    body = package.body.strip()
    missing = [f"#{tag}" for tag in tags if f"#{tag}" not in body]
    if missing:
        body = body + "\n\n" + " ".join(missing)
    return {
        "platform": platform or "generic",
        "package": package.directory.name,
        "title": package.title,
        "summary": package.summary,
        "body": body,
        "topics": [f"#{tag}" for tag in tags],
        "cover": package.cover,
        "images": list(package.images),
    }


# ---------------------------------------------------------------------------
# Streamable HTTP MCP client (stdlib only)
# ---------------------------------------------------------------------------


def _parse_sse(text: str, want_id: Any = None) -> dict[str, Any] | None:
    messages: list[dict[str, Any]] = []
    data_lines: list[str] = []
    for line in text.splitlines():
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
        elif not line.strip() and data_lines:
            payload = "\n".join(data_lines)
            data_lines = []
            try:
                messages.append(json.loads(payload))
            except ValueError:
                continue
    if data_lines:
        try:
            messages.append(json.loads("\n".join(data_lines)))
        except ValueError:
            pass
    for message in messages:
        if want_id is not None and message.get("id") == want_id:
            return message
    for message in reversed(messages):
        if "result" in message or "error" in message:
            return message
    return None


def _decode_tool_result(result: dict[str, Any]) -> Any:
    if result.get("isError"):
        detail = result.get("content") or result.get("structuredContent") or result
        raise McpError(f"MCP 工具返回错误：{_summarize(detail)}")
    structured = result.get("structuredContent")
    if isinstance(structured, (dict, list)) and structured:
        return structured
    texts = [
        item.get("text", "")
        for item in result.get("content", [])
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    joined = "\n".join(t for t in texts if t).strip()
    if not joined:
        return {}
    try:
        return json.loads(joined)
    except ValueError:
        return {"text": joined}


def _summarize(value: Any, limit: int = 400) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…"


class McpHttpClient:
    """Minimal Streamable HTTP JSON-RPC client for an OAuth-authorized MCP."""

    def __init__(self, endpoint: str = DEFAULT_ENDPOINT, token: str | None = None, timeout: int = 90) -> None:
        self.endpoint = endpoint
        self.token = token
        self.timeout = timeout
        self.session_id: str | None = None
        self.protocol_version: str | None = None
        self.tools: list[dict[str, Any]] | None = None
        self._id = 0

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        if self.protocol_version:
            headers["MCP-Protocol-Version"] = self.protocol_version
        return headers

    def _post(self, message: dict[str, Any]) -> dict[str, Any] | None:
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(message).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                content_type = response.headers.get("Content-Type", "")
                session_id = response.headers.get("Mcp-Session-Id")
                if session_id:
                    self.session_id = session_id
                raw = response.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise McpAuthError(
                    f"AiToEarn MCP 需要 OAuth 授权（HTTP {exc.code}）。"
                    "请在 MCP 宿主里重新授权后再运行，详见 docs/AITOEARN.md。"
                ) from None
            raise McpError(f"AiToEarn MCP HTTP {exc.code}：{self.endpoint}") from None
        except urllib.error.URLError as exc:
            raise McpError(f"无法连接 AiToEarn MCP（{self.endpoint}）：{exc.reason}") from None
        if not raw:
            return None
        text = raw.decode("utf-8", errors="replace")
        want_id = message.get("id")
        if "text/event-stream" in content_type.lower():
            return _parse_sse(text, want_id)
        try:
            return json.loads(text)
        except ValueError as exc:
            raise McpError(f"AiToEarn MCP 返回了无法解析的响应：{exc}") from None

    def _request(self, method: str, params: dict[str, Any] | None = None) -> Any:
        self._id += 1
        message: dict[str, Any] = {"jsonrpc": "2.0", "id": self._id, "method": method}
        if params is not None:
            message["params"] = params
        response = self._post(message)
        if response is None:
            raise McpError(f"AiToEarn MCP 对 {method} 返回了空响应")
        error = response.get("error")
        if error:
            code = error.get("code") if isinstance(error, dict) else None
            detail = error.get("message") if isinstance(error, dict) else _summarize(error)
            if code == -32001 or "unauthorized" in str(detail).lower():
                raise McpAuthError(f"AiToEarn MCP OAuth 授权无效或过期：{detail}")
            raise McpError(f"AiToEarn MCP {method} 失败：{detail}")
        return response.get("result")

    def _notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        message: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self._post(message)

    def initialize(self) -> None:
        result = self._request(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "opengeo-aitoearn-publish", "version": "1.0"},
            },
        )
        self.protocol_version = (result or {}).get("protocolVersion") or "2025-06-18"
        self._notify("notifications/initialized")

    def list_tools(self) -> list[dict[str, Any]]:
        if self.tools is not None:
            return self.tools
        tools: list[dict[str, Any]] = []
        cursor: str | None = None
        while True:
            result = self._request("tools/list", {"cursor": cursor} if cursor else {}) or {}
            tools.extend(tool for tool in result.get("tools", []) if isinstance(tool, dict))
            cursor = result.get("nextCursor")
            if not cursor:
                break
        self.tools = tools
        return tools

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        result = self._request("tools/call", {"name": name, "arguments": arguments or {}})
        return _decode_tool_result(result or {})


# ---------------------------------------------------------------------------
# Payload -> MCP argument mapping (driven by the live tool schema)
# ---------------------------------------------------------------------------


def _items(payload: Any, *keys: str) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
        if "data" in payload:
            return _items(payload["data"], *keys)
    return []


def _first(obj: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in obj and obj[key] not in (None, "", [], {}):
            return obj[key]
    return None


def _platform_slug(item: dict[str, Any]) -> str:
    value = _first(item, "platform", "platformCode", "code", "slug", "value", "platformId", "id", "name")
    if isinstance(value, dict):
        value = _first(value, "code", "platform", "id", "name")
    return str(value) if value is not None else ""


def _account_platform(account: dict[str, Any]) -> str:
    value = _first(account, "platform", "platformCode", "code")
    if isinstance(value, dict):
        value = _first(value, "code", "platform", "id", "name")
    return str(value) if value is not None else ""


def _account_id(account: dict[str, Any]) -> str:
    value = _first(account, "accountId", "account_id", "id", "uid", "channelAccountId")
    if isinstance(value, dict):
        value = _first(value, "id", "accountId")
    return str(value) if value is not None else ""


def _account_usable(account: dict[str, Any]) -> bool:
    status = _first(account, "status", "state", "accountStatus")
    if isinstance(status, bool):
        return status
    text = str(status).lower() if status is not None else ""
    if any(word in text for word in ("offline", "expired", "invalid", "disabled", "unauthor", "error", "离线", "失效")):
        return False
    online = account.get("isOnline")
    if isinstance(online, bool) and not online:
        return False
    return True


def _account_label(account: dict[str, Any]) -> str:
    return str(_first(account, "nickname", "name", "accountName", "username", "title") or _account_id(account))


def _schema_props(tool: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    schema = tool.get("inputSchema") or {}
    props = schema.get("properties") if isinstance(schema, dict) else None
    required = schema.get("required") if isinstance(schema, dict) else None
    return (props if isinstance(props, dict) else {}), (required if isinstance(required, list) else [])


def _upload_local_media(client: Any, tool_map: dict[str, Any], path: Path) -> str:
    """Upload one local file through request_file_upload + confirm_file_upload."""
    if "request_file_upload" not in tool_map:
        raise PublishError(
            "当前 AiToEarn 连接没有 request_file_upload，无法把本地图片变成公网地址；"
            "请先在 AiToEarn 宿主里上传素材，或换用带素材上传工具的连接。"
        )
    props, required = _schema_props(tool_map["request_file_upload"])
    data = path.read_bytes()
    mime = {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}.get(path.suffix.lower(), "image/jpeg")
    args: dict[str, Any] = {}
    for name in required or list(props):
        lowered = name.lower()
        if "name" in lowered:
            args[name] = path.name
        elif "size" in lowered or "length" in lowered:
            args[name] = len(data)
        elif "mime" in lowered or "type" in lowered:
            args[name] = mime
        elif "biz" in lowered or "scene" in lowered or "purpose" in lowered:
            continue
        elif name in required:
            raise PublishError(f"request_file_upload 的必填参数 {name} 无法自动填写")
    uploaded = client.call_tool("request_file_upload", args)
    upload_url = _first(uploaded, "uploadUrl", "url", "signedUrl") if isinstance(uploaded, dict) else None
    asset_id = _first(uploaded, "assetId", "asset_id", "id") if isinstance(uploaded, dict) else None
    if not upload_url or not asset_id:
        raise PublishError("request_file_upload 没有返回 assetId 或上传地址")
    headers = _first(uploaded, "requiredHeaders", "headers") if isinstance(uploaded, dict) else None
    method = (_first(uploaded, "httpMethod", "method") if isinstance(uploaded, dict) else None) or "PUT"
    put_headers = {str(k): str(v) for k, v in (headers or {}).items()} if isinstance(headers, dict) else {}
    put_headers.setdefault("Content-Type", mime)
    request = urllib.request.Request(str(upload_url), data=data, headers=put_headers, method=str(method).upper())
    try:
        with urllib.request.urlopen(request, timeout=client.timeout if hasattr(client, "timeout") else 90) as response:
            response.read()
    except urllib.error.URLError as exc:
        raise PublishError(f"上传 {path.name} 到签名地址失败：{exc}") from None
    confirmed = client.call_tool("confirm_file_upload", {"assetId": asset_id})
    url = None
    if isinstance(confirmed, dict):
        url = _first(confirmed, "url", "fileUrl", "assetUrl", "publicUrl")
        if isinstance(url, dict):
            url = _first(url, "url", "httpUrl")
    elif isinstance(confirmed, str):
        url = confirmed
    if not url:
        raise PublishError(f"{path.name} 上传后 confirm_file_upload 没有返回 URL")
    return str(url)


def _create_tool_for(
    platform_item: dict[str, Any],
    slug: str,
    tool_names: dict[str, Any],
    details_text: str,
) -> str:
    candidates: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            if value in tool_names:
                candidates.append(value)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    walk(platform_item)
    for name in re.findall(r"\bcreate_[A-Za-z0-9_]+\b", details_text or ""):
        if name in tool_names and name not in candidates:
            candidates.append(name)
    if not candidates:
        for name in tool_names:
            if name.startswith("create_") and slug and slug.lower() in name.lower():
                candidates.append(name)
    create = [name for name in candidates if name.startswith("create_")]
    if not create:
        raise PublishError(f"平台 {slug or '?'} 没有可用的 create_* 发布工具")
    for name in create:
        lowered = name.lower()
        if any(word in lowered for word in PREFERRED_MODE_WORDS) and not any(
            word in lowered for word in EXCLUDED_MODE_WORDS
        ):
            return name
    return create[0]


def _build_create_args(
    schema_tool: dict[str, Any],
    payload: dict[str, Any],
    media_urls: list[str],
    cover_url: str | None,
    account_id: str | None = None,
    platform: str | None = None,
) -> dict[str, Any]:
    props, required = _schema_props(schema_tool)
    args: dict[str, Any] = {}

    def pick(spec: Any) -> str | None:
        if not isinstance(spec, dict):
            return None
        typ = spec.get("type")
        if isinstance(typ, list):
            typ = next((t for t in typ if t != "null"), None)
        return typ

    for name, spec in props.items():
        lowered = name.lower()
        typ = pick(spec)
        is_array = typ == "array" or "items" in (spec or {})
        if "video" in lowered:
            continue
        if lowered in ("content_category", "is_ai_generated", "is_aigc", "made_with_ai", "containsSyntheticMedia".lower()):
            continue
        if "account" in lowered and account_id:
            args[name] = [account_id] if is_array else account_id
        elif "platform" in lowered and platform:
            args[name] = [platform] if is_array else platform
        elif "title" in lowered:
            args[name] = payload["title"]
        elif any(word in lowered for word in ("body", "content", "desc", "caption", "text", "copy")):
            args[name] = payload["body"]
        elif any(word in lowered for word in ("cover", "poster", "thumb")):
            if cover_url:
                args[name] = [cover_url] if is_array else cover_url
        elif any(word in lowered for word in ("img", "image", "media", "pic", "photo", "asset", "file", "url")):
            if media_urls:
                args[name] = media_urls if is_array or len(media_urls) > 1 else media_urls[0]
    missing_required = [name for name in required if name not in args]
    if missing_required:
        raise PublishError(f"发布工具必填参数 {', '.join(missing_required)} 未能从发布包映射")
    return args


def _build_publish_now_args(schema_tool: dict[str, Any] | None, flow_id: str | None, task_ids: list[str]) -> dict[str, Any]:
    if not schema_tool:
        return {"taskId": task_ids[0]} if task_ids else {"flowId": flow_id}
    props, required = _schema_props(schema_tool)
    args: dict[str, Any] = {}
    keys = list(props) if props else ["taskId"]
    for name in keys:
        lowered = name.lower()
        spec = props.get(name) if props else {}
        is_array = isinstance(spec, dict) and (spec.get("type") == "array" or "items" in spec)
        if "task" in lowered:
            value = task_ids if is_array else (task_ids[0] if task_ids else None)
        elif "flow" in lowered:
            value = [flow_id] if is_array and flow_id else flow_id
        else:
            continue
        if value:
            args[name] = value
    if not args and task_ids:
        args["taskId"] = task_ids[0]
    if not args and flow_id:
        args["flowId"] = flow_id
    return args


def _extract_flow(result: Any) -> tuple[str | None, list[str]]:
    flow_id: str | None = None
    task_ids: list[str] = []

    def walk(value: Any) -> None:
        nonlocal flow_id
        if isinstance(value, dict):
            for key, item in value.items():
                lowered = key.lower()
                if lowered in ("flowid", "flow_id") and isinstance(item, (str, int)) and not flow_id:
                    flow_id = str(item)
                elif lowered in ("taskid", "task_id") and isinstance(item, (str, int)):
                    sid = str(item)
                    if sid not in task_ids:
                        task_ids.append(sid)
                else:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(result)
    return flow_id, task_ids


def _extract_record(payload: Any, flow_id: str | None, task_ids: list[str]) -> dict[str, Any] | None:
    records = _items(payload, "list", "records", "items", "data")

    def matches(record: dict[str, Any]) -> bool:
        text = json.dumps(record, ensure_ascii=False)
        if flow_id and flow_id in text:
            return True
        return any(task_id in text for task_id in task_ids)

    for record in records:
        if matches(record):
            return record
    return records[0] if len(records) == 1 else None


def _record_link(record: dict[str, Any] | None) -> str:
    if not record:
        return ""
    for key in ("url", "link", "workUrl", "publishUrl", "videoUrl", "postUrl", "shareUrl", "linkUrl"):
        value = _first(record, key)
        if isinstance(value, str) and value.startswith("http"):
            return value
    lowered = json.dumps(record, ensure_ascii=False)
    match = re.search(r"https?://[^\s\"'<>]+", lowered)
    return match.group(0) if match else ""


def _record_status(record: dict[str, Any] | None, fallback: str = "已提交") -> str:
    if not record:
        return fallback
    for key in ("status", "state", "publishStatus", "taskStatus", "statusName"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, int):
            return str(value)
    return fallback


def _platform_details(client: Any, tool_map: dict[str, Any], slug: str, fallback: str) -> str:
    if "get_channel_platform" not in tool_map:
        return fallback
    tool = tool_map["get_channel_platform"]
    props, _required = _schema_props(tool)
    key = next((name for name in props if "platform" in name.lower()), "platform")
    try:
        detail = client.call_tool("get_channel_platform", {key: slug})
    except McpError:
        return fallback
    if isinstance(detail, dict):
        for field_name in ("markdown", "content", "text", "guide", "description"):
            value = detail.get(field_name)
            if isinstance(value, str) and value:
                return value
        return json.dumps(detail, ensure_ascii=False)
    return str(detail)


def publish(
    package: Package,
    *,
    client: Any,
    platforms: list[str] | None = None,
    topics: list[str] | None = None,
    log: Any = print,
) -> list[dict[str, str]]:
    """Run the live publish flow against an MCP client and return registry rows."""
    client.initialize()
    tool_map = {tool.get("name"): tool for tool in client.list_tools() if tool.get("name")}
    for required_tool in ("list_channel_platforms", "list_channel_accounts", "publish_channel_task_now", "list_channel_publish_records"):
        if required_tool not in tool_map:
            raise PublishError(f"当前 AiToEarn 连接缺少工具 {required_tool}")

    platform_payload = client.call_tool("list_channel_platforms", {})
    platform_items = _items(platform_payload, "list", "platforms")
    account_payload = client.call_tool("list_channel_accounts", {})
    account_items = _items(account_payload, "list", "accounts")

    wanted = [p.strip().lower() for p in (platforms or []) if p and p.strip()]
    selected: list[tuple[str, dict[str, Any]]] = []
    for item in platform_items:
        slug = _platform_slug(item)
        if wanted and slug.lower() not in wanted:
            continue
        selected.append((slug, item))
    if wanted:
        found = {slug.lower() for slug, _ in selected}
        unknown = [p for p in wanted if p not in found]
        if unknown:
            log(f"[warn] list_channel_platforms 没有返回这些平台，已跳过：{', '.join(unknown)}")
    if not selected:
        raise PublishError("list_channel_platforms 没有返回可发布的平台")

    rows: list[dict[str, str]] = []
    for slug, item in selected:
        accounts = [a for a in account_items if _account_platform(a).lower() == slug.lower()]
        usable = [a for a in accounts if _account_usable(a)]
        if not usable:
            rows.append(_row(package, slug, "", "未发布：无可用账号"))
            log(f"[skip] {slug}：没有可用的已授权账号")
            continue
        accounts = [usable[0]] if len(usable) >= 1 else []
        payload = build_payload(package, slug, topics)
        details = _platform_details(client, tool_map, slug, "")
        try:
            create_tool = _create_tool_for(item, slug, tool_map, details)
        except PublishError as exc:
            rows.append(_row(package, slug, "", f"失败：{exc}"))
            log(f"[error] {slug}：{exc}")
            continue

        account = accounts[0]
        media_urls: list[str] = []
        cover_url: str | None = None
        try:
            for rel in payload["images"]:
                url = _upload_local_media(client, tool_map, package.directory / rel)
                media_urls.append(url)
                if rel == payload["cover"]:
                    cover_url = url
        except (PublishError, McpError) as exc:
            rows.append(_row(package, slug, "", f"失败：{exc}"))
            log(f"[error] {slug}：{exc}")
            continue
        if not cover_url and media_urls:
            cover_url = media_urls[0]

        create_args = _build_create_args(
            tool_map[create_tool], payload, media_urls, cover_url, _account_id(account), slug
        )
        log(f"[publish] {slug} / {_account_label(account)} → {create_tool}")
        try:
            flow = client.call_tool(create_tool, create_args)
            flow_id, task_ids = _extract_flow(flow)
            publish_args = _build_publish_now_args(tool_map.get("publish_channel_task_now"), flow_id, task_ids)
            client.call_tool("publish_channel_task_now", publish_args)
            record_payload: Any = {}
            if flow_id or task_ids:
                record_args = {}
                record_props, _ = _schema_props(tool_map["list_channel_publish_records"])
                for name in (record_props or {"flowId": {}, "taskId": {}}):
                    lowered = name.lower()
                    if "flow" in lowered and flow_id:
                        record_args[name] = flow_id
                    elif "task" in lowered and task_ids:
                        scope = (record_props or {}).get(name, {})
                        record_args[name] = task_ids if isinstance(scope, dict) and scope.get("type") == "array" else task_ids[0]
                if not record_args:
                    record_args = {"flowId": flow_id} if flow_id else {"taskId": task_ids[0]}
                record_payload = client.call_tool("list_channel_publish_records", record_args)
            record = _extract_record(record_payload, flow_id, task_ids)
            link = _record_link(record)
            status = _record_status(record)
            rows.append(_row(package, slug, link, status))
            log(f"[ok] {slug}：{status} {link}".rstrip())
        except (PublishError, McpError) as exc:
            rows.append(_row(package, slug, "", f"失败：{exc}"))
            log(f"[error] {slug}：{exc}")
    return rows


def _row(package: Package, platform: str, link: str, status: str, date: str | None = None) -> dict[str, str]:
    return {
        "date": date or dt.date.today().isoformat(),
        "item": package.directory.name,
        "platform": platform,
        "link": link or "-",
        "status": status.replace("|", "/").replace("\n", " "),
    }


def _escape_cell(value: str) -> str:
    return value.replace("|", "/").replace("\n", " ").strip()


def add_registry_rows(registry_path: Path, rows: list[dict[str, str]]) -> None:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    if registry_path.exists():
        text = registry_path.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            text += "\n"
    else:
        text = "# 发布登记\n\n" + REGISTRY_HEADER
    for row in rows:
        cells = [_escape_cell(row.get(key, "")) for key in ("date", "item", "platform", "link", "status")]
        line = "| " + " | ".join(cells) + " |\n"
        if line not in text:
            text += line
    registry_path.write_text(text, encoding="utf-8")


def _split_csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", help="发布包目录，例如 out/9 轮椅尺寸怎么量")
    parser.add_argument("--platforms", help="目标平台代号，逗号分隔；省略则 dry-run 只打印通用 payload，publish 时取 MCP 返回的全部平台")
    parser.add_argument("--topics", help="覆盖发布包自带的话题，逗号分隔，不带 #")
    parser.add_argument("--publish", "--confirm", dest="live", action="store_true", help="真正调用 AiToEarn MCP 发帖（默认只 dry-run 打印 payload）")
    parser.add_argument("--endpoint", default=os.environ.get(ENDPOINT_ENV, DEFAULT_ENDPOINT), help=f"AiToEarn MCP 地址（默认 {DEFAULT_ENDPOINT}）")
    parser.add_argument("--registry", help="发布登记文件路径（默认 out/发布登记.md）")
    args = parser.parse_args(argv)

    try:
        package = load_package(args.package)
    except PackageError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 2

    override_topics = _split_csv(args.topics) if args.topics else None
    platforms = _split_csv(args.platforms)

    if not args.live:
        previews = [build_payload(package, slug, override_topics) for slug in (platforms or [None])]
        print(json.dumps({"dry_run": True, "endpoint": args.endpoint, "payloads": previews}, ensure_ascii=False, indent=2))
        return 0

    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        print(
            f"[error] 缺少 {TOKEN_ENV}：请先在 MCP 宿主完成 AiToEarn OAuth 授权，并把令牌放进环境变量 "
            f"{TOKEN_ENV}（不要写进仓库）。见 docs/AITOEARN.md。",
            file=sys.stderr,
        )
        return 3

    client = McpHttpClient(endpoint=args.endpoint, token=token)
    try:
        rows = publish(package, client=client, platforms=platforms or None, topics=override_topics)
    except McpAuthError as exc:
        print(f"[auth] {exc}", file=sys.stderr)
        return 3
    except (McpError, PublishError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 3

    registry = Path(args.registry) if args.registry else package.directory.parent / REGISTRY_NAME
    add_registry_rows(registry, rows)
    print(json.dumps({"published": rows, "registry": str(registry)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
