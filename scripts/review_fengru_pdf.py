#!/usr/bin/env python3
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


def run_cmd(cmd: List[str]) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{proc.stderr.strip()}")
    return proc.stdout


def normalize_font_name(font_name: str) -> str:
    # MuPDF often adds random subset prefix like ABCDEF+TimesNewRomanPSMT.
    if "+" in font_name:
        font_name = font_name.split("+", 1)[1]
    return font_name.lower()


def bbox_line_y(line: Dict) -> float:
    bbox = line.get("bbox", {})
    return float(bbox.get("y", line.get("y", 0.0)))


def line_text(line: Dict) -> str:
    return line.get("text", "").strip()


@dataclass
class CheckItem:
    key: str
    title: str
    determinism: str
    status: str
    location: str
    evidence: str
    detail: str


class FengruReviewer:
    def __init__(self, pdf_path: str, track_hint: str, group_hint: str):
        self.pdf_path = pdf_path
        self.track_hint = track_hint
        self.group_hint = group_hint
        self.meta: Dict = {}
        self.page_data: List[Dict] = []
        self.checks: List[CheckItem] = []

    def load_pdf(self) -> None:
        info = run_cmd(["mutool", "info", self.pdf_path])
        self.meta["info_raw"] = info

        pages_match = re.search(r"Pages:\s+(\d+)", info)
        self.meta["pages"] = int(pages_match.group(1)) if pages_match else 0

        producer_match = re.search(r"/Producer\(([^)]+)\)", info)
        creator_match = re.search(r"/Creator\(([^)]+)\)", info)
        self.meta["producer"] = producer_match.group(1) if producer_match else ""
        self.meta["creator"] = creator_match.group(1) if creator_match else ""
        self.meta["file_size_mb"] = os.path.getsize(self.pdf_path) / (1024 * 1024)

        for page in range(1, self.meta["pages"] + 1):
            raw = run_cmd(["mutool", "draw", "-F", "stext.json", "-o", "-", self.pdf_path, str(page)])
            parsed = json.loads(raw)
            one = parsed["pages"][0] if parsed.get("pages") else {"blocks": []}
            lines = []
            fonts = []
            chars = 0
            for block in one.get("blocks", []):
                if block.get("type") != "text":
                    continue
                for ln in block.get("lines", []):
                    txt = line_text(ln)
                    if not txt:
                        continue
                    font = ln.get("font", {})
                    fname = font.get("name", "")
                    fsize = float(font.get("size", 0))
                    lines.append(
                        {
                            "text": txt,
                            "font_name": fname,
                            "font_norm": normalize_font_name(fname),
                            "font_size": fsize,
                            "bbox": ln.get("bbox", {}),
                            "x": float(ln.get("x", 0.0)),
                            "y": float(ln.get("y", 0.0)),
                            "block_idx": len(lines),
                        }
                    )
                    fonts.append((fname, fsize))
                    chars += len(txt)

            self.page_data.append(
                {
                    "page": page,
                    "lines": lines,
                    "font_samples": fonts,
                    "char_count": chars,
                }
            )

    def all_text(self, pages: Optional[List[int]] = None) -> str:
        allow = set(pages) if pages is not None else None
        chunks = []
        for p in self.page_data:
            if allow is not None and p["page"] not in allow:
                continue
            for ln in p["lines"]:
                chunks.append(ln["text"])
        return "\n".join(chunks)

    def detect_export_type(self) -> Tuple[str, str]:
        producer = self.meta.get("producer", "").lower()
        creator = self.meta.get("creator", "").lower()
        both = producer + " " + creator
        if any(x in both for x in ["word", "microsoft", "libreoffice", "wps"]):
            return "word_like", f"Creator/Producer: {self.meta.get('creator')} / {self.meta.get('producer')}"
        if any(x in both for x in ["latex", "xetex", "pdflatex", "xdvipdfmx", "tex"]):
            return "latex_like", f"Creator/Producer: {self.meta.get('creator')} / {self.meta.get('producer')}"
        if self.page_data and sum(p["char_count"] for p in self.page_data) > 500:
            return "unknown_text_pdf", f"Creator/Producer not explicit: {self.meta.get('creator')} / {self.meta.get('producer')}"
        return "non_text_pdf", "Unable to extract sufficient text; may be scanned or image-only PDF."

    def detect_track(self) -> Tuple[str, str]:
        if self.track_hint in ("main", "creative"):
            return self.track_hint, f"User override: {self.track_hint}"
        txt = self.all_text()
        if "创意赛道" in txt:
            return "creative", "Keyword matched: 创意赛道"
        if "主赛道" in txt:
            return "main", "Keyword matched: 主赛道"
        return "unknown", "No explicit track keyword found."

    def page_has_ppt_keyword(self, page_item: Dict) -> bool:
        text_low = "\n".join(ln["text"].lower() for ln in page_item["lines"])
        keywords = ["答辩", "q&a", "thanks", "thank you", "汇报", "overview", "演示", "展示"]
        return any(k in text_low for k in keywords)

    def is_cover_like_page(self, page_item: Dict) -> bool:
        text = "\n".join(ln["text"] for ln in page_item["lines"])
        cover_hits = ["北京航空航天大学", "冯如杯", "赛道", "摘要", "目录"]
        hit_count = sum(1 for token in cover_hits if token in text)
        return page_item["page"] == 1 and hit_count >= 2

    def classify_main_without_ppt(self) -> Tuple[str, str]:
        text = self.all_text().lower()
        philosophy_keywords = [
            "社会实践",
            "哲学社会科学",
            "问卷",
            "访谈",
            "调研",
            "乡村振兴",
            "教育公平",
            "治理",
            "政策",
            "社会",
            "文化",
            "就业",
            "人口",
            "青年",
            "心理",
            "传播",
            "满意度",
        ]
        technical_keywords = [
            "模型",
            "算法",
            "系统",
            "框架",
            "实验",
            "训练",
            "性能",
            "精度",
            "机器人",
            "芯片",
            "控制",
            "传感器",
            "自动驾驶",
            "优化",
            "推理",
            "数据集",
            "network",
            "dataset",
            "benchmark",
        ]
        phi_hits = [kw for kw in philosophy_keywords if kw in text]
        tech_hits = [kw for kw in technical_keywords if kw in text]
        if len(phi_hits) >= max(2, len(tech_hits)):
            return "philosophy", f"Semantic keywords matched philosophy group: {phi_hits[:8]}"
        if len(tech_hits) > 0:
            return "paper", f"Semantic keywords matched paper group: {tech_hits[:8]}"
        return "unknown", "No strong semantic evidence for 论文组/哲社组."

    def detect_group(self, track: str, ppt_pages: List[int]) -> Tuple[str, str]:
        if self.group_hint in ("production", "paper", "philosophy"):
            return self.group_hint, f"User override: {self.group_hint}"
        if track == "creative":
            return "creative_default", "Creative track has no subgroup in this checker."
        if track == "main" and ppt_pages:
            return "production", f"Detected contiguous PPT pages: {ppt_pages}"
        if track == "main":
            return self.classify_main_without_ppt()
        return "unknown", "No explicit subgroup keyword found."

    def page_ppt_score(self, page_item: Dict) -> float:
        lines = page_item["lines"]
        if not lines:
            return 1.0
        chars = page_item["char_count"]
        font_sizes = [ln["font_size"] for ln in lines if ln["font_size"] > 0]
        max_font = max(font_sizes) if font_sizes else 0
        big_fonts = sum(1 for x in font_sizes if x >= 24)
        score = 0.0
        if chars < 260:
            score += 0.35
        if len(lines) < 18:
            score += 0.25
        if max_font >= 24:
            score += 0.2
        if big_fonts >= 2:
            score += 0.15
        keywords = ["答辩", "q&a", "thanks", "thank you", "汇报", "架构图", "overview"]
        text_low = "\n".join(ln["text"].lower() for ln in lines)
        if any(k in text_low for k in keywords):
            score += 0.2
        return min(score, 1.0)

    def detect_contiguous_ppt_segment(self) -> Tuple[List[int], str]:
        scores = [self.page_ppt_score(p) for p in self.page_data]
        n = len(scores)
        if n == 0:
            return [], "No pages."

        def segment_is_valid(segment: List[int]) -> bool:
            if not segment:
                return False
            if len(segment) >= 2:
                return True
            page_item = self.page_data[segment[0] - 1]
            return self.page_has_ppt_keyword(page_item)

        def run_from_start() -> List[int]:
            out = []
            for i, sc in enumerate(scores, start=1):
                if sc >= 0.6:
                    out.append(i)
                else:
                    break
            return out

        def run_from_end() -> List[int]:
            out = []
            for idx in range(n - 1, -1, -1):
                if scores[idx] >= 0.6:
                    out.append(idx + 1)
                else:
                    break
            return list(sorted(out))

        head = run_from_start()
        tail = run_from_end()

        if len(head) == 1:
            first_page = self.page_data[0]
            if self.is_cover_like_page(first_page) and not self.page_has_ppt_keyword(first_page):
                head = []
        if not segment_is_valid(head):
            head = []
        if not segment_is_valid(tail):
            tail = []

        if not head and not tail:
            return [], "No contiguous PPT-like pages detected at beginning or end."
        if len(head) > len(tail):
            return head, f"Detected head segment by heuristic scores: {head}"
        if len(tail) > len(head):
            return tail, f"Detected tail segment by heuristic scores: {tail}"

        # same length, compare average score
        def avg(pg_list: List[int]) -> float:
            if not pg_list:
                return 0.0
            return statistics.mean(scores[p - 1] for p in pg_list)

        if avg(head) >= avg(tail):
            return head, f"Head/tail tie, head chosen by avg score: {head}"
        return tail, f"Head/tail tie, tail chosen by avg score: {tail}"

    def add_check(
        self,
        key: str,
        title: str,
        determinism: str,
        status: str,
        evidence: str,
        detail: str,
        location: str = "",
    ) -> None:
        self.checks.append(CheckItem(key, title, determinism, status, location, evidence, detail))

    def format_location(self, page: int, line: Optional[Dict] = None) -> str:
        if line is None:
            return f"page {page}"
        snippet = line["text"][:24]
        return f"page {page}, y={line['y']:.1f}, text='{snippet}'"

    def find_lines_matching_tokens(self, tokens: List[str], pages: List[int]) -> List[Tuple[int, Dict, str]]:
        out: List[Tuple[int, Dict, str]] = []
        allow = set(pages)
        for page_item in self.page_data:
            if page_item["page"] not in allow:
                continue
            for ln in page_item["lines"]:
                for token in tokens:
                    if token in ln["text"]:
                        out.append((page_item["page"], ln, token))
        return out

    def find_regex_locations(self, pattern: str, pages: List[int]) -> List[Tuple[int, Dict, str]]:
        out: List[Tuple[int, Dict, str]] = []
        allow = set(pages)
        compiled = re.compile(pattern)
        for page_item in self.page_data:
            if page_item["page"] not in allow:
                continue
            for ln in page_item["lines"]:
                match = compiled.search(ln["text"])
                if match:
                    out.append((page_item["page"], ln, match.group(0)))
        return out

    def detect_body_start(self, pages: List[int]) -> int:
        for p in pages:
            text = self.all_text([p])
            if any(x in text for x in ["绪论", "引言", "第一章", "一、"]):
                return p
        return pages[0] if pages else 1

    def collect_fonts(self, pages: List[int]) -> Dict[str, int]:
        res: Dict[str, int] = {}
        allow = set(pages)
        for p in self.page_data:
            if p["page"] not in allow:
                continue
            for ln in p["lines"]:
                fn = ln["font_norm"]
                res[fn] = res.get(fn, 0) + len(ln["text"])
        return res

    def font_matches_title_like(self, font_norm: str) -> bool:
        return any(token in font_norm for token in ["zhongsong", "zhongsong", "stzhongsong", "fandolzhong"])

    def font_matches_subtitle_like(self, font_norm: str) -> bool:
        return any(token in font_norm for token in ["xinwei", "kxinwei", "stkxinwei", "kai", "kaiti"])

    def font_matches_times_like(self, font_norm: str) -> bool:
        return "times" in font_norm

    def get_cover_page(self, paper_pages: List[int]) -> int:
        return paper_pages[0] if paper_pages else 1

    def build_visual_lines(self, page: int) -> List[Dict]:
        page_item = self.page_data[page - 1]
        sorted_lines = sorted(page_item["lines"], key=lambda ln: (round(ln["y"], 1), ln["x"]))
        groups: List[List[Dict]] = []
        for ln in sorted_lines:
            if not groups:
                groups.append([ln])
                continue
            if abs(groups[-1][0]["y"] - ln["y"]) <= 4.0:
                groups[-1].append(ln)
            else:
                groups.append([ln])

        visual = []
        for group in groups:
            ordered = sorted(group, key=lambda ln: ln["x"])
            text = "".join(ln["text"] for ln in ordered).strip()
            if not text:
                continue
            visual.append(
                {
                    "page": page,
                    "text": text,
                    "segments": ordered,
                    "max_font_size": max(ln["font_size"] for ln in ordered),
                    "y": min(ln["y"] for ln in ordered),
                }
            )
        return visual

    def detect_title_and_subtitle(self, paper_pages: List[int]) -> Tuple[List[Dict], Optional[Dict]]:
        cover_page = self.get_cover_page(paper_pages)
        visual_lines = self.build_visual_lines(cover_page)
        filtered = [
            ln
            for ln in visual_lines
            if not any(token in ln["text"] for token in ["北京航空航天大学", "冯如杯", "目录", "摘要", "Abstract"])
        ]
        if not filtered:
            return [], None
        max_size = max(ln["max_font_size"] for ln in filtered)
        title_lines = [ln for ln in filtered if ln["max_font_size"] >= max_size - 0.5]
        title_lines = sorted(title_lines, key=lambda ln: ln["y"])

        subtitle = None
        if title_lines:
            bottom_y = max(ln["y"] for ln in title_lines)
            subtitle_candidates = [
                ln
                for ln in filtered
                if ln["y"] > bottom_y and ln["max_font_size"] < max_size and ln["max_font_size"] >= max_size - 8
            ]
            for candidate in subtitle_candidates:
                if any(token in candidate["text"] for token in ["——", "-", "——", "副标题"]):
                    subtitle = candidate
                    break
            if subtitle is None:
                for candidate in subtitle_candidates:
                    if any(self.font_matches_subtitle_like(seg["font_norm"]) for seg in candidate["segments"]):
                        subtitle = candidate
                        break
        return title_lines, subtitle

    def review(self) -> Dict:
        export_type, export_evidence = self.detect_export_type()
        track, track_evd = self.detect_track()
        candidate_ppt_pages: List[int] = []
        candidate_ppt_note = "Not applicable."
        if track == "main":
            candidate_ppt_pages, candidate_ppt_note = self.detect_contiguous_ppt_segment()
        group, group_evd = self.detect_group(track, candidate_ppt_pages)

        self.add_check(
            "pdf_source_type",
            "PDF来源应为LaTeX/Word导出",
            "deterministic",
            "pass" if export_type in ("word_like", "latex_like", "unknown_text_pdf") else "fail",
            export_evidence,
            "unknown_text_pdf视为文本型可审，但会在结果中保留风险提示。",
        )

        if export_type == "unknown_text_pdf":
            self.add_check(
                "pdf_source_type_warning",
                "导出源不明确",
                "warning",
                "warn",
                export_evidence,
                "未明确识别为Word或LaTeX导出，建议人工确认源文件。",
            )

        self.add_check(
            "track_detection",
            "赛道识别",
            "deterministic" if track != "unknown" else "warning",
            "pass" if track != "unknown" else "warn",
            track_evd,
            f"识别结果: {track}",
        )
        self.add_check(
            "group_detection",
            "组别识别",
            "deterministic" if group not in ("unknown", "creative_default") else "warning",
            "pass" if group not in ("unknown", "creative_default") else "warn",
            group_evd,
            f"识别结果: {group}",
        )

        all_pages = [p["page"] for p in self.page_data]
        ppt_pages: List[int] = []
        ppt_note = "Not applicable."
        if track == "main" and group == "production":
            ppt_pages, ppt_note = candidate_ppt_pages, candidate_ppt_note
            if ppt_pages:
                self.add_check(
                    "production_ppt_segment",
                    "制作组PPT页识别（开头或结尾连续）",
                    "warning",
                    "warn",
                    ppt_note,
                    "这些页仅检查匿名性，跳过字体字号等论文版式检查。",
                    location=f"pages {ppt_pages}",
                )
            else:
                self.add_check(
                    "production_ppt_segment",
                    "制作组PPT页识别（开头或结尾连续）",
                    "warning",
                    "warn",
                    ppt_note,
                    "未识别到连续PPT段；如确有PPT页请人工复核。",
                )

        paper_pages = [p for p in all_pages if p not in set(ppt_pages)]

        # File size: explicit for creative from provided rules.
        if track == "creative":
            ok = self.meta["file_size_mb"] <= 5.0
            self.add_check(
                "file_size",
                "创意赛道文件大小不超过5MB",
                "deterministic",
                "pass" if ok else "fail",
                f"size={self.meta['file_size_mb']:.2f}MB",
                "依据创意赛道规范第四部分。",
            )

        # Required sections
        if track == "main":
            required = [
                ("cover", ["北京航空航天大学", "冯如杯", "赛道"]),
                ("cn_abstract", ["摘要"]),
                ("en_abstract", ["Abstract", "ABSTRACT"]),
                ("toc", ["目录"]),
                ("body", ["绪论", "引言", "第一章", "一、"]),
                ("refs", ["参考文献"]),
            ]
        elif track == "creative":
            required = [
                ("cover", ["北京航空航天大学", "冯如杯", "赛道"]),
                ("abstract", ["摘要", "关键词"]),
                ("body", ["引言", "绪论", "正文"]),
                ("conclusion", ["结论"]),
                ("refs", ["参考文献"]),
            ]
        else:
            required = []
            self.add_check(
                "section_rules_unknown_track",
                "赛道未知导致部分规则降级",
                "warning",
                "warn",
                "track=unknown",
                "仅执行通用规则，赛道特定条目需人工复核。",
            )

        for key, tokens in required:
            matches = self.find_lines_matching_tokens(tokens, paper_pages)
            ok = bool(matches)
            location = self.format_location(matches[0][0], matches[0][1]) if matches else "not found"
            self.add_check(
                f"section_{key}",
                f"结构项检查: {key}",
                "deterministic",
                "pass" if ok else "fail",
                f"tokens={tokens}",
                "基于全文关键字定位。",
                location=location,
            )

        # Anonymity check: deterministic for explicit identity keywords, warning otherwise.
        txt = self.all_text(paper_pages + ppt_pages)
        banned_patterns = [
            r"作者[:：]\s*\S+",
            r"姓名[:：]\s*\S+",
            r"指导老师[:：]\s*\S+",
            r"指导教师[:：]\s*\S+",
            r"学院[:：]\s*\S+",
            r"专业[:：]\s*\S+",
            r"学号[:：]\s*\S+",
        ]
        matched = []
        for pat in banned_patterns:
            hits = self.find_regex_locations(pat, paper_pages + ppt_pages)
            matched.extend(hits[:1])
        if matched:
            evidence = "; ".join(hit[2] for hit in matched[:5])
            location = "; ".join(self.format_location(hit[0], hit[1]) for hit in matched[:3])
            self.add_check(
                "anonymity",
                "匿名性检查（显式身份字段）",
                "deterministic",
                "fail",
                evidence,
                "检测到显式身份字段，违反匿名性原则。",
                location=location,
            )
        else:
            self.add_check(
                "anonymity",
                "匿名性检查（显式身份字段）",
                "deterministic",
                "pass",
                "No explicit identity field matched.",
                "仅覆盖显式字段，隐式泄露需人工复核。",
            )
            self.add_check(
                "anonymity_hidden_leak",
                "匿名性隐式泄露风险",
                "warning",
                "warn",
                "Rule requires semantic judgement.",
                "如项目名称、致谢、实验地点等隐式身份信息需人工复核。",
            )

        # Font checks on paper pages only (PPT pages skipped for production).
        fonts = self.collect_fonts(paper_pages)
        font_keys = list(fonts.keys())
        has_times = any("times" in f for f in font_keys)
        has_song = any(("song" in f) or ("simsun" in f) or ("fandolsong" in f) for f in font_keys)
        title_lines, subtitle_line = self.detect_title_and_subtitle(paper_pages)
        if title_lines:
            bad_title_segments = []
            for title_line in title_lines:
                for seg in title_line["segments"]:
                    if not (self.font_matches_title_like(seg["font_norm"]) or self.font_matches_times_like(seg["font_norm"])):
                        bad_title_segments.append((title_line, seg))
            title_location = "; ".join(
                self.format_location(item["page"], item["segments"][0]) for item in title_lines[:2]
            )
            self.add_check(
                "title_font",
                "题目字体接近华文中宋",
                "deterministic",
                "pass" if not bad_title_segments else "fail",
                "Title lines extracted from cover page.",
                "中文题目应接近华文中宋，英文段允许为 Times 系。",
                location=title_location,
            )
        else:
            self.add_check(
                "title_font",
                "题目字体接近华文中宋",
                "warning",
                "warn",
                "Unable to isolate title lines on cover page.",
                "封面题目定位失败，需人工复核。",
                location=f"page {self.get_cover_page(paper_pages)}",
            )

        if subtitle_line:
            bad_subtitle_segments = []
            for seg in subtitle_line["segments"]:
                if not (self.font_matches_subtitle_like(seg["font_norm"]) or self.font_matches_times_like(seg["font_norm"])):
                    bad_subtitle_segments.append(seg)
            self.add_check(
                "subtitle_font",
                "副标题字体接近华文新魏",
                "deterministic",
                "pass" if not bad_subtitle_segments else "fail",
                "Subtitle line extracted from cover page.",
                "若存在副标题，中文部分应接近华文新魏，英文段允许为 Times 系。",
                location=self.format_location(subtitle_line["page"], subtitle_line["segments"][0]),
            )
        else:
            self.add_check(
                "subtitle_font",
                "副标题字体接近华文新魏",
                "warning",
                "warn",
                "No subtitle line detected.",
                "未检测到副标题；若论文存在副标题，请人工核对其字体。",
                location=f"page {self.get_cover_page(paper_pages)}",
            )

        self.add_check(
            "body_font_english",
            "正文英文/数字字体接近Times New Roman",
            "deterministic",
            "pass" if has_times else "fail",
            f"fonts={font_keys[:12]}",
            "依据字体名判断，子集字体名称已归一化。",
            location=f"pages {paper_pages[0]}-{paper_pages[-1]}" if paper_pages else "",
        )
        self.add_check(
            "body_font_chinese",
            "正文中文字体接近宋体系",
            "deterministic",
            "pass" if has_song else "fail",
            f"fonts={font_keys[:12]}",
            "接受宋体或FandolSong等宋体系字体。",
            location=f"pages {paper_pages[0]}-{paper_pages[-1]}" if paper_pages else "",
        )

        # Body font size heuristic (small-four around 12pt)
        body_start = self.detect_body_start(paper_pages) if paper_pages else 1
        body_lines = []
        for p in self.page_data:
            if p["page"] >= body_start and p["page"] in set(paper_pages):
                body_lines.extend(p["lines"])
        body_sizes = [ln["font_size"] for ln in body_lines if 8 <= ln["font_size"] <= 16]
        if body_sizes:
            med = statistics.median(body_sizes)
            ok = 11.0 <= med <= 12.8
            self.add_check(
                "body_font_size",
                "正文字号接近小四（约12pt）",
                "deterministic",
                "pass" if ok else "fail",
                f"median_body_font_size={med:.2f}",
                "按正文区域中位字号判断。",
                location=f"pages {body_start}-{paper_pages[-1]}" if paper_pages else "",
            )
        else:
            self.add_check(
                "body_font_size",
                "正文字号接近小四（约12pt）",
                "warning",
                "warn",
                "No reliable body text lines extracted.",
                "文本提取不足，需人工复核。",
                location=f"pages {body_start}-{paper_pages[-1]}" if paper_pages else "",
            )

        # Word count requirement from prior checklist.
        plain = re.sub(r"\s+", "", self.all_text(paper_pages))
        count = len(plain)
        if track == "creative":
            ok = count >= 3000
            detail = "创意赛道论文应超过3000字。"
        elif track == "main" and group == "production":
            ok = count >= 3000
            detail = "主赛道制作组应3000字以上（不含PPT页）。"
        elif track == "main" and group == "paper":
            ok = 5000 <= count <= 20000
            detail = "主赛道论文组应5000至20000字。"
        elif track == "main" and group == "philosophy":
            ok = 3000 <= count <= 15000
            detail = "哲社组有不同子类范围，当前按3000至15000宽松阈值判断。"
        else:
            ok = True
            detail = "组别未知，降级为警告。"
        if track == "unknown" or group in ("unknown", "creative_default"):
            self.add_check(
                "word_count",
                "字数要求检查",
                "warning",
                "warn",
                f"char_count={count}",
                f"{detail} 当前无法精确套用赛道组别规则。",
                location=f"pages {paper_pages[0]}-{paper_pages[-1]}" if paper_pages else "",
            )
        else:
            self.add_check(
                "word_count",
                "字数要求检查",
                "deterministic",
                "pass" if ok else "fail",
                f"char_count={count}",
                detail,
                location=f"pages {paper_pages[0]}-{paper_pages[-1]}" if paper_pages else "",
            )

        # Hard-to-automate checks become warnings by design.
        warning_items = [
            ("line_spacing", "1.5倍行距/段前段后精确值", "PDF对象可近似估计，但跨模板误差较高。"),
            ("page_margin", "页边距精确值检查（25/25/30/20mm）", "需要稳定版面对象映射，建议人工复核。"),
            ("figure_table_caption", "图题下置、表题上置及字号加粗", "可部分自动检查，当前版本保守标记人工复核。"),
            ("cover_logo", "封面校徽真实性", "图像语义识别不作为确定性结论。"),
            ("similar_fonts", "“类似字体”条款", "规范中的“类似”存在解释空间，保留人工判断。"),
        ]
        for key, title, detail in warning_items:
            loc = f"pages {paper_pages[0]}-{paper_pages[-1]}" if paper_pages else ""
            if key == "cover_logo":
                loc = f"page {self.get_cover_page(paper_pages)}"
            self.add_check(key, title, "warning", "warn", "policy=manual_review", detail, location=loc)

        pass_n = sum(1 for c in self.checks if c.status == "pass")
        fail_n = sum(1 for c in self.checks if c.status == "fail")
        warn_n = sum(1 for c in self.checks if c.status == "warn")

        return {
            "pdf_path": self.pdf_path,
            "meta": {
                "pages": self.meta.get("pages", 0),
                "file_size_mb": round(self.meta.get("file_size_mb", 0.0), 3),
                "creator": self.meta.get("creator", ""),
                "producer": self.meta.get("producer", ""),
            },
            "classification": {
                "track": track,
                "group": group,
                "ppt_pages": ppt_pages,
                "ppt_note": ppt_note,
            },
            "summary": {
                "pass": pass_n,
                "fail": fail_n,
                "warn": warn_n,
                "total": len(self.checks),
            },
            "checks": [c.__dict__ for c in self.checks],
        }


