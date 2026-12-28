---
name: blog-distribute
description: >
  Distribute a finished out/<N> <标题>/ publish package to social platforms
  through AiToEarn MCP (aitoearn.ai). Default is a dry run that prints the
  per-platform payloads (title, body with #topics, cover, images); live posting
  only happens with explicit --publish/--confirm, and every result is recorded
  in out/发布登记.md. Channels are discovered at runtime from the authorized
  MCP connection. Use when the user asks to distribute/publish a package to
  social media, or runs /blog distribute. Not for writing the post itself.
user-invocable: true
argument-hint: "<out/N 标题> [--platforms a,b] [--topics a,b] [--publish]"
license: MIT
---

# Blog Distribute: 发布包 → 社媒分发（AiToEarn）

把 `out/<N> <标题>/` 发布包（docx + html + `图片/`）变成 AiToEarn 国际站可发布的 payload，并在用户明确确认后通过 AiToEarn MCP 发帖、登记。

- 脚本：`scripts/aitoearn_publish.py`（纯 stdlib）
- 接入与 OAuth 说明：`docs/AITOEARN.md`
- 官方 AiToEarn skill（vendored，含 OAuth 登录脚本）：`integrations/aitoearn/skill/aitoearn/`

## 命令

```
/blog distribute out/9 轮椅尺寸怎么量                      # 默认 dry-run，只打印 payload
/blog distribute out/9 轮椅尺寸怎么量 --platforms x,instagram
/blog distribute out/9 轮椅尺寸怎么量 --topics 轮椅,选购 --publish   # 真正发帖（需用户确认）
```

参数：

| 参数 | 作用 |
|---|---|
| `package` | 发布包目录，例如 `out/9 轮椅尺寸怎么量` |
| `--platforms a,b` | 目标平台代号（运行时由 `list_channel_platforms` 返回）；dry-run 可省略，发布时省略则用 MCP 返回的全部平台 |
| `--topics a,b` | 覆盖发布包自带话题（来自 HTML 的 JSON-LD `keywords`），逗号分隔、不带 `#` |
| `--publish` / `--confirm` | 才真正调用 MCP；不加就是 dry-run |
| `--endpoint` | MCP 地址，默认 `https://aitoearn.ai/api/ai/agent/mcp`（或环境变量 `AITOEARN_MCP_URL`） |
| `--registry` | 发布登记路径，默认 `out/发布登记.md` |

## 流程

1. **读发布包**：从 `out/<N> <标题>/<标题>.html` 提取标题（`<h1>`）、摘要（meta description）、正文（`<!--bs-body:start-->` 区块，保留 `##` 小标题 / 列表 / 表格行）、话题（JSON-LD `keywords`）、图片（`01-封面.jpg` 为封面，其余按出现顺序）。
2. **Dry-run（默认）**：`build_payload` 给每个目标平台生成 payload：`title`、`summary`、`body`（正文末尾追加 `#话题`，已在正文里的不重复）、`topics`、`cover`、`images`。不访问网络，直接给用户看。
3. **确认**：把标题、正文预览、话题、封面、目标平台和账号列给用户，**用户明确同意后**才加 `--publish`。
4. **Live 发布**（`--publish`）：
   - 检查 `AITOEARN_MCP_TOKEN`（OAuth 令牌，绝不写进仓库）；
   - `initialize` → `tools/list` → `list_channel_platforms`（平台目录）→ `list_channel_accounts`（绑定账号，只用可用账号）；
   - 对每个平台：`get_channel_platform`（平台规则 / 发布模式 / 工具 ID）→ 上传本地图片（`request_file_upload` → 签名地址 PUT → `confirm_file_upload`）→ 调该平台的 `create_*_publish_flow` → `publish_channel_task_now` → `list_channel_publish_records` 回查状态与链接；
   - 结果写入 `out/发布登记.md`：`日期 | 篇目 | 平台 | 链接 | 状态`。
5. **汇报**：逐平台给出状态与链接；失败或未授权的平台说明具体原因，不编造成功。

## 频道与授权（不写死）

- 平台和账号一律在运行时通过 `list_channel_platforms` / `list_channel_accounts` 获取；文档和脚本里不列具体账号或平台清单。
- 授权后由 MCP 返回可用平台与账号；没有可用账号的平台会被跳过并记录「未发布：无可用账号」。
- OAuth 由用户在 MCP 宿主里完成（见 `docs/AITOEARN.md`）。需要授权时停下，把授权步骤交给用户，不索取密码、验证码、令牌或回调地址。
- 令牌只从环境变量 `AITOEARN_MCP_TOKEN` 读取；`-32001` / HTTP 401/403 视为授权失效，提示重新授权。

## 约束（Never）

- 用户没明确确认（`--confirm` / `--publish` 或对话里明确说发）之前，绝不真实发帖。
- 不把任何 token、凭证、授权链接的密钥写进仓库、登记或日志。
- 不改 `drafts/` 和 `out/` 里已发布的内容（除按要求追加 `out/发布登记.md` 的行）。
- 不编造平台限制；以 `get_channel_platform` 返回的规则和工具 schema 为准。平台要求浏览器插件时按官方 skill 的指引交给用户，不硬用服务端发布。
- 提交结果不明或超时时，先 `list_channel_publish_records` 回查，不换站、不盲目重试。
- 不花 AiToEarn 通用积分做推广/加速；发帖前把目标站点（默认 aitoearn.ai 国际站）告诉用户。

更多细节见 `docs/AITOEARN.md`、`integrations/aitoearn/skill/aitoearn/SKILL.md` 和 `integrations/aitoearn/skill/aitoearn/references/publishing.md`。
