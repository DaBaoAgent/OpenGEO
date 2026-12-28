# AiToEarn MCP 分发接入说明（国际站 aitoearn.ai）

把 `out/<N> <标题>/` 发布包发到海外社媒的能力，走 AiToEarn 国际站的 MCP：

- 端点：`https://aitoearn.ai/api/ai/agent/mcp`（Streamable HTTP + OAuth）
- 命令：`/blog distribute`（子技能 `skills/blog-distribute/SKILL.md`）
- 脚本：`scripts/aitoearn_publish.py`（纯 stdlib，默认 dry-run）
- 官方 skill（vendored）：`integrations/aitoearn/skill/aitoearn/`
- 本地操作档案：`integrations/aitoearn/`

> 平台与账号不写死：授权后由 MCP 的 `list_channel_platforms` / `list_channel_accounts` 在运行时返回当前可用的平台与账号。本文档不列具体账号或平台清单。

## 1. 配置 MCP 连接

把 `.mcp.example.json` 里的 `aitoearn` 条目复制到项目本地的 `.mcp.json`（已 gitignore）：

```json
"aitoearn": {
  "type": "http",
  "url": "https://aitoearn.ai/api/ai/agent/mcp"
}
```

- **Streamable HTTP + OAuth**：认证头留空，由宿主在首次调用时打开浏览器完成 OAuth 授权；不要填 API Key，也不要写静态 `Authorization` 头。
- 中国站 `aitoearn.cn` 与国际站 `aitoearn.ai` 的授权互不通用；本仓库的分发能力默认国际站，切站要重新授权。
- 授权后让助手调用一次 `list_channel_platforms` 验证连接；再用 `list_channel_accounts` 查个人已绑定账号。
- 如果宿主没有自动弹出授权，按宿主的 MCP 连接管理界面重新发起 OAuth；授权码 / 令牌 / 回调地址不要发到聊天里，也不要写进仓库。

## 2. 官方 skill（vendored）

`integrations/aitoearn/skill/aitoearn/` 是 AiToEarn 官方 **generic、国际站 ai 版** skill 的原样副本：

- 上游：<https://github.com/yikart/AiToEarn/tree/main/skills/aitoearn>（commit `625d43846ee5e1315e1177f166c9084540d075ee`）
- 内容：`SKILL.md` + `references/`（连接、发布、运营、工具索引、媒体等指南）
- OAuth 登录脚本：`integrations/aitoearn/skill/aitoearn/scripts/` 下的 `login.py` 取自官方 Codex 插件包的同名 skill 目录（`check_connection.py`、`channel_query.py`、`finish_install.py` 为它的依赖）。它通过本机 `codex` CLI 管理 OAuth 连接；国际站用法：

```bash
python integrations/aitoearn/skill/aitoearn/scripts/login.py ai
```

  脚本会打印一次性的授权链接，由用户本人在浏览器确认。没有装 Codex 的机器直接用宿主的 OAuth 即可。
- 上游 license 为 Proprietary（见 `SKILL.md` 的 `license` 字段），仅作本地接入参考，版权归 AiToEarn。

更新 vendored 副本（GitHub 不稳时加 SSL 参数）：

```bash
git -c http.sslBackend=openssl -c http.schannelCheckRevoke=false \
  clone --depth 1 --filter=blob:none --sparse https://github.com/yikart/AiToEarn.git AiToEarn-src
cd AiToEarn-src && git sparse-checkout set skills/aitoearn skills/codex-plugin-aitoearn
```

## 3. 脚本用法

```bash
# 默认 dry-run：只打印各平台 payload（不联网）
python scripts/aitoearn_publish.py "out/9 轮椅尺寸怎么量"
python scripts/aitoearn_publish.py "out/9 轮椅尺寸怎么量" --platforms <platform-a>,<platform-b>

# 真正发帖（必须用户明确确认）
export AITOEARN_MCP_TOKEN="<由 OAuth 宿主拿到的令牌，不要提交>"
python scripts/aitoearn_publish.py "out/9 轮椅尺寸怎么量" --platforms <platform-a> --publish
```

