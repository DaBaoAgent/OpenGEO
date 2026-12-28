# AiToEarn 项目档案

> **来源与用途**：本目录从内部归档 `D:\@kaifa\aitoearn` 原样复制（去掉 `.git`），2026-12-28 收进 OpenGEO 仓库，用于留存 AiToEarn 的操作档案（频道巡检、任务台账、补合集 SOP、截图与脚本）。
> 档案里的账号 / 频道记录是历史快照，不代表当前可用频道。国际站分发流程见 `docs/AITOEARN.md`、`skills/blog-distribute/SKILL.md` 和 `scripts/aitoearn_publish.py`。

GitHub 仓库：https://github.com/DaBaoAgent/aitoearn ｜ 最后更新：2026-12-24 ｜ 维护：Aitoearn Bot

## 是什么

AiToEarn（GitHub: yikart/AiToEarn）是一个多平台内容发布 + 变现平台。我们用它的中国站 aitoearn.cn 接任务、发布到国内 5 个平台；国际站 aitoearn.ai 已接入分发能力，发布前通过 MCP 的 `list_channel_platforms` / `list_channel_accounts` 动态获取可用平台与账号。

## 账号

- 中国站 aitoearn.cn：徐艾伦（余额 ¥0.00）
- 国际站 aitoearn.ai：已登录；可用平台与账号授权后由 MCP 返回

## 频道（aitoearn.cn「我的频道」，2026-12-22 上午复验）

| 平台 | 账号 | 粉丝 | 状态 |
|---|---|---|---|
| 快手 | 徐艾伦 Alan | 7053 | 在线 |
| 抖音 | 艾伦和艾薇（2026-12-22 换号，旧号 徐艾伦 Alan 36194 粉已停用） | 36183 | 在线，插件已同步 · 插件已启用 |
| 小红书 | 徐艾伦 | 60 | 在线 |
| 哔哩哔哩 | 徐艾伦xAlan | 85431 | 在线 |
| 微信视频号 | 徐艾伦Alan | 114942 | 在线（2026-12-21 扫码后恢复；视频号助手已登录，关注者 114966） |

巡检截图：`screenshots/2026-12-22_换抖音号后_频道巡检.png`（换抖音号后）；`screenshots/2026-12-22_频道巡检.png`（当天上午，换号前）；`screenshots/2026-12-21_频道巡检.png`（12-21 那次）

### 会话内显示截图（宝哥 2026-12-22 要求「以后记住」）

在 Orca 会话里用 Orca 原生 orca-visual，不要只发本地路径（`<RichMediaCard>` 给本地路径在 Orca 里不显示）：
1. 把要展示的图拷进 `$env:ORCA_CHAT_SCRATCH_DIR`（文件名用新名，如 `channel-check-20261222.png`）；
2. 同目录写一个 HTML（<512KB），里面 `<img src="channel-check-20261222.png">`（相对文件名解析到该目录，绝对路径也行；引本地图时不能引 CDN）；
3. 回复正文**单独一行**写 `::orca-visual{file="xxx.html" title="标题"}`，`file` 只写裸文件名，一条回复最多 8 个。
详见 `D:\@kaifa\Orca\resources\native-chat-visuals\skills\orca-chat-visuals\SKILL.md`。

## 浏览器自动化（2026-12-21 验证可用）

- 用 BrowserSkill：`bsk`（`C:\Users\Administrator\.local\bin\bsk.exe`，0.7.1）+ 大宝 profile Chrome 里的 BrowserSkill 扩展（v0.7.1）。
- 流程：Chrome 未开时用 `chrome.exe --profile-directory="Profile 1" <url>` 启动（**不要**带 `--remote-debugging-port`，Chrome 136+ 对默认 User Data 目录会忽略它；**不要**复制 profile 开 CDP——会导致掉登录、扩展被 Chrome 清掉）→ `bsk browsers --json` 看到 chrome 已连接 → `bsk session start --json` 取 session_id → `bsk navigate <url> --session <id>` → `bsk sync --session <id> --find '<文字>'` 读页面/拿 `@eN` → `bsk click '@eN' --session <id>` → 完事 `bsk session stop <id>`。
- 曾因旧 CLI 0.3.0 与扩展 0.7.1 协议不匹配（peer=2.1 vs local=1.3），已把 bsk.exe 升级到 0.7.1（旧版留作 `bsk.exe.bak`）；若 `~/.bsk/daemon.json` 残留旧记录，删掉后重开 daemon。

