# Fengru Format Review

用于对冯如杯论文 PDF 进行本地化格式审查的 Agent Skill。该工具将自动化规则检查与人工复核流程结合，输出可追踪的 pass/fail/warn 清单，适合在投稿前做格式合规预检。

## 功能概览

- 自动识别赛道：主赛道或创意赛道。
- 自动识别主赛道组别：制作组、论文组、哲社组（支持提示覆盖）。
- 对主赛道制作组自动识别连续 PPT 页段，并在规则中做差异化处理。
- 对可确定规则输出确定性结论：pass 或 fail。
- 对需要语义或视觉判断的条目输出 warn，要求人工复核。
- 生成结构化 JSON 与可读 Markdown 审查报告，支持页码定位信息。

## 审查策略

本 Skill 采用双阶段策略，不依赖单一脚本结果。

1. 先运行本地脚本，得到初步检查结果。
2. 再人工查看 PDF 关键页面与告警位置。
3. 最终结论以脚本证据和人工证据融合为准。

建议至少人工复核以下页面：

- 封面页
- 中文摘要页
- 英文摘要页
- 目录页
- 正文起始页
- 图页与表页
- 参考文献页
- 末页
- 脚本 location 字段中提到的全部页面

## 目录结构

```text
fengru-format-review/
  README.md
  SKILL.md
  sample_review.json
  sample_review.md
  references/
    rules_summary.md
    check_policy.md
    manual_review_protocol.md
  scripts/
    run_fengru_format_review.sh
    review_fengru_pdf.py
```

## 依赖环境

- Python 3.8+
- MuPDF 命令行工具（需要 mutool）
- Linux/macOS Shell 环境（用于执行 .sh 包装脚本）

快速检查：

```bash
python3 --version
mutool -v
```

## 快速开始

在 Skill 根目录执行：

```bash
./scripts/run_fengru_format_review.sh --pdf /path/to/paper.pdf
```

带赛道和组别提示：

```bash
./scripts/run_fengru_format_review.sh \
  --pdf /path/to/paper.pdf \
  --track main \
  --group production
```

同时保存 JSON 和 Markdown 报告：

```bash
./scripts/run_fengru_format_review.sh \
  --pdf /path/to/paper.pdf \
  --json-out review.json \
  --md-out review.md
```

## 参数说明

- --pdf：必填，待审查 PDF 路径。
- --track：可选，auto、main、creative，默认 auto。
- --group：可选，auto、production、paper、philosophy，默认 auto。
- --json-out：可选，输出 JSON 报告路径。
- --md-out：可选，输出 Markdown 报告路径。

## 输出说明

报告包含三部分：

- classification：赛道、组别、制作组 PPT 页段识别结果。
- summary：pass/fail/warn 统计。
- checks：逐项检查明细，包含 key、status、evidence、location、detail。

状态语义：

- pass：规则通过。
- fail：规则不通过。
- warn：无法完全自动判定，需人工复核。

## 适用范围与边界

- 适用对象：可提取文本的 PDF（如 LaTeX、Word 等导出的文本型 PDF）。
- 非适用对象：纯扫描件或图像型 PDF（文本提取不足时会降级或失败）。
- 对行距、精确页边距、图表题位置与加粗、封面校徽真实性、类似字体判定等条目，当前策略默认告警并转人工复核。
- 若脚本结果与人工目视证据冲突，应以人工可验证证据为准，并在结论中显式说明覆盖原因。

## 推荐工作流（Agent）

1. 运行脚本生成初步结果。
2. 聚焦全部 fail 和 warn 条目逐页人工核查。
3. 对 warning 条目给出明确复核结论。
4. 形成最终结论，区分确定性结论与人工判断结论。

## 参考规范

- references/rules_summary.md：规则归一化摘要。
- references/check_policy.md：确定性项与告警项策略。
- references/manual_review_protocol.md：人工复核操作协议。

## 示例输出

- sample_review.md：人类可读报告示例。
- sample_review.json：机器可解析报告示例。

## 免责声明

本工具用于格式审查辅助，不替代官方最终评审结论。对于语义判断、视觉解释空间较大的规则，必须由人工复核后再做最终提交决策。
