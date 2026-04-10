---
name: fengru-format-review
description: Use this skill when the user asks to check, review, inspect, or audit the formatting of a 冯如杯 paper PDF, including main track or creative track papers, identify the track and main-track group, detect continuous PPT pages in production-group submissions, run the local Python format checker, directly inspect the PDF pages, and return a detailed pass/fail/warn checklist with page locations.
---

# Fengru Format Review

## Overview

Use this skill to run a structured format review for 冯如杯论文 PDF files.

Primary script:
`scripts/run_fengru_format_review.sh`

## When To Use

Use this skill when the user asks to:
- 审查冯如杯论文 PDF 的格式合规性
- 自动识别主赛道/创意赛道与主赛道组别
- 输出“确定性结论 + 警告/人工复核”的详细检查清单
- 对制作组中连续 PPT 页做特殊处理（仅匿名性检查）
- 尽量给出 error/warning 的具体页码和文本定位
- 需要 agent 同时做脚本审查和直接 PDF 人工复核

## Scope

- Input must be text-based PDF exported from LaTeX/Word (or similar office tools).
- Scanned/image-only PDF is out of strict-review scope.
- This checker returns:
  - `pass/fail` for deterministic items
  - `warn` for non-fully-automatable items

## Workflow

This skill must be used in two stages. Do not stop after the script result.

1. Run the local Python checker first through `scripts/run_fengru_format_review.sh`.
2. Read the generated output and collect all `fail` and `warn` items.
3. Directly inspect the PDF pages yourself:
   - review the cover, abstracts, table of contents, first body page, figure/table pages, references, and last page
   - review every page referenced by the script in `location`
   - if the paper is main-production, also inspect the detected PPT segment and confirm those pages really are PPT pages
4. Use direct PDF inspection to confirm, refine, or overturn script warnings when the visual evidence is clear.
5. Produce the final answer by merging:
   - script results for deterministic items
   - manual review conclusions for warning items and visual-layout items
6. In the final answer, clearly distinguish:
   - confirmed pass/fail items
   - manual-review conclusions
   - residual uncertainty that still cannot be decided confidently

## Required Agent Behavior

When this skill is triggered, the agent should:
- always call the Python script on the target PDF before any final judgment
- never rely on the script alone
- always inspect the PDF directly before giving the final review
- use the script output as the checklist backbone, not as the whole answer
- treat every script `warn` item as a mandatory manual-review target
- inspect at least: cover, Chinese abstract, English abstract, table of contents, first body page, one figure page, one table page, references page, and final page
- inspect every page named in the script `location` field
- if the script detects a production-group PPT segment, manually confirm that the detected pages are really PPT pages before excluding them from typography checks
- if direct PDF inspection clearly contradicts the heuristic script result, prefer the direct inspection result and explain the override explicitly
- ignore pure compilation/content issues that are outside format review if the user explicitly says to ignore them
- do not end with only a raw script dump; synthesize a human-readable review conclusion

## Non-Negotiable Rules

- Running the local Python checker is required.
- Direct PDF inspection is required.
- Final output must combine both.
- Script `warn` items cannot be left unreviewed.
- Visual-layout conclusions should be based on direct page inspection, not only on text extraction.

## Commands

Basic:
```bash
./scripts/run_fengru_format_review.sh --pdf /path/to/paper.pdf
```

With explicit hints:
```bash
./scripts/run_fengru_format_review.sh --pdf /path/to/paper.pdf --track main --group production
```

Write report files:
```bash
./scripts/run_fengru_format_review.sh --pdf /path/to/paper.pdf --json-out review.json --md-out review.md
```

Recommended agent sequence:
```bash
./scripts/run_fengru_format_review.sh --pdf /path/to/paper.pdf --json-out review.json --md-out review.md
```
Run the command from the skill root, or resolve the script path relative to the installed skill directory. Then inspect the referenced PDF pages directly and reconcile visual evidence with the generated markdown report.

Minimum user request that should trigger this skill:
- “检查这篇冯如杯论文 PDF 的格式”
- “审查这个 PDF 是否符合冯如杯格式要求”
- “帮我 review 一下这篇冯如杯论文排版”
- “检查主赛道/创意赛道论文格式”

## Rule References

- See `references/rules_summary.md` for normalized rules.
- See `references/check_policy.md` for deterministic/warning policy.
- See `references/manual_review_protocol.md` for direct PDF review steps.

## Notes

- For main-production papers, detected PPT pages are excluded from font/size checks and only included in anonymity checks.
- PPT pages are assumed to be contiguous and located at the beginning or end.
- When track/group cannot be confidently determined, checker degrades affected items to warnings.
- Title font is checked against a 华文中宋-like font family, and subtitle font against a 华文新魏-like font family.
- Error/warning items should include page-oriented location strings whenever the parser can recover them.
- The final review should be based on both script evidence and direct PDF inspection, with direct inspection taking precedence when the visual evidence is clearer than the heuristic script result.
- Do not hardcode the current repository path when using this skill after installation; resolve `scripts/` and `references/` relative to the installed skill directory.