## 常用入口

- 首页 / 赚钱：https://aitoearn.cn/zh-CN
- 发布日历：https://aitoearn.cn/zh-CN/publish
- 我的任务：https://aitoearn.cn/zh-CN/task/my-tasks
- 腾讯游戏任务广场：https://aitoearn.cn/zh-CN/task/yka
- 任务 sitemap：https://aitoearn.cn/task-sitemap.xml ｜ https://aitoearn.ai/task-sitemap.xml
- 视频号助手：https://channels.weixin.qq.com/login.html
- 小红书创作者中心：https://creator.xiaohongshu.com/
- MCP：中国站 https://aitoearn.cn/api/ai/agent/mcp ｜ 国际站 https://aitoearn.ai/api/ai/agent/mcp（Streamable HTTP + OAuth）
- Unified MCP：https://aitoearn.cn/api/unified/mcp（header `x-api-key`）；SSE https://aitoearn.cn/api/unified/sse

## 已看到过的任务（2026-12-19 ~ 20 快照，以页面为准）

- Aitoearn小红书任务推广（id 6b24d566b8e30cb86c9d8b02）：CPE 千次互动 ¥200、单条封顶 ¥50、粉丝不限、一键发、接单后 2h 内发、30 天不可删 —— 当时 112/150 可接
- 小红书推广-小程序「彩蛋岛」：¥5，≥50 粉，要微信小程序实测截图 + 指定文案/@/话题
- 来路相机 App 推广：¥4，要 iOS 实测
- 拾光记 GrowLine：CPE ¥20/千次、封顶 ¥30，要 ≥100 粉 + 蒲公英报备
- 互动任务（nextOne）：不碰（刷互动伤号）
- 其余 2026-12 抖音 / 小红书新任务大多已抢光；国际站 TikTok 任务要 ≥3000 粉（不够）

## 发布规则（aitoearn 发布日历）

- **电影解说固定发国内这 5 个号**（宝哥 2026-12-22 定）：aitoearn.cn「我的频道」的快手 徐艾伦 Alan、抖音 艾伦和艾薇、小红书 徐艾伦、哔哩哔哩 徐艾伦xAlan、微信视频号 徐艾伦Alan；不发国际站。
- 视频 ≤1GB；封面可截帧 / 上传本地图 / 裁剪（free、16:9、9:16、1:1）
- 标题 ≤20 字（取所选平台最小限制）；话题以 `#话题` 写在正文
- B站要分区；快手要描述 + 视频；抖音要扫码确认；小红书、微信视频号走浏览器插件（需插件 + 平台登录在线）

## 发布后补合集（2026-12-24 固化）

aitoearn 发布表单里 **没有合集字段**，发布成功后按 `补合集SOP.md` 逐平台补（抖音约2分钟 / 快手约2分钟 / B站约1分钟 / 视频号约2分钟 / 小红书只能手机 App）。

| 平台 | 合集 |
|---|---|
| 抖音 | 10大美女盘点 |
| 快手 | 全网首发 |
| 哔哩哔哩 | 全网首发 |
| 微信视频号 | 全网首发 |
| 小红书 | 铅黄名片（PC 无入口） |

快手加号要点 JS 点：`tools/kuaishou_add_btn.js`；003 后各合集基数：抖音 41 / 快手 12 / B站 132 / 视频号 51。

## 红线

见 `Aitoearn Bot 提示词.md`：不花通用积分、不碰互动任务、发布/接单前宝哥确认、不填密码验证码、不删已发布内容。