### 输入

`out/<N> <标题>/` 发布包（见 `skills/blog/references/publish-package.md`）：

- 标题：HTML `<h1>`（回退 `<title>`）
- 摘要：`meta description`
- 正文：`<!--bs-body:start-->` 区块，保留 `##` 小标题、列表、表格行
- 话题：HTML JSON-LD 的 `keywords`（可用 `--topics` 覆盖）
- 封面：`01-封面.jpg`；图片：按页面出现顺序收集 `图片/` 下的本地文件

### Dry-run 输出

每个目标平台一条 payload：`platform`、`package`、`title`、`summary`、`body`（末尾追加 `#话题`，正文里已有的不重复）、`topics`、`cover`、`images`。

### Live 流程（`--publish` / `--confirm`）

1. `initialize` → `tools/list`，检查所需工具
2. `list_channel_platforms`：平台目录与可用的 `create_*` 工具
3. `list_channel_accounts`：只取状态可用的已绑定账号
4. `get_channel_platform`：读平台规则与发布模式；按 schema 把 payload 映射成该平台 `create_*_publish_flow` 的参数
5. 本地图片 → `request_file_upload` → 签名地址 PUT → `confirm_file_upload` 取公网 URL
6. `create_*_publish_flow` → `publish_channel_task_now`
7. `list_channel_publish_records` 回查状态与链接
8. 结果写入 `out/发布登记.md`

`--endpoint` 默认 `https://aitoearn.ai/api/ai/agent/mcp`，也可用环境变量 `AITOEARN_MCP_URL` 覆盖。

### 令牌

- 脚本从环境变量 `AITOEARN_MCP_TOKEN` 读取 Bearer 令牌；没有任何默认值或仓库内文件存储。
- 令牌由 MCP 宿主的 OAuth 授权提供；没有令牌时脚本直接退出（退出码 3），不会尝试匿名连接。
- `-32001 unauthorized` / HTTP 401/403 都按授权失效处理：回宿主重新授权，不换站重试、不用旧 API Key 顶替。

### 发布登记

`out/发布登记.md`：

| 日期 | 篇目 | 平台 | 链接 | 状态 |
|---|---|---|---|---|
| 2026-12-28 | 9 轮椅尺寸怎么量 | \<platform\> | https://… | published |

同一行重复执行不会重复写入。

## 4. 约束

- 用户明确确认前不发帖；脚本默认 dry-run。
- 不把任何令牌 / 凭证写进仓库、登记或日志。
- 不改 `drafts/` 和 `out/` 里已发布的内容（只追加发布登记）。
- 平台限制以 `get_channel_platform` 返回为准，不凭空编造；平台要求浏览器插件时按官方 skill 指引交给用户。
- 发布请求超时或结果不明时先用 `list_channel_publish_records` 对账，再决定是否重试。
- 不花 AiToEarn 通用积分做推广/加速；发布前向用户确认目标站点（默认国际站 aitoearn.ai）。

## 5. 故障排查

| 现象 | 处理 |
|---|---|
| `-32001 unauthorized` / HTTP 401/403 | OAuth 未完成或过期：回 MCP 宿主重新授权国际站连接 |
| `list_channel_platforms` 为空 | 工具目录未加载：完全退出并重开客户端，新建会话再试 |
| 平台有、账号为空 | 到 AiToEarn「我的频道」扫码重新授权平台账号 |
| 没有 `request_file_upload` | 当前连接不支持本地素材上传：先在宿主上传素材，或换用支持素材上传的连接 |
| 平台要求浏览器插件 | 服务端发布不支持该平台：按官方 skill 的插件流程交给用户操作 |
| `发布登记` 状态停在「已提交」 | 用 `list_channel_publish_records` 回查，不要立刻重发 |
