# OpenGEO

**面向中文内容团队的 GEO 图文工作台：选题、取材、写作、五道交付门、出包、分发，一条流水线走完。**

OpenGEO 是 [claude-blog](https://github.com/AgriciDaniel/claude-blog)（MIT）的本地化 fork。它保留上游 34 个技能目录、5 个专职 subagent、23 份参考文档和五道交付门，并在此之上补了一条中文公司的内容产线：用公司知识库取材、本地图文发布包（docx + HTML）、国内 wechatsync 草稿同步与海外 AiToEarn MCP 分发。

<p align="center">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License: MIT">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Skill%20Dirs-34-orange" alt="Skill directories: 34">
  <img src="https://img.shields.io/badge/Sub--Skills-33-orange" alt="Sub-skills: 33">
  <img src="https://img.shields.io/badge/Commands-31-blueviolet" alt="User-facing commands: 31">
  <img src="https://img.shields.io/badge/Agents-5-teal" alt="Specialized agents: 5">
  <img src="https://img.shields.io/badge/Tests-pytest%20suite-brightgreen" alt="Tests: pytest suite">
</p>

## 定位

- **为中文 GEO / AEO 而写**：每篇文章面向 Google 排名与 AI 引用（豆包、DeepSeek、Kimi、ChatGPT、Perplexity、AI Overviews）双向优化，事实必须能回到公司知识库里的 `doc_id`。
- **用户永远不是第一个读者**：草稿必须先过五道交付门（格式、三视口截图、独立 reviewer 打分 ≥ 90 且零 P0、资源与链接），不过门不交付。
- **交付物是成品发布包**：`out/<N> <中文标题>/` 里的 docx、HTML 和编号配图可以直接发布；`drafts/<NN>-<slug>/` 保留可审计的工作包与证据。
- **分发不写死渠道**：平台与账号在运行时由 MCP 返回；国内走 wechatsync 草稿箱，海外走 AiToEarn MCP，默认 dry-run，用户确认后才发帖。

## 架构

```mermaid
flowchart LR
  U["/blog 命令"] --> O["blog 编排器<br/>skills/blog/SKILL.md"]
  O --> S["33 个子技能<br/>skills/blog-*/SKILL.md"]
  O --> A["5 个 subagent<br/>agents/blog-*.md"]
  O --> X["脚本层<br/>scripts/*.py"]
  S --> R["23 份参考文档<br/>12 个内容模板"]
  X --> G["五道交付门<br/>blog_preflight.py"]
```

| 层 | 数量 | 位置 |
|---|---:|---|
| 技能目录 | 34 | `skills/`（1 个编排器 + 33 个子技能） |
| 用户命令 | 31 | `skills/blog/SKILL.md` 路由表 |
| 内部子技能 | 2 | `blog-chart` 与 `blog-kb`（不暴露为 `/blog` 命令） |
| 专职 subagent | 5 | `agents/blog-*.md` |
| 根级脚本 | 27 | `scripts/*.py` |
| 参考文档 | 23 | `skills/blog/references/*.md` |
| 内容模板 | 12 | `skills/blog/templates/*.md` |
| 测试 | pytest | `tests/`（`python3 -m pytest --collect-only -q \| tail -1`） |

## 工作流

```mermaid
flowchart LR
  A["选题"] --> B["取材"] --> C["写作"] --> D["五道交付门"] --> E["出包"] --> F["分发"]
```

| 阶段 | 做什么 | 入口 |
|---|---|---|
| **选题** | 站点定位、编辑日历、主题簇、SERP 大纲 | `/blog strategy`、`/blog calendar`、`/blog cluster`、`/blog outline` |
| **取材** | 公司知识库检索文档与图片资产，每条事实带 `doc_id` 与 `sha256`；市场与法规再查公开网络 | `scripts/kb_client.py`、`/blog brief`、`/blog discourse` |
| **写作** | 按内容模板写作或改写，生成配图与 schema，做 AI 引用审计 | `/blog write`、`/blog rewrite`、`/blog image`、`/blog schema`、`/blog geo` |
| **五道交付门** | 格式完整、三视口截图、独立 reviewer 打分、资源与链接校验 | `scripts/blog_preflight.py`、`agents/blog-reviewer.md` |
| **出包** | 工作包 → 发布包（docx + HTML + 编号图片） | `scripts/build_publish_package.py`、`scripts/export_publish.py` |
| **分发** | 国内草稿箱同步 / 海外社媒发布并登记 | wechatsync MCP、`/blog distribute` |

### 五道交付门

| 门 | 约束 | 实现 |
|---|---|---|
| 1. 能力发现 | 写作前确认工具、agent、环境变量与可选依赖 | `scripts/blog_preflight.py --gate 1` |
| 2. 格式完整性 | `.md`、`.html`、`.pdf`、hero 图齐全；无残留标记；HTML 与 md 的摘要一致 | `scripts/blog_render.py`、`scripts/generate_hero.py`、`scripts/blog_preflight.py` |
| 3. 视觉验证 | 375 / 768 / 1280 三视口截图，JSON-LD 合法，暗色模式成立 | `patchright` 或 `playwright` |
| 4. 内容评审 | `blog-reviewer` 评分 ≥ 90 且零 P0，nonce 匹配，评审后草稿未被改动 | `agents/blog-reviewer.md` |
| 5. 资源与链接 | 图片可解析、`og:image` 存在、外链策略通过、字数与 schema 一致 | `scripts/blog_preflight.py --gate 5` |

顺序固定：草稿 → 解析标记与视觉 → 渲染 → 发 nonce → 评审 → 过门；任何改动后重新渲染与评审（最多 3 轮）。完整规则见 [`skills/blog/references/blog-delivery-contract.md`](skills/blog/references/blog-delivery-contract.md)。

## 本地定制能力

### 本地图文发布包

把工作包做成 `out/<N> <中文标题>/`（docx + HTML + `图片/`）的一条命令：

```bash
python scripts/build_publish_package.py \
  --draft drafts/08-wheelchair-measurements \
  --out-name "9 轮椅尺寸怎么量" \
  --image-map "hero.jpg=01-封面.jpg;02-seat-size.jpg=02-座宽座深.jpg"
```

目录命名与编号、图片一次性使用台账、两套内容形态（品牌种草 / 干货）、自绘示意图、Word 生成链路与已知坑，以 [`skills/blog/references/publish-package.md`](skills/blog/references/publish-package.md) 为唯一权威说明。

### 公司知识库取材

`scripts/kb_client.py` 把公司知识库（MCP 文本 + 文件服务图片）落成 `drafts/<NN>-<slug>/kb/` 证据包；`blog-kb` 是内部子技能。工作流与证据纪律见 [`docs/COMPANY-KB.md`](docs/COMPANY-KB.md)。

## 命令

31 个用户命令，均由 `skills/blog/SKILL.md` 路由：

| 命令 | 作用 |
|---|---|
| `/blog write <topic>` | 从零写新文章，经五道交付门交付 |
| `/blog rewrite <file>` | 优化已有文章（`/blog update` 是它的新鲜度别名） |
| `/blog analyze <file-or-url>` | 5 类 100 分制评分 |
| `/blog brief <topic>` | 内容简报 |
| `/blog outline <topic>` | SERP 大纲 |
| `/blog calendar [monthly\|quarterly]` | 编辑日历 |
| `/blog strategy <niche>` | 站点定位与主题规划 |
| `/blog seo-check <file>` | 发文后 SEO 校验 |
| `/blog schema <file>` | JSON-LD 生成 |
| `/blog repurpose <file>` | 多平台改写 |
| `/blog geo <file>` | AI 引用就绪度审计 |
| `/blog audit [directory]` | 全站健康检查 |
| `/blog cannibalization [dir]` | 关键词蚕食检测 |
| `/blog factcheck <file>` | 统计数字核验 |
| `/blog image [generate\|edit\|setup]` | Gemini 配图生成与编辑 |
| `/blog persona [create\|list\|use\|show]` | 写作人格与口吻 |
| `/blog brand [init\|show\|update]` | BRAND.md / VOICE.md 上下文 |
| `/blog discourse <topic>` | 近 30 天舆情调研（DISCOURSE.md） |
| `/blog taxonomy [suggest\|sync\|audit]` | CMS 标签 / 分类管理 |
| `/blog notebooklm <question>` | NotebookLM 资料问答 |
| `/blog audio [generate\|voices\|setup]` | Gemini TTS 音频旁白 |
| `/blog google [command] [args]` | Google API（PSI、CrUX、GSC、GA4、NLP、YouTube 等） |
| `/blog cluster [plan\|execute] <seed-or-plan>` | 语义主题簇规划与执行 |
| `/blog multilingual <topic> --languages <codes>` | 多语言写作、翻译、本地化与 hreflang |
| `/blog translate <file> --to <codes>` | SEO 翻译，保留格式 |
| `/blog localize <file> --locale <code>` | 文化深适配 |
| `/blog locale-audit <directory>` | 多语言 QA |
| `/blog flow [find\|optimize\|win\|prompts\|sync]` | FLOW 框架提示词 |
| `/blog style learn <paths>` | 从样稿学习作者口吻 |
| `/blog decay <current-gsc> <previous-gsc>` | GSC 内容衰减检测 |
| `/blog distribute <package>` | 发布包 → 社媒 payload / 发布（AiToEarn MCP） |

`blog-chart` 与 `blog-kb` 是内部子技能，不暴露为用户命令。完整参数与示例见 [`docs/COMMANDS.md`](docs/COMMANDS.md)。

## 分发

### 国内：wechatsync 草稿箱

`out/` 里的 md / html 经 `wechatsync` MCP（`list_platforms` / `check_auth` / `sync_article` / `extract_page`）同步到各平台草稿箱。前提是 Chrome 开着、插件「CLI / MCP 连接」处于「等待连接」，9527 端口独占，多平台一次调用传完。细节见 [`skills/blog/references/publish-package.md`](skills/blog/references/publish-package.md) 的「同步发布」一节。

### 海外：AiToEarn MCP

发布包可整理成各平台 payload，通过 AiToEarn 国际站 MCP（`https://aitoearn.ai/api/ai/agent/mcp`，Streamable HTTP + OAuth）发布：

```bash
# 默认 dry-run：打印各平台 payload，不联网
python scripts/aitoearn_publish.py "out/9 轮椅尺寸怎么量"

# 用户明确确认后才真实发布（令牌来自环境变量 AITOEARN_MCP_TOKEN）
python scripts/aitoearn_publish.py "out/9 轮椅尺寸怎么量" --publish
```

平台与账号不写死，由 `list_channel_platforms` / `list_channel_accounts` 在运行时返回；结果追加到 `out/发布登记.md`。接入、OAuth、故障排查见 [`docs/AITOEARN.md`](docs/AITOEARN.md)。

## 目录结构

| 路径 | 作用 |
|---|---|
| `skills/`、`agents/`、`scripts/` | 技能、subagent 与脚本 |
| `drafts/<NN>-<slug>/` | 工作包：受五道门约束的草稿、渲染产物、截图、评审、`kb/` 证据。**git 追踪** |
| `out/<N> <中文标题>/` | 发布包：docx、HTML、编号配图，以及 `发布登记.md`、`图片使用登记.md`。**git 追踪** |
| `docs/` | 文档与索引，入口见 [`docs/README.md`](docs/README.md) |
| `integrations/aitoearn/` | AiToEarn 官方 skill 副本与本地操作档案 |
| `reports/` | 审计与整备报告 |
| `branding/`、`assets/`、`brain/` | 上游品牌资产、架构图与 Blog Brain |

`drafts/` 与 `out/` 被有意纳入版本控制：一个承载可审计的公司原件与证据，一个是交付给运营的产品；已发布内容不删、不改，后续修订以用户改后的文件为准。这也是本仓库必须保持私有的原因。

## 安装

插件安装（上游分发，已测 Claude Code 2.1.296）：

```bash
/plugin marketplace add AgriciDaniel/claude-blog
/plugin install claude-blog@agricidaniel-blog
```

### 独立安装脚本（Unix、macOS、Windows）

下文 `<commit-sha-or-release-tag>` 指包含 ownership-aware 安装器（`scripts/installer_ownership.py`）的首个版本 `v2.3.0` 或更新的版本，或你审阅过的提交；优先使用完整 40 位 commit SHA。

> 不要用 `v2.2.0` 标签安装或卸载：它早于 ownership-aware 安装器，其 `uninstall.sh` 会递归删除整个 `blog` 与 `blog-*` 技能目录。

推荐：克隆、审阅，再安装。

```bash
git clone https://github.com/AgriciDaniel/claude-blog.git
cd claude-blog
git checkout <commit-sha-or-release-tag>
# Review install.sh, uninstall.sh and scripts/installer_ownership.py.
chmod +x install.sh
./install.sh
```

下载、检查并运行（Unix / macOS）：

```bash
curl -fsSLo install.sh https://raw.githubusercontent.com/AgriciDaniel/claude-blog/main/install.sh
# Inspect install.sh and verify the digest below before execution.
CLAUDE_BLOG_REF=<commit-sha-or-release-tag> bash install.sh
```

Windows PowerShell：

```powershell
$env:CLAUDE_BLOG_REF = "<commit-sha-or-release-tag>"
irm https://raw.githubusercontent.com/AgriciDaniel/claude-blog/main/install.ps1 -OutFile install.ps1
pwsh -File ./install.ps1
```

运行前校验包装脚本：

```bash
curl -fsSL -o install.sh https://raw.githubusercontent.com/AgriciDaniel/claude-blog/main/install.sh
echo "cd471aabcf08bd208d3377ee432add8f1addeb79d6767e6acb34518972df0164  install.sh" | sha256sum -c
CLAUDE_BLOG_REF=<commit-sha-or-release-tag> bash install.sh
```

Integrity is only as pinned as `CLAUDE_BLOG_REF`. What the digests cover:
each is the SHA-256 of that one file's bytes in this repository with CRLF line
endings normalized to LF, the form `raw.githubusercontent.com` serves
(`install.sh`: the digest above; `install.ps1`:
`aa80fa99aaacc5dec3acabcbd714801b4a3e63635c09db9264041f8b8f48dd97`). A local
copy with CRLF endings or edits will not match until normalized. They do not
cover the code that does the work: the wrapper clones the repository at
`CLAUDE_BLOG_REF` and hands over to that revision's own `install.sh`,
`scripts/installer_ownership.py` and payload. A branch such as `main` moves, a
tag can be re-pointed by whoever controls the repository, and a full commit SHA
cannot. Pin a commit SHA you reviewed, or use the clone, review, install flow
above. Compare against [the canonical file](https://github.com/AgriciDaniel/claude-blog/blob/main/install.sh).
The digests are refreshed at release time; if they disagree with `main`, treat
the commit you reviewed as the authority and report the mismatch.

卸载：

```bash
chmod +x uninstall.sh
./uninstall.sh
```

```powershell
.\uninstall.ps1
```

更多安装细节、CI 质量门与插件校验的已知问题见 [`docs/INSTALLATION.md`](docs/INSTALLATION.md) 与 [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)。

## 质量与 CI

每次提交都在 CI 里运行：

```bash
python3 scripts/validate_skills.py --root .
python3 scripts/lint_prose.py
python3 scripts/consistency_check.py --root .
python3 -m pytest tests/
python3 scripts/check_secrets.py
```

CI 覆盖：frontmatter 与计数契约（34 技能目录 / 31 命令）、命令一致性、prose 卫生、仓库引用一致性、安装器测试、版本一致性、secret 裁决、依赖锁冒烟与 Brain 校验。本地快速校验见 `.github/workflows/ci.yml`。

## 文档

全部文档的入口：[`docs/README.md`](docs/README.md)。常用入口：

- [架构](docs/ARCHITECTURE.md) 与 [命令参考](docs/COMMANDS.md)
- [本地图文发布包](skills/blog/references/publish-package.md)
- [公司知识库取材](docs/COMPANY-KB.md)
- [AiToEarn 国际分发](docs/AITOEARN.md)
- [安装](docs/INSTALLATION.md)、[排错](docs/TROUBLESHOOTING.md)、[MCP 集成](docs/MCP-INTEGRATION.md)
- [历史交接档案](docs/HANDOVER.md)

## 致谢与上游归因

- **[claude-blog](https://github.com/AgriciDaniel/claude-blog)**（v2.3.1，MIT，© Daniel Agrici）：本仓库的技能骨架、五道交付门、脚本与测试均来自它；`LICENSE` 与 `NOTICE` 保留上游许可与第三方方法归因（impeccable、last30days-skill 等）。
- **[FLOW framework](https://github.com/AgriciDaniel/flow)**（CC BY 4.0）：`skills/blog-flow/references/` 同步自它的提示词。
- **AiToEarn 官方 skill**：`integrations/aitoearn/skill/aitoearn/` 是 [yikart/AiToEarn](https://github.com/yikart/AiToEarn) 的 generic 国际版副本，上游 license 为 Proprietary，仅作本地接入参考，版权归 AiToEarn。
- 上游引用格式见 `CITATION.cff`。

## License

MIT License，见 [`LICENSE`](LICENSE) 与 [`NOTICE`](NOTICE)。
