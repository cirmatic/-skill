# 冯如杯论文格式审查结果

- 文件: `/home/cirmatic/BUAA/frb/CuriousVLA/CuriousVLA.pdf`
- 页数: `19`
- 文件大小: `3.824 MB`
- 识别赛道: `main`
- 识别组别: `paper`
- 制作组PPT页: `[]`

## 统计

- `PASS=15` `FAIL=0` `WARN=7` `TOTAL=22`

## 逐项结果

| Key | 条目 | 判定类型 | 结果 | 位置 | 证据 | 说明 |
|---|---|---|---|---|---|---|
| pdf_source_type | PDF来源应为LaTeX/Word导出 | deterministic | pass |  | Creator/Producer:  XeTeX output 2026.04.05:1652 / xdvipdfmx \(20220710\ | unknown_text_pdf视为文本型可审，但会在结果中保留风险提示。 |
| track_detection | 赛道识别 | deterministic | pass |  | Keyword matched: 主赛道 | 识别结果: main |
| group_detection | 组别识别 | deterministic | pass |  | Semantic keywords matched paper group: ['模型', '算法', '系统', '框架', '实验', '训练', '性能', '精度'] | 识别结果: paper |
| section_cover | 结构项检查: cover | deterministic | pass | page 5, y=44.0, text='北京航空航天大学第三十六届“冯如杯”竞赛主赛道参' | tokens=['北京航空航天大学', '冯如杯', '赛道'] | 基于全文关键字定位。 |
| section_cn_abstract | 结构项检查: cn_abstract | deterministic | pass | page 2, y=83.0, text='摘要' | tokens=['摘要'] | 基于全文关键字定位。 |
| section_en_abstract | 结构项检查: en_abstract | deterministic | pass | page 3, y=83.0, text='Abstract' | tokens=['Abstract', 'ABSTRACT'] | 基于全文关键字定位。 |
| section_toc | 结构项检查: toc | deterministic | pass | page 4, y=83.0, text='目录' | tokens=['目录'] | 基于全文关键字定位。 |
| section_body | 结构项检查: body | deterministic | pass | page 4, y=125.0, text='一、' | tokens=['绪论', '引言', '第一章', '一、'] | 基于全文关键字定位。 |
| section_refs | 结构项检查: refs | deterministic | pass | page 4, y=697.0, text='参考文献' | tokens=['参考文献'] | 基于全文关键字定位。 |
| anonymity | 匿名性检查（显式身份字段） | deterministic | pass |  | No explicit identity field matched. | 仅覆盖显式字段，隐式泄露需人工复核。 |
| anonymity_hidden_leak | 匿名性隐式泄露风险 | warning | warn |  | Rule requires semantic judgement. | 如项目名称、致谢、实验地点等隐式身份信息需人工复核。 |
| title_font | 题目字体接近华文中宋 | deterministic | pass | page 1, y=370.0, text='Curious-VLA'; page 1, y=413.0, text='题的探索多样性增强框架' | Title lines extracted from cover page. | 中文题目应接近华文中宋，英文段允许为 Times 系。 |
| subtitle_font | 副标题字体接近华文新魏 | warning | warn | page 1 | No subtitle line detected. | 未检测到副标题；若论文存在副标题，请人工核对其字体。 |
| body_font_english | 正文英文/数字字体接近Times New Roman | deterministic | pass | pages 1-19 | fonts=['timesnrcyrmt', 'stzhongsongb', 'fandolhei-regular', 'fandolsong-regular', 'fandolsong-bold', 'timesnrcyrmt-bold', 'couriernewpsmt', 'cmmi12', 'cmmi8', 'cmsy10', 'cmr12', 'cmr8'] | 依据字体名判断，子集字体名称已归一化。 |
| body_font_chinese | 正文中文字体接近宋体系 | deterministic | pass | pages 1-19 | fonts=['timesnrcyrmt', 'stzhongsongb', 'fandolhei-regular', 'fandolsong-regular', 'fandolsong-bold', 'timesnrcyrmt-bold', 'couriernewpsmt', 'cmmi12', 'cmmi8', 'cmsy10', 'cmr12', 'cmr8'] | 接受宋体或FandolSong等宋体系字体。 |
| body_font_size | 正文字号接近小四（约12pt） | deterministic | pass | pages 4-19 | median_body_font_size=12.00 | 按正文区域中位字号判断。 |
| word_count | 字数要求检查 | deterministic | pass | pages 1-19 | char_count=16006 | 主赛道论文组应5000至20000字。 |
| line_spacing | 1.5倍行距/段前段后精确值 | warning | warn | pages 1-19 | policy=manual_review | PDF对象可近似估计，但跨模板误差较高。 |
| page_margin | 页边距精确值检查（25/25/30/20mm） | warning | warn | pages 1-19 | policy=manual_review | 需要稳定版面对象映射，建议人工复核。 |
| figure_table_caption | 图题下置、表题上置及字号加粗 | warning | warn | pages 1-19 | policy=manual_review | 可部分自动检查，当前版本保守标记人工复核。 |
| cover_logo | 封面校徽真实性 | warning | warn | page 1 | policy=manual_review | 图像语义识别不作为确定性结论。 |
| similar_fonts | “类似字体”条款 | warning | warn | pages 1-19 | policy=manual_review | 规范中的“类似”存在解释空间，保留人工判断。 |

## 结论

- 未发现确定性不通过项。
- 存在警告项，需按规则说明进行人工复核。
