"""Offline regressions for scripts/aitoearn_publish.py.

The script posts to social platforms, so the properties worth pinning are the
quiet ones: dry-run is the default and never touches the network, topics are
normalised without duplicating hashtags, the live flow runs the official tool
sequence in order, and every live result lands in out/发布登记.md.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_publisher():
    name = "aitoearn_publish_under_test"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "aitoearn_publish.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


publisher = _load_publisher()


HTML = """<!DOCTYPE html>
<html lang="zh"><head>
<meta charset="UTF-8">
<title>页面标题不优先</title>
<meta name="description" content="一句话摘要">
<script type="application/ld+json">{"@type":"BlogPosting","keywords":"轮椅, 座宽, 选购"}</script>
</head><body><article>
<header><h1>量轮椅的四个数</h1></header>
<figure class="hero"><img src="图片/01-封面.jpg" alt="封面"></figure>
<!--bs-body:start-->
<p>第一段正文。</p>
<h2>怎么量</h2>
<p>量臀宽<strong>加两厘米</strong>。</p>
<ul><li>座宽</li><li>座深</li></ul>
<figure><img src="图片/02-座宽座深.jpg" alt="示意图"><figcaption>示意图，不进正文</figcaption></figure>
<table><tr><th>项目</th><th>数值</th></tr><tr><td>座宽</td><td>40</td></tr></table>
<!--bs-body:end-->
</article></body></html>
"""


def make_package(root: Path, name: str = "9 轮椅尺寸怎么量") -> Path:
    package = root / name
    pictures = package / "图片"
    pictures.mkdir(parents=True)
    (package / f"{name.split(' ', 1)[1]}.html").write_text(HTML, encoding="utf-8")
    (pictures / "01-封面.jpg").write_bytes(b"cover")
    (pictures / "02-座宽座深.jpg").write_bytes(b"body")
    return package


def test_load_package_extracts_title_body_topics_cover_and_images(tmp_path):
    package = publisher.load_package(make_package(tmp_path))
    assert package.title == "量轮椅的四个数"
    assert package.summary == "一句话摘要"
    assert package.topics == ["轮椅", "座宽", "选购"]
    assert package.cover == "图片/01-封面.jpg"
    assert package.images == ["图片/01-封面.jpg", "图片/02-座宽座深.jpg"]
    assert "第一段正文。" in package.body
    assert "## 怎么量" in package.body
    assert "- 座宽" in package.body
    assert "项目 | 数值" in package.body
    assert "示意图，不进正文" not in package.body
    assert "图片/" not in package.body


def test_load_package_rejects_directory_without_html(tmp_path):
    empty = tmp_path / "1 空目录"
    empty.mkdir()
    with pytest.raises(publisher.PackageError):
        publisher.load_package(empty)


def test_build_payload_normalises_topics_and_never_doubles_hashtags(tmp_path):
    package = publisher.load_package(make_package(tmp_path))
    payload = publisher.build_payload(package, "instagram", ["#轮椅", "座宽 ", "轮椅", ""])
    assert payload["topics"] == ["#轮椅", "#座宽"]
    assert payload["body"].count("#轮椅") == 1
    assert payload["body"].count("#座宽") == 1
    assert payload["body"].endswith("#轮椅 #座宽")
    # the package's own hashtags were overridden, so they are absent
    assert "#选购" not in payload["body"]


def test_dry_run_is_default_and_never_opens_the_network(tmp_path, monkeypatch, capsys):
    package = make_package(tmp_path)
    package_dir = tmp_path / "out" / package.name
    package_dir.parent.mkdir()
    package.rename(package_dir)

    def boom(*_args, **_kwargs):
        raise AssertionError("dry-run must not perform network calls")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    code = publisher.main([str(package_dir), "--platforms", "x,instagram"])
    assert code == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["dry_run"] is True
    assert printed["endpoint"] == publisher.DEFAULT_ENDPOINT
    assert [item["platform"] for item in printed["payloads"]] == ["x", "instagram"]
    assert printed["payloads"][0]["title"] == "量轮椅的四个数"
    assert printed["payloads"][0]["cover"] == "图片/01-封面.jpg"


def test_dry_run_without_platforms_prints_one_generic_payload(tmp_path, capsys):
    package_dir = make_package(tmp_path)
    assert publisher.main([str(package_dir)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert [item["platform"] for item in printed["payloads"]] == ["generic"]


def test_publish_refuses_without_oauth_token(monkeypatch, tmp_path, capsys):
    package_dir = make_package(tmp_path)
    monkeypatch.delenv(publisher.TOKEN_ENV, raising=False)
    code = publisher.main([str(package_dir), "--publish"])
    assert code == 3
    err = capsys.readouterr().err
    assert publisher.TOKEN_ENV in err
    assert "docs/AITOEARN.md" in err


def test_parse_sse_returns_the_response_matching_the_request_id():
    stream = (
        'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/progress","params":{}}\n\n'
        ': keep-alive\n\n'
        'data: {"jsonrpc":"2.0","id":7,"result":{"ok":true}}\n\n'
    )
    assert publisher._parse_sse(stream, 7)["result"] == {"ok": True}
    assert publisher._parse_sse(stream, 8)["id"] == 7


def test_add_registry_rows_creates_header_and_is_idempotent(tmp_path):
    registry = tmp_path / "out" / "发布登记.md"
    rows = [{"date": "2026-12-28", "item": "9 轮椅尺寸怎么量", "platform": "demo", "link": "https://example.test/p/1", "status": "published"}]
    publisher.add_registry_rows(registry, rows)
    publisher.add_registry_rows(registry, rows)
    text = registry.read_text(encoding="utf-8")
    assert text.startswith("# 发布登记")
    assert "| 日期 | 篇目 | 平台 | 链接 | 状态 |" in text
    assert text.count("| 2026-12-28 | 9 轮椅尺寸怎么量 | demo | https://example.test/p/1 | published |") == 1


def test_create_tool_selection_prefers_post_and_skips_reel():
    tools = {
        "create_demo_reel_publish_flow": {},
        "create_demo_post_publish_flow": {},
        "list_channel_platforms": {},
    }
    chosen = publisher._create_tool_for({"platform": "demo"}, "demo", tools, "")
    assert chosen == "create_demo_post_publish_flow"


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.tool_defs = [
            {"name": "list_channel_platforms", "inputSchema": {"type": "object", "properties": {}}},
            {"name": "list_channel_accounts", "inputSchema": {"type": "object", "properties": {}}},
            {"name": "get_channel_platform", "inputSchema": {"type": "object", "properties": {"platform": {"type": "string"}}}},
            {"name": "list_channel_publish_records", "inputSchema": {"type": "object", "properties": {"flowId": {"type": "string"}}}},
            {"name": "publish_channel_task_now", "inputSchema": {"type": "object", "properties": {"taskId": {"type": "string"}}, "required": ["taskId"]}},
            {
                "name": "create_demo_post_publish_flow",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "accountId": {"type": "string"},
                        "title": {"type": "string"},
                        "body": {"type": "string"},
                        "imgList": {"type": "array", "items": {"type": "string"}},
                        "cover": {"type": "string"},
                    },
                    "required": ["accountId", "title", "body", "imgList"],
                },
            },
        ]

    def initialize(self) -> None:
        self.calls.append(("initialize", {}))

    def list_tools(self) -> list[dict]:
        return self.tool_defs

    def call_tool(self, name: str, arguments: dict | None = None):
        self.calls.append((name, arguments or {}))
        if name == "list_channel_platforms":
            return {"list": [{"platform": "demo", "name": "Demo"}]}
        if name == "list_channel_accounts":
            return {"list": [{"platform": "demo", "accountId": "acc-1", "nickname": "demo-acc", "status": "online"}]}
        if name == "get_channel_platform":
            return {"markdown": "## 发布模式\n- `create_demo_post_publish_flow`"}
        if name == "create_demo_post_publish_flow":
            return {"flowId": "flow-1", "tasks": [{"id": "task-1"}]}
        if name == "publish_channel_task_now":
            return {"taskId": "task-1", "status": "submitted"}
        if name == "list_channel_publish_records":
            return {"list": [{"flowId": "flow-1", "taskId": "task-1", "url": "https://example.test/p/1", "status": "published"}]}
        raise AssertionError(f"unexpected tool call: {name}")


def test_publish_runs_the_official_sequence_and_registers_rows(tmp_path, monkeypatch):
    package = publisher.load_package(make_package(tmp_path))
    client = FakeClient()
    monkeypatch.setattr(publisher, "_upload_local_media", lambda _c, _t, path: f"https://cdn.example.test/{path.name}")

    rows = publisher.publish(package, client=client, platforms=["demo"], log=lambda *_a, **_k: None)

    order = [name for name, _ in client.calls]
    assert order[:3] == ["initialize", "list_channel_platforms", "list_channel_accounts"]
    assert "create_demo_post_publish_flow" in order
    assert order.index("create_demo_post_publish_flow") < order.index("publish_channel_task_now") < order.index("list_channel_publish_records")

    create_args = dict(client.calls)["create_demo_post_publish_flow"]
    assert create_args["accountId"] == "acc-1"
    assert create_args["title"] == "量轮椅的四个数"
    assert create_args["imgList"] == [
        "https://cdn.example.test/01-封面.jpg",
        "https://cdn.example.test/02-座宽座深.jpg",
    ]
    assert create_args["cover"] == "https://cdn.example.test/01-封面.jpg"
    assert "#轮椅" in create_args["body"]

    assert rows == [
        {
            "date": publisher.dt.date.today().isoformat(),
            "item": package.directory.name,
            "platform": "demo",
            "link": "https://example.test/p/1",
            "status": "published",
        }
    ]
    registry = package.directory.parent / publisher.REGISTRY_NAME
    publisher.add_registry_rows(registry, rows)
    assert "https://example.test/p/1" in registry.read_text(encoding="utf-8")


def test_publish_skips_platform_without_usable_account(tmp_path, monkeypatch):
    package = publisher.load_package(make_package(tmp_path))
    client = FakeClient()

    def accounts(name, arguments=None):
        client.calls.append((name, arguments or {}))
        if name == "list_channel_accounts":
            return {"list": [{"platform": "demo", "accountId": "acc-1", "status": "offline"}]}
        return original(name, arguments)

    original = client.call_tool
    client.call_tool = accounts  # type: ignore[method-assign]
    monkeypatch.setattr(publisher, "_upload_local_media", lambda *_a, **_k: "https://cdn.example.test/x.jpg")

    rows = publisher.publish(package, client=client, platforms=["demo"], log=lambda *_a, **_k: None)
    assert rows[0]["platform"] == "demo"
    assert rows[0]["status"].startswith("未发布")
    assert "create_demo_post_publish_flow" not in [name for name, _ in client.calls]