def render_markdown(result: Dict) -> str:
    lines: List[str] = []
    lines.append("# 冯如杯论文格式审查结果")
    lines.append("")
    lines.append(f"- 文件: `{result['pdf_path']}`")
    lines.append(f"- 页数: `{result['meta']['pages']}`")
    lines.append(f"- 文件大小: `{result['meta']['file_size_mb']} MB`")
    lines.append(f"- 识别赛道: `{result['classification']['track']}`")
    lines.append(f"- 识别组别: `{result['classification']['group']}`")
    lines.append(f"- 制作组PPT页: `{result['classification']['ppt_pages']}`")
    lines.append("")
    lines.append("## 统计")
    lines.append("")
    lines.append(
        f"- `PASS={result['summary']['pass']}` `FAIL={result['summary']['fail']}` `WARN={result['summary']['warn']}` `TOTAL={result['summary']['total']}`"
    )
    lines.append("")
    lines.append("## 逐项结果")
    lines.append("")
    lines.append("| Key | 条目 | 判定类型 | 结果 | 位置 | 证据 | 说明 |")
    lines.append("|---|---|---|---|---|---|---|")
    for c in result["checks"]:
        lines.append(
            "| {key} | {title} | {determinism} | {status} | {location} | {evidence} | {detail} |".format(
                key=c["key"],
                title=c["title"],
                determinism=c["determinism"],
                status=c["status"],
                location=str(c.get("location", "")).replace("|", "\\|"),
                evidence=str(c["evidence"]).replace("|", "\\|"),
                detail=str(c["detail"]).replace("|", "\\|"),
            )
        )
    lines.append("")
    lines.append("## 结论")
    lines.append("")
    if result["summary"]["fail"] > 0:
        lines.append("- 存在不通过项，建议先修复 FAIL 条目。")
    else:
        lines.append("- 未发现确定性不通过项。")
    if result["summary"]["warn"] > 0:
        lines.append("- 存在警告项，需按规则说明进行人工复核。")
    return "\n".join(lines) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Review Fengru Cup paper PDF format by local rules.")
    parser.add_argument("--pdf", required=True, help="Target PDF path")
    parser.add_argument("--track", default="auto", choices=["auto", "main", "creative"], help="Track hint")
    parser.add_argument(
        "--group",
        default="auto",
        choices=["auto", "production", "paper", "philosophy"],
        help="Group hint for main track",
    )
    parser.add_argument("--json-out", default="", help="Path to write JSON result")
    parser.add_argument("--md-out", default="", help="Path to write Markdown result")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not os.path.exists(args.pdf):
        print(f"PDF not found: {args.pdf}", file=sys.stderr)
        return 2
    reviewer = FengruReviewer(args.pdf, args.track, args.group)
    try:
        reviewer.load_pdf()
        result = reviewer.review()
    except Exception as exc:
        print(f"Review failed: {exc}", file=sys.stderr)
        return 1

    as_json = json.dumps(result, ensure_ascii=False, indent=2)
    as_md = render_markdown(result)
    print(as_md)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            f.write(as_json + "\n")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as f:
            f.write(as_md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
