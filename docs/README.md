# 文档索引

OpenGEO 的全部文档按主题分组。仓库入口见 [README](../README.md)；本地定制的完整规则只在各主题文档里维护，README 与其它文档只做链接。

## 本地定制文档

| 文档 | 内容 |
|---|---|
| [本地图文发布包](../skills/blog/references/publish-package.md) | 发布包结构、目录命名与编号、两套内容形态、图片一次性使用台账、自绘示意图、Word 生成链路与已知坑、wechatsync 同步发布。**发布流水线的唯一权威说明** |
| [公司知识库取材](COMPANY-KB.md) | `scripts/kb_client.py` 与内部子技能 `blog-kb`：MCP 文本 + 文件服务图片、`doc_id`/`sha256` 证据包、证据纪律与失败模式 |
| [AiToEarn 国际分发](AITOEARN.md) | 国际站 aitoearn.ai 的 MCP / OAuth 接入、`/blog distribute` 与 `scripts/aitoearn_publish.py`、发布登记与故障排查 |
| [历史交接档案](HANDOVER.md) | 2026-10-14 的上手交接记录（已归档，仅作历史参考） |

自绘示意图脚本 `scripts/draw_diagrams.py` 生成干货类封面与尺寸示意图，输出落到对应 draft 目录，由发布包脚本打包（规则见发布包文档第五节）。

## 上游核心文档

| 文档 | 内容 |
|---|---|
| [架构](ARCHITECTURE.md) | 组件、数据流、评分方法、文件约定与扩展点 |
| [命令参考](COMMANDS.md) | 31 个 `/blog` 命令的完整参数与示例 |
| [安装](INSTALLATION.md) | Unix / macOS / Windows、手动安装与可复现的 uv 环境 |
| [排错](TROUBLESHOOTING.md) | 常见问题与修复（含插件名校验） |
| [MCP 集成](MCP-INTEGRATION.md) | 可选 MCP 服务配置（公司知识库、图片、AiToEarn） |
| [模板](TEMPLATES.md) | 12 个内容模板的说明与定制 |
| [发布流程](PUBLISHING.md) | 私有到公开的发布流程 |
| [演示](DEMO.md) | 端到端示例 |
| [贡献者与归因](CONTRIBUTORS.md) | 第三方方法与上游归因 |
| [发布清单](RELEASE_CHECKLIST.md) | 发版前检查 |
| [隐私](PRIVACY.md) | 数据处理说明 |
| [待办](TODO.md) | 上游待办列表 |

## 审计记录

- [AUDIT-2026-08-25](AUDIT-2026-08-25.md)
- [AUDIT-2026-10-07](AUDIT-2026-10-07.md)
- [AUDIT-FOLLOWUP-2026-10-07](AUDIT-FOLLOWUP-2026-10-07.md)

## 仓库目录用途

| 目录 | 用途 | 版本控制 |
|---|---|---|
| `drafts/<NN>-<slug>/` | 工作包：草稿、渲染产物、截图、`review.md`、`kb/` 证据 | 追踪 |
| `out/<N> <中文标题>/` | 发布包：docx、HTML、编号配图，以及 `发布登记.md`、`图片使用登记.md` | 追踪 |
| `reports/` | 审计与整备报告（如 `OPEN-3.md`） | 追踪 |
| `integrations/aitoearn/` | AiToEarn 官方 skill 副本与本地操作档案 | 追踪 |
| `branding/`、`assets/`、`brain/` | 上游品牌资产、架构图与 Blog Brain | 追踪 |

`drafts/` 与 `out/` 是内容产线本身：前者保留可审计的公司原件与证据，后者是交付给运营的成品；已发布内容不删、不改。
