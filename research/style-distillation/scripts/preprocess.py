"""Corpus health inspection, reversible cleaning, and structural Markdown extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PRESETS = ("general", "academic")

UNITS_BASIC = re.compile(r"[\u3400-\u9fff]|[A-Za-z]+(?:['’-][A-Za-z]+)*|\d+(?:\.\d+)?")
HEADING_MD = re.compile(r"^\s{0,3}(#{1,6})\s+(.+)$")
LIST_ITEM = re.compile(r"^\s*(?:[-+*]|\d+[.)])\s+")
OCR_PAGE = re.compile(r"^(?:#{1,6}\s*)?第\s*\d+\s*页\s*$")
CNKI_FOOTER = re.compile(
    r"^(?:\(C\)|©)\s*\d{4}[-—–]\d{4}\s+China Academic Journal.*$|"
    r"^All rights reserved\.\s*https?://(?:www\.)?cnki\.net.*$",
    re.IGNORECASE,
)
EDITOR_LINE = re.compile(
    r"^[（(\[【]\s*(?:责任编辑|责编|编辑|收稿日期|修回日期)\s*[：:].+[）)\]】]$"
)
INLINE_DOT_PAGE = re.compile(r"\s*[·•]\s*\d{1,4}\s*[·•]\s*$")

END_SECTION = re.compile(
    r"^(?:(?:[一二三四五六七八九十\d]+)[、.．]\s*)?"
    r"(?:\[|【)?(?:参考文献|参考资料|注释|脚注|尾注|附录|致谢|References|Bibliography|Abstracts?)(?:\]|】)?(?:\s|[：:]|\[\d+\]|$)",
    re.IGNORECASE,
)
EN_ABSTRACT_START = re.compile(
    r"^(?:\*{1,2}|【)(?:Abstract|Key\s*words?)(?:\*{1,2}|】)(?:\s*[:：]|\s*\S)|"
    r"^(?:Abstract|Key\s*words?)\s*[:：]",
    re.IGNORECASE,
)

# Academic front-matter markers (applied only before main body starts in academic preset)
FRONT_META = re.compile(
    r"^(?:DOI\s*[：:]|"
    r"引用格式\s*[：:]|Citation\s*[：:]|网络首发\s*[：:]|"
    r"(?:#{1,4}\s*)?(?:\*{1,2})?(?:【|\[)?(?:内容提要|内容摘要|摘\s*要|关键词|中图分类号|文献标志码|文献标识码|文章编号|收稿日期|修回日期|修订日期|基金项目|作者简介|通讯作者|资助项目|网络首发时间|网络首发地址|题目|作者)(?:】|\])?(?:\*{1,2})?(?:\s*[：:]|\s+\S|\s*$)|"
    r"\*{1,3}\s+\S|"
    r"[（(]\s*(?:1\.\s*)?[^）)]{2,80}(?:大学|学院|研究院|研究所|中心|系)[^）)]{0,40}[）)]|"
    r"[（(]\s*1\.\s*[^）)]{2,60}[）)]$|"
    r"第\s*\d+\s*卷\s*(?:第\s*\d+\s*期)?|"
    r"Vol\.\s*\d+|"
    r"\d{4}\s*年\s*\d{1,2}\s*月\s*$|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s+\d{4}\s*$|"
    r"《[^》]{2,30}》\s*网络首发论文|"
    r"【[^】]{2,20}】\s*$"
    r")",
    re.IGNORECASE,
)
RUNNING_HEADER = re.compile(
    r"^(?:[\u3400-\u9fff]{2,8}(?:等|\s+[\u3400-\u9fff]{2,4})\s*[：:]\s*.{4,60}$|"
    r"第\s*\d+\s*卷\s*第\s*\d+\s*期|"
    r"Vol\.\s*\d+[,\s]+No\.\s*\d+|"
    r"《[^》]{2,30}》\s*网络首发论文|"
    r"[·•]\s*\d{1,4}\s*[·•]$|"
    r"第\s*\d{1,2}\s*期$|"
    r"[\u3400-\u9fff]{2,14}学报(?:[（(][^）)]{1,8}[）)])?$|"
    r"[A-Z]{3,16}$)"
)
CIRCLED_FOOTNOTE = re.compile(
    r"^[①-⑳]\s*.{8,}(?:《[^》]+》|https?://|\d{4}\s*年第\s*\d+\s*期|第\s*\d+(?:[-—–]\d+)?\s*页|Vol\.|pp?\.|\[[JMDN]\])"
)
AUTHOR_BIO_LINE = re.compile(
    r"^[\u3400-\u9fff]{2,4}系.{4,80}(?:教授|研究员|博士|硕士|讲师|副教授|学者|通讯作者|电子邮箱)"
)
TABLE_NOTE_LINE = re.compile(
    r"^(?:\*{1,2})?(?:注|表注|图注|资料来源|数据来源|说明)\s*[：:]"
)
ABSTRACT_LINE = re.compile(
    r"^(?:#{1,4}\s*)?(?:\*{1,2})?(?:【|\[)?(?:内容提要|内容摘要|摘\s*要)(?:】|\])?(?:\*{1,2})?(?:\s*[：:]|\s+)(.*)$"
)
CN_CITATION_HEADER = re.compile(
    r"^[\u3400-\u9fff·]{2,12}[：:]\s*[“\"《].+[”\"》].*(?:第\s*\d+\s*期|第\s*\d+[-—–]\d+\s*页)"
)
EN_CITATION_HEADER = re.compile(
    r"^[A-Z][A-Za-z\s,.\-\"“”'’()0-9:]+(?:Vol\.|No\.|pp\.|Journal|Review|Quarterly)"
)

# Plain Chinese hierarchical headings without '#'
CN_HEADING_L1 = re.compile(r"^(?:[一二三四五六七八九十百]+[、.．]\s*\S|\d{1,2}\s+[\u3400-\u9fff])")
CN_HEADING_L2 = re.compile(r"^[（(][一二三四五六七八九十\d]+[）)]\s*\S|^\d+\.\d+(?:\.\d+)?\s*\S")
CAPTION_LINE = re.compile(r"^(?:\*{1,2})?(?:续\s*)?(?:图|表)\s*[-—–]?\s*\d+(?:\.\d+)?(?:\s|[：:(（]|$)")

# Orphaned bibliographic footnote fragments accidentally interleaved mid-body by PDF/OCR
ORPHAN_FOOTNOTE_CUE = re.compile(
    r"(?:\b(?:pp?|Vol|No|eds?|Press|University|Journal|Review|Quarterly|Policy|Security|"
    r"Studies|International|Affairs|Society|Manual|Publications|Institute|Oxford|Cambridge|MIT)\b|"
    r"https?://|\d{4}\s*年第\s*\d+\s*期|第\s*\d+(?:[-—–]\d+)?\s*页)"
)

HTML_TABLE = re.compile(r"(?is)<table\b[\s\S]*?</table>")
DISPLAY_MATH = re.compile(r"\$\$[\s\S]*?\$\$")
FENCE_OR_FRONTMATTER = re.compile(
    r"(?m)^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:^ {0,3}\1[ \t]*$|\Z)"
    r"|\A---[ \t]*\n[\s\S]*?^---[ \t]*$"
)
MD_BLOCK = re.compile(
    r"^ {0,3}(`{3,}|~{3,})[^\n]*\n[\s\S]*?(?:^ {0,3}\1[ \t]*$|\Z)"
    r"|\A---[ \t]*\n[\s\S]*?^---[ \t]*$"
    r"|\$\$[\s\S]*?\$\$"
    r"|(?is:<table\b[\s\S]*?</table>)"
    r"|^[ \t]*(?:\|[^\n]+|>[^\n]*|!\[[^\n]+|(?:\[\^?[^\]\n]+\]:|\[\d+\][ \t]+)[^\n]*)$"
    r"|^ {4}\S[^\n]*",
    re.MULTILINE,
)

INLINE_CITATION = re.compile(
    r"\$\^[{][①-⑳*]+[}]\$|\[(?:\^[^\]\n]+|\d+(?:\s*[,，;；–—-]\s*\d+)*)\]|[①-⑳]"
)
PAREN_NOTE = re.compile(r"[（(][^()（）\n]{2,160}[）)]")
BOOK_QUOTE = re.compile(r"《[^》\n]{1,80}》")
INLINE_STRIP = re.compile(
    r"`+[^`\n]+`+|!?\[[^\]\n]+\]\([^\n]*?\)(?![^\s).，。])"
    r"|\[[^\]\n]+\]\[[^\]\n]*\]|<https?://[^>\n]+>"
    r"|https?://[^\s<>\]\[，。；！？）》”’]+(?<![.,;!?)])"
    r"|\$\^[{][①-⑳*]+[}]\$"
    r"|(?<!\$)\$(?!\$)[^$\n]{1,200}\$(?!\$)"
    r"|\[(?:\^[^\]\n]+|\d+(?:\s*[,，;；–—-]\s*\d+)*)\]"
    r"|[（(][^()（）\n]{0,120}(?:(?:19|20)\d{2})[^()（）\n]{0,60}[）)]|[①-⑳]"
)

TERMINAL_PUNCT = set("。！？.!?：:；;”」』》")
CONTINUATION_NO_END = set("，,、；;：（(《“「『—–-")


@dataclass
class Paragraph:
    line: int
    text: str
    section_idx: int
    section_title: str
    citations: int = 0
    paren_notes: int = 0
    book_quotes: int = 0


@dataclass
class Heading:
    line: int
    level: int
    text: str


@dataclass
class DocumentParts:
    paragraphs: list[Paragraph]
    headings: list[Heading]
    list_items: int
    health: dict = field(default_factory=dict)


def _han_ratio(text: str) -> float:
    han = len(re.findall(r"[\u3400-\u9fff]", text))
    non_space = len(re.sub(r"\s+", "", text))
    return han / non_space if non_space else 0.0


def _is_orphan_footnote_line(line: str) -> bool:
    """Detect English/bibliographic footnote fragments stranded inside Chinese body."""
    s = line.strip()
    if len(s) < 12 or len(s) > 260:
        return False
    if _han_ratio(s) >= 0.25:
        return False
    if not ORPHAN_FOOTNOTE_CUE.search(s):
        return False
    # Must contain page/year/publisher punctuation pattern typical of citations
    return bool(re.search(r"(?:\b(?:19|20)\d{2}\b|pp?\.\s*\d+|Vol\.\s*\d+|No\.\s*\d+)", s))


def _is_unheaded_cn_title(line: str) -> tuple[bool, int]:
    """Return (is_title, level) for plain Chinese headings without '#'."""
    s = line.strip()
    if not s or len(s) > 48 or "。" in s or "；" in s:
        return False, 0
    if CAPTION_LINE.match(s):
        return False, 0
    if CN_HEADING_L1.match(s):
        return True, 2
    if CN_HEADING_L2.match(s):
        return True, 3
    return False, 0


def _ends_mid_sentence(text: str) -> bool:
    """Check whether a paragraph ends mid-sentence (typical PDF page-break artifact)."""
    s = text.rstrip()
    if len(s) < 25:
        return False
    # Strip trailing inline citations like [12] to inspect the real preceding punctuation
    stripped = re.sub(r"(?:\s*\[\d+(?:\s*[,，\-—–]\s*\d+)*\])+\s*$", "", s)
    if not stripped:
        return False
    last = stripped[-1]
    if last in TERMINAL_PUNCT:
        return False
    if last in CONTINUATION_NO_END:
        return True
    # Ending with a bare CJK char or ASCII alphanumeric without sentence punctuation
    return bool(re.match(r"[\u3400-\u9fffA-Za-z0-9]", last))


def _join_broken(prev: str, nxt: str) -> str:
    """Join two fragments split across a PDF page break without mangling spacing."""
    a, b = prev.rstrip(), nxt.lstrip()
    if not a or not b:
        return a + b
    # Insert space only when both boundaries are ASCII word chars
    if re.match(r"[A-Za-z0-9]$", a) and re.match(r"^[A-Za-z0-9]", b):
        return a + " " + b
    return a + b


def _looks_like_author_line(line: str) -> bool:
    s = re.sub(r"\$\^[{][^}]*[}]\$", "", line).strip()
    if not s or len(s) > 36:
        return False
    if any(ch in s for ch in "。！？，；："):
        return False
    # Typical author line: 1–4 short Chinese or Latin names separated by spaces
    parts = s.split()
    return 1 <= len(parts) <= 5 and all(
        re.fullmatch(r"[\u3400-\u9fff·]{2,6}|[A-Za-z.\-]{2,20}", part) for part in parts
    )


def inspect_health(text: str, preset: str = "general") -> dict:
    """Inspect a raw Markdown/text document for OCR, watermark, metadata and layout noise."""
    html_tables = len(HTML_TABLE.findall(text))
    masked = HTML_TABLE.sub(lambda m: "\n" * m[0].count("\n"), text)
    masked = DISPLAY_MATH.sub(lambda m: "\n" * m[0].count("\n"), masked)
    lines = masked.splitlines()

    ocr_pages: list[int] = []
    cnki_footers: list[int] = []
    editor_lines: list[int] = []
    front_meta: list[int] = []
    unheaded_titles: list[int] = []
    orphan_footnotes: list[int] = []
    mid_breaks: list[int] = []
    trailing_en_abstract = False

    in_body = False
    in_fence = False
    prev_prose_line: tuple[int, str] | None = None
    saw_blank = False

    for idx, raw in enumerate(lines, 1):
        s = raw.strip()
        if s.startswith(("```", "~~~")):
            in_fence = not in_fence
            prev_prose_line = None
            continue
        if in_fence:
            continue
        if not s:
            saw_blank = True
            continue
        if OCR_PAGE.match(s):
            ocr_pages.append(idx)
            continue
        if CNKI_FOOTER.match(s):
            cnki_footers.append(idx)
            continue
        if EDITOR_LINE.match(s):
            editor_lines.append(idx)
            continue

        md_head = HEADING_MD.match(s)
        if md_head:
            if END_SECTION.match(md_head[2]):
                break
            prev_prose_line = None
            saw_blank = False
            continue
        if END_SECTION.fullmatch(s.rstrip("：:")):
            break
        if in_body and idx > len(lines) * 0.4 and EN_ABSTRACT_START.match(s):
            trailing_en_abstract = True
            break

        if not in_body and idx <= 35:
            if (
                FRONT_META.match(s)
                or CN_CITATION_HEADER.match(s)
                or EN_CITATION_HEADER.match(s)
                or _looks_like_author_line(s)
            ):
                front_meta.append(idx)
                continue
            in_body = True

        if _is_orphan_footnote_line(s):
            orphan_footnotes.append(idx)
            continue

        is_title, _ = _is_unheaded_cn_title(s)
        if is_title:
            unheaded_titles.append(idx)
            prev_prose_line = None
            saw_blank = False
            continue

        if s.startswith(("|", ">", "![")) or LIST_ITEM.match(s) or CAPTION_LINE.match(s) or TABLE_NOTE_LINE.match(s):
            prev_prose_line = None
            saw_blank = False
            continue

        if saw_blank and prev_prose_line is not None:
            prev_num, prev_txt = prev_prose_line
            if _ends_mid_sentence(prev_txt):
                mid_breaks.append(prev_num)
        prev_prose_line = (idx, s)
        saw_blank = False

    issues = []
    if ocr_pages:
        issues.append(f"OCR 页码标题 {len(ocr_pages)} 处")
    if cnki_footers:
        issues.append(f"CNKI 版权页脚 {len(cnki_footers)} 处")
    if html_tables:
        issues.append(f"HTML 表格 {html_tables} 处")
    if preset == "academic" and front_meta:
        issues.append(f"学术前置元数据 {len(front_meta)} 行")
    if preset == "academic" and trailing_en_abstract:
        issues.append("文末英文 Abstract/Keywords 残留")
    if editor_lines:
        issues.append(f"责任编辑行 {len(editor_lines)} 处")
    if unheaded_titles:
        issues.append(f"无 # 标记的中文层级标题 {len(unheaded_titles)} 处")
    if orphan_footnotes:
        issues.append(f"正文内疑似残留页底脚注 {len(orphan_footnotes)} 行")
    if mid_breaks:
        issues.append(f"疑似跨页句中断段 {len(mid_breaks)} 处")

    return {
        "ocr_pages": len(ocr_pages),
        "cnki_footers": len(cnki_footers),
        "html_tables": html_tables,
        "front_meta_lines": len(front_meta),
        "trailing_en_abstract": trailing_en_abstract,
        "editor_lines": len(editor_lines),
        "unheaded_cn_titles": len(unheaded_titles),
        "orphan_footnotes": len(orphan_footnotes),
        "mid_sentence_breaks": len(mid_breaks),
        "sample_mid_break_lines": mid_breaks[:10],
        "sample_orphan_footnote_lines": orphan_footnotes[:10],
        "issues": issues,
        "clean": not issues,
    }


def clean_document(
    text: str,
    preset: str = "academic",
    part: str = "body",
) -> tuple[str, dict]:
    """Reversibly normalize a document into clean Markdown prose and return an audit log.

    part:
      - 'body': main body prose (default for academic; strips front metadata/abstract & tail refs/English abstract)
      - 'abstract': extract only Chinese abstract text (academic)
      - 'all': keep body + abstract, still removing OCR/CNKI/HTML tables/page breaks
    """
    log: dict = {
        "preset": preset,
        "part": part,
        "removed_html_tables": 0,
        "removed_display_math": 0,
        "removed_running_headers": 0,
        "removed_table_notes": 0,
        "removed_cnki_footers": 0,
        "removed_ocr_pages": 0,
        "removed_editor_lines": 0,
        "removed_front_meta_lines": 0,
        "removed_orphan_footnotes": [],
        "promoted_headings": [],
        "stitched_breaks": [],
        "truncated_at_line": None,
        "truncated_reason": None,
    }

    # 1. Strip HTML tables and display math blocks cleanly
    def _drop_table(match: re.Match) -> str:
        log["removed_html_tables"] += 1
        return "\n"

    def _drop_math(match: re.Match) -> str:
        log["removed_display_math"] += 1
        return "\n"

    working = HTML_TABLE.sub(_drop_table, text)
    if preset == "academic":
        working = DISPLAY_MATH.sub(_drop_math, working)
    lines = working.splitlines()

    # Special mode: extract abstract only
    if part == "abstract":
        abstract_chunks: list[str] = []
        for idx, raw in enumerate(lines[:40], 1):
            s = raw.strip()
            m = ABSTRACT_LINE.match(s)
            if m:
                body = m.group(1).strip()
                if body:
                    abstract_chunks.append(body)
                # Check if abstract continues on next non-meta line
                continue
        cleaned = "\n\n".join(abstract_chunks).strip()
        return (cleaned + "\n" if cleaned else ""), log

    # 2. Line-level filtering and heading promotion
    out_blocks: list[tuple[str, int, str]] = []  # (kind, orig_line, content)
    in_body = preset != "academic" or part == "all"
    expect_abstract_body = False
    in_fence = False
    end_reached = False

    # Pre-scan for trailing English author+abstract block right before EN_ABSTRACT_START
    # (e.g., "CHENG Chunlin\n\nIn recent years..." or "Zhou Chao\n\nAbstract:...")
    for idx, raw in enumerate(lines, 1):
        s = raw.strip()
        if s.startswith(("```", "~~~")):
            in_fence = not in_fence
            out_blocks.append(("block", idx, raw))
            continue
        if in_fence:
            out_blocks.append(("block", idx, raw))
            continue
        if not s:
            out_blocks.append(("blank", idx, ""))
            continue
        if OCR_PAGE.match(s):
            log["removed_ocr_pages"] += 1
            continue
        if CNKI_FOOTER.match(s):
            log["removed_cnki_footers"] += 1
            continue
        if EDITOR_LINE.match(s):
            log["removed_editor_lines"] += 1
            continue
        if preset == "academic" and (RUNNING_HEADER.match(s) or AUTHOR_BIO_LINE.match(s)):
            log["removed_running_headers"] += 1
            continue
        if preset == "academic" and CIRCLED_FOOTNOTE.match(s):
            log["removed_orphan_footnotes"].append({"line": idx, "excerpt": s[:60]})
            continue

        md_head = HEADING_MD.match(s)
        if md_head:
            if END_SECTION.match(md_head[2]):
                log["truncated_at_line"] = idx
                log["truncated_reason"] = f"end_section:{md_head[2][:30]}"
                end_reached = True
                break
            if not in_body and idx <= 25 and (len(md_head[1]) == 1 or FRONT_META.match(s)):
                # Top-level paper title or front-matter heading (e.g. "## [摘要]") in academic body mode
                if re.search(r"(?:摘\s*要|内容提要|内容摘要|关键词)", md_head[2]):
                    expect_abstract_body = True
                log["removed_front_meta_lines"] += 1
                continue
            in_body = True
            expect_abstract_body = False
            out_blocks.append(("heading", idx, s))
            continue

        if END_SECTION.match(s) and (len(s) <= 20 or re.match(r"^(?:\[|【)?参考文献(?:\]|】)?\s*\[\d+\]", s)):
            log["truncated_at_line"] = idx
            log["truncated_reason"] = f"end_section:{s[:30]}"
            end_reached = True
            break

        if preset == "academic" and in_body and idx > len(lines) * 0.4 and EN_ABSTRACT_START.match(s):
            # Drop immediately preceding English title/author lines if present
            while out_blocks and (
                out_blocks[-1][0] == "blank"
                or (out_blocks[-1][0] in ("prose", "heading") and _han_ratio(out_blocks[-1][2]) < 0.15)
            ):
                out_blocks.pop()
            log["truncated_at_line"] = idx
            log["truncated_reason"] = "trailing_english_abstract"
            end_reached = True
            break

        if not in_body:
            # Check if we reached the first real body section heading (e.g. "一、引言" / "1 引言")
            is_body_title, level = _is_unheaded_cn_title(s)
            if is_body_title:
                in_body = True
                expect_abstract_body = False
                promoted = "#" * level + " " + s
                log["promoted_headings"].append({"line": idx, "text": s})
                out_blocks.append(("heading", idx, promoted))
                continue
            # Academic front-matter stripping (including unheaded title, journal header, abstract, keywords)
            if (
                FRONT_META.match(s)
                or CN_CITATION_HEADER.match(s)
                or EN_CITATION_HEADER.match(s)
                or _looks_like_author_line(s)
                or (idx <= 30 and len(s) <= 60 and "。" not in s)
                or (idx <= 30 and ("【内容提要】" in s or "【关键词】" in s or "摘要：" in s[:120] or "摘要:" in s[:120]))
                or (idx <= 30 and _han_ratio(s) < 0.25 and len(s) < 180)
            ):
                if re.fullmatch(r"(?:\*{1,2})?(?:【|\[)?(?:内容提要|内容摘要|摘\s*要|关键词)(?:】|\])?(?:\*{1,2})?[：:]?", s):
                    expect_abstract_body = True
                else:
                    expect_abstract_body = False
                log["removed_front_meta_lines"] += 1
                continue
            # Only skip the body paragraph immediately following a standalone abstract/keywords heading
            if expect_abstract_body and idx <= 25:
                expect_abstract_body = False
                log["removed_front_meta_lines"] += 1
                continue
            in_body = True

        # Strip table/figure notes in academic mode
        if preset == "academic" and TABLE_NOTE_LINE.match(s):
            log["removed_table_notes"] += 1
            continue

        # Detect mid-body orphaned bibliographic footnotes in academic papers
        if preset == "academic" and _is_orphan_footnote_line(s):
            log["removed_orphan_footnotes"].append({"line": idx, "excerpt": s[:60]})
            continue

        # Detect trailing English-only abstract paragraphs at very end of academic paper
        if (
            preset == "academic"
            and idx > len(lines) * 0.7
            and _han_ratio(s) < 0.1
            and len(s) > 120
            and re.search(r"\b(?:the|and|of|in|to|this\s+paper|article|study)\b", s, re.I)
        ):
            while out_blocks and (
                out_blocks[-1][0] == "blank"
                or (out_blocks[-1][0] in ("prose", "heading") and _han_ratio(out_blocks[-1][2]) < 0.15)
            ):
                out_blocks.pop()
            log["truncated_at_line"] = idx
            log["truncated_reason"] = "trailing_english_prose"
            end_reached = True
            break

        is_title, level = _is_unheaded_cn_title(s)
        if is_title:
            promoted = "#" * level + " " + s
            log["promoted_headings"].append({"line": idx, "text": s})
            out_blocks.append(("heading", idx, promoted))
            continue

        if s.startswith(("|", ">", "![")) or LIST_ITEM.match(s) or CAPTION_LINE.match(s):
            out_blocks.append(("block", idx, s))
            continue

        out_blocks.append(("prose", idx, INLINE_DOT_PAGE.sub("", s)))

    # 3. Collapse consecutive blanks and stitch mid-sentence page breaks
    merged: list[tuple[str, int, str]] = []
    for kind, idx, content in out_blocks:
        if kind == "blank":
            if merged and merged[-1][0] != "blank":
                merged.append((kind, idx, ""))
            continue
        if kind == "prose":
            # Look back across an optional single blank line
            prev_pos = len(merged) - 1
            had_blank = False
            if prev_pos >= 0 and merged[prev_pos][0] == "blank":
                prev_pos -= 1
                had_blank = True
            if prev_pos >= 0 and merged[prev_pos][0] == "prose":
                prev_kind, prev_line, prev_text = merged[prev_pos]
                if not had_blank or _ends_mid_sentence(prev_text):
                    if had_blank:
                        log["stitched_breaks"].append({
                            "from_line": prev_line,
                            "to_line": idx,
                            "tail": prev_text[-18:],
                            "head": content[:18],
                        })
                        merged.pop()  # drop separator blank
                    merged[prev_pos] = (prev_kind, prev_line, _join_broken(prev_text, content))
                    continue
        merged.append((kind, idx, content))

    # 4. Render clean Markdown with blank lines around headings & paragraphs
    rendered: list[str] = []
    for kind, _, content in merged:
        if kind == "blank":
            if rendered and rendered[-1] != "":
                rendered.append("")
        elif kind == "heading":
            if rendered and rendered[-1] != "":
                rendered.append("")
            rendered.append(content)
            rendered.append("")
        else:
            rendered.append(content)
    while rendered and rendered[-1] == "":
        rendered.pop()
    return ("\n".join(rendered) + "\n" if rendered else ""), log


def extract_document(text: str, preset: str = "general") -> DocumentParts:
    """Extract clean prose paragraphs, headings, and health diagnostics from Markdown/text.

    Note: preserves original starting line numbers for accurate audit localization,
    while shielding against HTML tables, CNKI footers, editor lines, and (in academic
    preset) front metadata / trailing English abstracts / unheaded Chinese titles.
    """
    health = inspect_health(text, preset=preset)

    # Mask fenced blocks, frontmatter, HTML tables, Markdown tables, blockquotes, images, ref defs
    masked = MD_BLOCK.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), text)

    paragraphs: list[Paragraph] = []
    headings: list[Heading] = []
    list_items = 0

    pending: list[str] = []
    start_line = 0
    section_idx = 0
    section_title = "开篇"
    citations = 0
    paren_notes = 0
    book_quotes = 0
    in_body = preset != "academic"

    def flush() -> None:
        nonlocal citations, paren_notes, book_quotes
        if pending:
            # Join wrapped lines inside a paragraph cleanly (no stray space between CJK chars)
            prose = pending[0]
            for seg in pending[1:]:
                prose = _join_broken(prose, seg)
            if UNITS_BASIC.search(prose):
                paragraphs.append(
                    Paragraph(
                        line=start_line,
                        text=prose,
                        section_idx=section_idx,
                        section_title=section_title,
                        citations=citations,
                        paren_notes=paren_notes,
                        book_quotes=book_quotes,
                    )
                )
            pending.clear()
        citations = 0
        paren_notes = 0
        book_quotes = 0

    lines = masked.splitlines()
    for line_number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or OCR_PAGE.match(line) or CNKI_FOOTER.match(line) or EDITOR_LINE.match(line):
            flush()
            continue
        if preset == "academic" and (RUNNING_HEADER.match(line) or TABLE_NOTE_LINE.match(line) or AUTHOR_BIO_LINE.match(line) or CIRCLED_FOOTNOTE.match(line)):
            flush()
            continue

        md_head = HEADING_MD.match(line)
        if md_head:
            flush()
            title = md_head[2].strip()
            if END_SECTION.match(title):
                break
            if preset == "academic" and not in_body and line_number <= 12 and len(md_head[1]) == 1:
                continue
            in_body = True
            section_idx += 1
            section_title = title
            headings.append(Heading(line_number, len(md_head[1]), title))
            continue

        if END_SECTION.fullmatch(line.rstrip("：:")):
            flush()
            break

        if preset == "academic" and in_body and line_number > len(lines) * 0.4 and EN_ABSTRACT_START.match(line):
            flush()
            while paragraphs and _han_ratio(paragraphs[-1].text) < 0.15 and len(paragraphs[-1].text) < 150:
                paragraphs.pop()
            break

        if not in_body:
            if (
                FRONT_META.match(line)
                or EN_ABSTRACT_START.match(line)
                or CN_CITATION_HEADER.match(line)
                or EN_CITATION_HEADER.match(line)
                or _looks_like_author_line(line)
                or (line_number <= 35 and len(line) <= 60 and "。" not in line)
                or "【内容提要】" in line
                or "【关键词】" in line
                or (line_number <= 35 and _han_ratio(line) < 0.25)
            ):
                continue
            in_body = True

        if preset == "academic" and _is_orphan_footnote_line(line):
            flush()
            continue

        if (
            preset == "academic"
            and line_number > len(lines) * 0.7
            and _han_ratio(line) < 0.1
            and len(line) > 120
            and re.search(r"\b(?:the|and|of|in|to|this\s+paper|article|study)\b", line, re.I)
        ):
            flush()
            while paragraphs and _han_ratio(paragraphs[-1].text) < 0.15 and len(paragraphs[-1].text) < 150:
                paragraphs.pop()
            break

        is_title, level = _is_unheaded_cn_title(line)
        if is_title:
            flush()
            section_idx += 1
            section_title = line
            headings.append(Heading(line_number, level, line))
            continue

        if CAPTION_LINE.match(line):
            flush()
            continue

        list_match = LIST_ITEM.match(line)
        if list_match:
            flush()
            list_items += 1
            line = line[list_match.end() :]

        if re.fullmatch(r"[\d\W_]+", line):
            flush()
            continue

        if not pending:
            start_line = line_number

        citations += len(INLINE_CITATION.findall(line))
        paren_notes += len(PAREN_NOTE.findall(line))
        book_quotes += len(BOOK_QUOTE.findall(line))

        cleaned_line = INLINE_STRIP.sub(" ", line)
        cleaned_line = re.sub(r"(?<=\w)[*_]{1,2}(?=\W|$)|(?<!\w)[*_]{1,2}(?=\w)", "", cleaned_line)
        cleaned_line = re.sub(r"\s{2,}", " ", cleaned_line).strip()
        if cleaned_line:
            pending.append(cleaned_line)

    flush()
    return DocumentParts(paragraphs=paragraphs, headings=headings, list_items=list_items, health=health)
