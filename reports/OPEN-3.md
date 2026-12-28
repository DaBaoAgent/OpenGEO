# OPEN-3 仓库整备报告

日期：2026-12-28　基线：`8f5cf3b`（main）

## 改动

1. **README 重组为 OpenGEO 入口**（中文为主）：一句话定位、为什么是 OpenGEO、架构（mermaid + 计数表）、六阶段工作流（选题 → 取材 → 写作 → 五道交付门 → 出包 → 分发）、本地定制能力（只留链接，细节以 `skills/blog/references/publish-package.md` 为准）、31 条命令表、国内 wechatsync / 海外 AiToEarn 分发、目录结构、安装（保留上游摘要与 `CLAUDE_BLOG_REF` 契约段）、质量与 CI、文档索引、致谢与上游归因、License。
2. **docs/ 索引**：新增 `docs/README.md`，串联本地定制文档（publish-package、COMPANY-KB、AITOEARN、HANDOVER）、上游核心文档、审计记录与目录用途。
3. **根目录瘦身**：`HANDOVER.md` 移至 `docs/HANDOVER.md` 并标注为历史档案（修复其进入 docs 后暴露的一处 em-dash 和一处不存在的脚本路径引用）。
4. **计数与描述同步**：`docs/ARCHITECTURE.md` 更新为 34 技能目录 / 33 子技能 / 31 命令 / 27 根级脚本 / 23 参考文档，补 `blog-distribute` 与 `aitoearn_publish.py`、`build_publish_package.py` 条目；`docs/COMMANDS.md` 头部计数同步；`CLAUDE.md` 脚本数与参考数同步。
5. **CHANGELOG**：`[Unreleased]` 补记 AiToEarn 分发、本地发布包流水线、docs 索引；Changed 记 README 重组、HANDOVER 归档、计数对齐。
6. **未改动**：`drafts/` 与 `out/` 保持 git 追踪原样（内容产线：工作包含证据，发布包是成品，已发布内容不删不改）；未实际发帖；未引入凭证或写死渠道；未改测试断言。

## 验证

- `python3 scripts/validate_skills.py --root .`：通过。
- `python3 scripts/lint_prose.py`：0 violations。
- `python3 scripts/consistency_check.py --root .`：status pass（211 引用，0 错误，0 警告）。
- `PYTHONUTF8=1 python3 -m pytest tests/test_release_safeguards.py tests/test_command_coherence.py tests/test_skill_frontmatter.py tests/test_version_coherence.py tests/test_plugin_manifest.py tests/test_lint_prose.py tests/test_aitoearn_publish.py -q`：131 passed；剩余 11 个失败均为本机 Windows 既有基线（bash 绝对路径 / GBK 解码），与本次改动无关。
- README 契约字符串均保留：install.sh / install.ps1 摘要、`claude-blog@agricidaniel-blog`、`Integrity is only as pinned as CLAUDE_BLOG_REF`、`full commit SHA`。
