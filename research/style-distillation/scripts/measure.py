"""POS-aware Chinese stylometric feature extraction, statistics, and tiered anchor detection."""

from __future__ import annotations

import logging
import math
import re
import warnings
from collections import Counter

from preprocess import END_SECTION, MD_BLOCK, UNITS_BASIC, extract_document

_JIEBA_READY = False
_PSEG = None

SENTENCE_BREAK = re.compile(r"[。！？!?]+|\.(?=\s|$)")
CLAUSE_BREAK = re.compile(r"[，,；;：:]")

PUNCT = {
    "comma": "，,",
    "enumeration": "、",
    "period": "。.",
    "colon": "：:",
    "semicolon": "；;",
    "question": "？?",
    "exclamation": "！!",
    "parenthesis": "（）()",
    "dash": "—–",
    "quote": "“”‘’「」『』\"",
}
PUNCT_BY_CHAR = {char: label for label, chars in PUNCT.items() for char in chars}

# Multi-word academic & discourse terms registered into jieba so they stay atomic
CUSTOM_WORDS = (
    ("在一定程度上", 5000, "d"),
    ("一定程度上", 5000, "d"),
    ("从某种意义上", 5000, "d"),
    ("某种意义上", 5000, "d"),
    ("从根本上", 5000, "d"),
    ("根本上", 5000, "d"),
    ("总体来看", 5000, "d"),
    ("总体而言", 5000, "d"),
    ("总的来看", 5000, "d"),
    ("具体来看", 5000, "d"),
    ("具体而言", 5000, "d"),
    ("综合来看", 5000, "d"),
    ("相较之下", 5000, "c"),
    ("相比之下", 5000, "c"),
    ("有鉴于此", 5000, "c"),
    ("鉴于此", 5000, "c"),
    ("正因如此", 5000, "c"),
    ("由此可见", 5000, "c"),
    ("进一步而言", 5000, "d"),
    ("进一步地", 5000, "d"),
    ("据此", 5000, "c"),
    ("由此可知", 5000, "c"),
    ("值得注意的是", 5000, "l"),
    ("需要指出的是", 5000, "l"),
    ("需要强调的是", 5000, "l"),
    ("需要说明的是", 5000, "l"),
    ("不难发现", 5000, "l"),
    ("具体表现为", 5000, "v"),
    ("显著为正", 5000, "v"),
    ("显著为负", 5000, "v"),
    ("统计显著", 5000, "a"),
    ("边际显著", 5000, "a"),
    ("不显著", 5000, "a"),
    ("显著性水平", 5000, "n"),
    ("显著性检验", 5000, "n"),
    ("显著性", 5000, "n"),
    ("换言之", 5000, "c"),
    ("换句话说", 5000, "c"),
    ("综上所述", 5000, "c"),
    ("归根结底", 5000, "d"),
    ("毫无疑问", 5000, "d"),
    ("不仅如此", 5000, "c"),
    ("除此之外", 5000, "c"),
    ("与此同时", 5000, "c"),
    ("尽管如此", 5000, "c"),
    ("在此基础上", 5000, "d"),
    ("倾向于", 5000, "v"),
    ("一方面", 5000, "c"),
    ("另一方面", 5000, "c"),
    ("本研究", 5000, "r"),
    ("本文", 5000, "r"),
    ("笔者", 5000, "r"),
    ("其一", 5000, "c"),
    ("其二", 5000, "c"),
    ("其三", 5000, "c"),
    ("一是", 5000, "c"),
    ("二是", 5000, "c"),
    ("三是", 5000, "c"),
    ("四是", 5000, "c"),
)

SELF_ACADEMIC = frozenset({"本文", "本研究", "笔者", "作者"})
SELF_PERSONAL = frozenset({"我们", "我", "你们", "您", "你"})
HEDGING = frozenset({
    "可能", "往往", "倾向于", "在一定程度上", "一定程度上", "从某种意义上",
    "某种意义上", "相对", "较为", "并非", "难以", "尚未", "似乎", "或许",
    "也许", "大致", "未必", "尚待", "有待", "有限", "某种程度",
})
BOOSTING = frozenset({
    "必然", "显著", "从根本上", "根本上", "至关重要", "显然", "毫无疑问",
    "极其", "深刻", "极大", "决定性", "强烈", "高度", "充分", "尤为", "极为",
    "关键性", "不可忽视",
})
FRAMING = frozenset({
    "基于", "围绕", "针对", "鉴于", "关于", "对于", "通过", "作为", "依据",
    "依托", "按照", "根据", "立足", "聚焦", "经由", "借助",
})
REPORTING_VERBS = frozenset({
    "指出", "认为", "主张", "提出", "强调", "揭示", "表明", "显示", "发现",
    "凸显", "界定", "概括", "归结", "折射", "反映", "阐明", "论证", "探讨",
    "审视", "剖析", "考察", "阐述", "检验", "验证", "证实", "刻画", "测度", "估计",
})

DISCOURSE_CATS = {
    "additive": frozenset({
        "此外", "另外", "与此同时", "不仅如此", "除此之外", "同时", "并且", "进一步而言", "进一步地",
    }),
    "contrast": frozenset({
        "然而", "不过", "但是", "相比之下", "相较之下", "反之", "相反", "尽管如此", "反而",
    }),
    "causal": frozenset({
        "因此", "因而", "由此", "由此可见", "由此可知", "鉴于此", "有鉴于此", "正因如此", "据此", "从而", "故而", "所以",
    }),
    "enumerative": frozenset({
        "首先", "其次", "再次", "最后", "一方面", "另一方面",
        "一是", "二是", "三是", "四是", "第一", "第二", "第三", "第四", "其一", "其二", "其三",
    }),
    "summary": frozenset({
        "总之", "综上所述", "总体来看", "总体而言", "总的来看", "综合来看", "归根结底", "总而言之",
    }),
    "meta": frozenset({
        "值得注意的是", "需要指出的是", "需要强调的是", "需要说明的是",
        "换言之", "换句话说", "具体来看", "具体而言", "不难发现",
    }),
}
DISCOURSE_TO_CAT = {word: cat for cat, words in DISCOURSE_CATS.items() for word in words}

ALL_OPEN_TRANSITIONS = sorted(
    DISCOURSE_TO_CAT.keys() | {"在此基础上", "但", "从", "在"},
    key=len,
    reverse=True,
)
DISCOURSE_OPEN_RE = re.compile(
    "^(?:" + "|".join(re.escape(w) for w in sorted(DISCOURSE_TO_CAT.keys() | {"在此基础上", "但"}, key=len, reverse=True)) + r")(?:[，,、：:\s]|(?=[\u3400-\u9fff]))"
)
ENUM_OPEN_RE = re.compile(
    r"^(?:一是|二是|三是|四是|第一|第二|第三|第四|其一|其二|其三|首先|其次|再次|最后|一方面|另一方面)"
)
FRAMING_OPEN_RE = re.compile(
    r"^(?:在.{1,16}(?:方面|背景下|层面|维度|领域|视角下|框架下|条件下|阶段)|"
    r"从.{1,14}(?:角度|视角|层面|维度|来看|出发)|"
    r"就.{1,14}而言|基于|围绕|针对|关于|对于|依据|按照|根据|随着|伴随)"
)

# Tiered literal anchor patterns for verify() and apply()
HARD_INLINE_PATTERN = (
    r"`+[^`\n]+`+"
    r"|!?\[[^\]\n]+\]\([^\n]*?\)(?![^\s).，。])"
    r"|\[[^\]\n]+\]\[[^\]\n]*\]"
    r"|<https?://[^>\n]+>"
    r"|https?://[^\s<>\]\[，。；！？）》”’]+(?<![.,;!?)])"
    r"|\$\^[{][①-⑳*]+[}]\$"
    r"|(?<!\$)\$(?!\$)[^$\n]{1,200}\$(?!\$)"
    r"|\[(?:\^[^\]\n]+|\d+(?:\s*[,，;；–—-]\s*\d+)*)\]"
    r"|[①-⑳]"
    r"|《[^》\n]{1,80}》"
)
NUMBER_PATTERN = (
    r"[−+－-]?[0-9０-９]+(?:[.,，．:/：][0-9０-９]+)*"
    r"(?:\s?(?:[%％‰℃$¥]|个百分点|万亿|万|亿|千|百|年|月|日|天|倍|元|美元|欧元|韩元|兰特|人|例|项|个|吨|公里|平方米))*"
)
SOFT_QUOTE_PATTERN = r'“[^”\n]{1,120}”|「[^」\n]{1,120}」|『[^』\n]{1,120}』|"[^"\n]{1,120}"'
SOFT_PAREN_PATTERN = r"[（(][^()（）\n]{0,120}(?:(?:19|20)\d{2}|[A-Za-z]{2,})[^()（）\n]{0,60}[）)]"

HARD_GUARD = re.compile(HARD_INLINE_PATTERN + "|" + NUMBER_PATTERN)
SOFT_GUARD = re.compile(SOFT_QUOTE_PATTERN + "|" + SOFT_PAREN_PATTERN)
REPLACE_GUARD = re.compile(HARD_INLINE_PATTERN + "|" + SOFT_QUOTE_PATTERN + "|" + NUMBER_PATTERN)
NUMERIC = re.compile(NUMBER_PATTERN)

GROUPS = (
    "视角与情态",
    "虚词与词法",
    "逻辑衔接",
    "句子节奏与复杂度",
    "段落与篇章结构",
    "标点习惯",
)
FAMILY_ORDER = {group: index for index, group in enumerate(GROUPS)}

PRESET_WEIGHTS = {
    "general": {
        "视角与情态": 1.1,
        "虚词与词法": 1.1,
        "逻辑衔接": 1.0,
        "句子节奏与复杂度": 1.15,
        "段落与篇章结构": 1.0,
        "标点习惯": 1.1,
    },
    "academic": {
        "视角与情态": 1.3,
        "虚词与词法": 1.0,
        "逻辑衔接": 1.2,
        "句子节奏与复杂度": 1.25,
        "段落与篇章结构": 1.15,
        "标点习惯": 0.9,
    },
}
DEFAULT_WEIGHTS = PRESET_WEIGHTS["general"]

HISTOGRAMS = {
    "stance_mix": ("视角与情态", "视角、情态与框定构成"),
    "grammar_mix": ("虚词与词法", "功能词类构成（不含「的」）"),
    "discourse_mix": ("逻辑衔接", "逻辑衔接类型构成"),
    "sentence_bins": ("句子节奏与复杂度", "句长分布"),
    "paragraph_bins": ("段落与篇章结构", "段长分布"),
    "punctuation": ("标点习惯", "标点构成"),
}

# Group, display label, scale floor.
SCALARS = {
    "self_ref_rate": ("视角与情态", "自指与视角词 / 千词", 2.0),
    "hedging_rate": ("视角与情态", "审慎限定词（Hedging）/ 千词", 3.0),
    "boosting_rate": ("视角与情态", "断言强化词（Boosting）/ 千词", 3.0),
    "hedge_balance": ("视角与情态", "审慎占比（Hedging / 总情态）", 0.08),
    "de_rate": ("虚词与词法", "结构助词「的」 / 千词", 8.0),
    "aux_rate": ("虚词与词法", "其他虚词与介连词 / 千词", 8.0),
    "mattr_word": ("虚词与词法", "词级多样性 MATTR-50", 0.025),
    "discourse_rate": ("逻辑衔接", "显式话语标记 / 千词", 3.0),
    "para_open_transition_pct": ("逻辑衔接", "显式段首衔接比例（%）", 6.0),
    "enum_frame_rate": ("逻辑衔接", "序数与分点框架 / 千词", 2.0),
    "sentence_median": ("句子节奏与复杂度", "句长中位数（单位）", 5.0),
    "sentence_long_pct": ("句子节奏与复杂度", "长句比例（≥70 单位，%）", 6.0),
    "clauses_per_sentence": ("句子节奏与复杂度", "句内平均分句数", 0.4),
    "paragraph_median": ("段落与篇章结构", "段长中位数（单位）", 25.0),
    "paragraph_sentences": ("段落与篇章结构", "每段句子数中位数", 1.0),
    "paragraph_cv": ("段落与篇章结构", "段长离散度（IQR / 中位数）", 0.15),
    "punct_rate": ("标点习惯", "标点 / 千单位", 10.0),
    "semicolon_colon_rate": ("标点习惯", "分号与冒号 / 千单位", 2.0),
}

OBSERVATIONS = {
    "heading_rate": "小标题 / 千单位",
    "list_rate": "列表项 / 千单位",
    "number_rate": "数字表达 / 千单位",
    "citation_rate": "引文标记 / 千单位",
    "reporting_verb_rate": "学术引述动词 / 千词",
    "paren_note_rate": "括号注释与术语对照 / 千单位",
    "book_quote_rate": "书名号与政策法规引用 / 千单位",
}

SENTENCE_BIN_BOUNDS = (20, 40, 70, 110)
SENTENCE_BIN_LABELS = {"0": "<20", "1": "20–39", "2": "40–69", "3": "70–109", "4": "≥110"}
PARAGRAPH_BIN_BOUNDS = (80, 160, 260, 400)
PARAGRAPH_BIN_LABELS = {"0": "<80", "1": "80–159", "2": "160–259", "3": "260–399", "4": "≥400"}


_REGISTERED_USER_WORDS: set[tuple[str, int, str]] = set()


def _ensure_jieba():
    global _JIEBA_READY, _PSEG
    if _JIEBA_READY:
        return _PSEG
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=SyntaxWarning)
        try:
            import jieba
            import jieba.posseg as pseg
        except ImportError as exc:
            raise RuntimeError(
                "需要 jieba 分词库以执行 v2 词性级度量，请通过 uv 运行："
                " uv run .agents/skills/style-distillation/scripts/style.py ..."
            ) from exc
    jieba.setLogLevel(logging.ERROR)
    for word, freq, tag in CUSTOM_WORDS:
        jieba.add_word(word, freq=freq, tag=tag)
    _PSEG = pseg
    _JIEBA_READY = True
    return _PSEG


def register_user_words(entries: list | tuple | None) -> int:
    """Register domain-specific words into jieba so technical terms stay atomic."""
    if not entries:
        return 0
    _ensure_jieba()
    import jieba

    added = 0
    for item in entries:
        if isinstance(item, str):
            word, freq, tag = item.strip(), 5000, "n"
        elif isinstance(item, (list, tuple)) and len(item) >= 1:
            word = str(item[0]).strip()
            freq = int(item[1]) if len(item) >= 2 and item[1] is not None else 5000
            tag = str(item[2]).strip() if len(item) >= 3 and item[2] else "n"
        else:
            continue
        if not word:
            continue
        key = (word, freq, tag)
        if key not in _REGISTERED_USER_WORDS:
            jieba.add_word(word, freq=freq, tag=tag)
            _REGISTERED_USER_WORDS.add(key)
            added += 1
    return added


def quantile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    if len(ordered) == 1:
        return float(ordered[0])
    position = fraction * (len(ordered) - 1)
    low, high = math.floor(position), math.ceil(position)
    return float(ordered[low] + (position - low) * (ordered[high] - ordered[low]))


def sentence_parts(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_BREAK.split(text) if UNITS_BASIC.search(part)]


def mattr(tokens: list[str], window: int = 50) -> float | None:
    if len(tokens) < window:
        return None
    counts = Counter(tokens[:window])
    total = len(counts)
    for first, last in zip(tokens, tokens[window:]):
        counts[first] -= 1
        if not counts[first]:
            del counts[first]
        counts[last] += 1
        total += len(counts)
    return total / ((len(tokens) - window + 1) * window)


def distribution(counts: Counter | dict) -> dict[str, float]:
    total = sum(counts.values())
    if not total:
        return {"<none>": 1.0}
    return {key: count / total for key, count in sorted(counts.items()) if count > 0}


def histogram(lengths: list[int], boundaries: tuple[int, ...]) -> dict[str, float]:
    counts = Counter(str(sum(length >= bound for bound in boundaries)) for length in lengths)
    return distribution(counts)


def js_distance(left: dict[str, float], right: dict[str, float]) -> float:
    """Square root of Jensen–Shannon divergence in bits (bounded in [0, 1])."""
    divergence = 0.0
    for key in sorted(left.keys() | right.keys()):
        a, b = left.get(key, 0.0), right.get(key, 0.0)
        midpoint = (a + b) / 2.0
        if a:
            divergence += 0.5 * a * math.log2(a / midpoint)
        if b:
            divergence += 0.5 * b * math.log2(b / midpoint)
    return math.sqrt(max(0.0, divergence))


def average_distribution(distributions: list[dict[str, float]]) -> dict[str, float]:
    counts: Counter = Counter()
    for values in distributions:
        counts.update(values)
    n = len(distributions)
    return {key: value / n for key, value in sorted(counts.items())}


def auroc(holdout_distances: list[float], contrast_distances: list[float]) -> float | None:
    """Exact Mann-Whitney AUROC: P(contrast > holdout) + 0.5 * P(contrast == holdout)."""
    if not holdout_distances or not contrast_distances:
        return None
    wins = 0.0
    for h in holdout_distances:
        for c in contrast_distances:
            if c > h:
                wins += 1.0
            elif c == h:
                wins += 0.5
    return wins / (len(holdout_distances) * len(contrast_distances))


def cliffs_delta(holdout_distances: list[float], contrast_distances: list[float]) -> float | None:
    auc = auroc(holdout_distances, contrast_distances)
    return None if auc is None else 2.0 * auc - 1.0


def measure(text: str, preset: str = "general") -> dict:
    """Extract full POS-aware stylometric profile and structural diagnostics from text."""
    pseg = _ensure_jieba()
    doc = extract_document(text, preset=preset)
    paragraphs = doc.paragraphs
    if not paragraphs:
        raise ValueError("未提取到正文，请提供 UTF-8 Markdown 或纯文本")

    prose = "\n".join(p.text for p in paragraphs)
    char_units = [u.casefold() for u in UNITS_BASIC.findall(prose)]
    units = len(char_units)
    if not units:
        raise ValueError("未提取到正文单位")

    # POS segmentation across paragraphs (preserving paragraph boundaries)
    word_tokens: list[str] = []
    de_count = 0
    aux_count = 0
    self_acad_terms: Counter = Counter()
    self_pers_terms: Counter = Counter()
    hedging_terms: Counter = Counter()
    boosting_terms: Counter = Counter()
    framing_terms: Counter = Counter()
    discourse_terms: Counter = Counter()
    discourse_cats: Counter = Counter()
    grammar_cats: Counter = Counter()
    reporting_terms: Counter = Counter()

    for para in paragraphs:
        pairs = [(p.word.strip(), p.flag) for p in pseg.cut(para.text) if p.word.strip()]
        for idx_tok, (word, flag) in enumerate(pairs):
            prev_word = pairs[idx_tok - 1][0] if idx_tok > 0 else ""
            next_word = pairs[idx_tok + 1][0] if idx_tok + 1 < len(pairs) else ""
            # Keep non-punctuation tokens for word-level counts and MATTR
            if flag != "x" and UNITS_BASIC.search(word):
                word_tokens.append(word.casefold())

            # Structure particle "的" (POS-filtered)
            if word == "的" and flag in ("uj", "u", "ud"):
                de_count += 1
                continue

            # Other POS-filtered grammatical function words
            if word in ("了", "着", "过") and flag in ("ul", "uz", "ug", "u"):
                aux_count += 1
                grammar_cats["aspect_aux"] += 1
            elif (word == "地" and flag in ("uv", "u")) or (word == "得" and flag in ("ud", "u")):
                aux_count += 1
                grammar_cats["mod_aux"] += 1
            elif word in ("与", "及", "以及", "并", "并且", "或", "或者", "和", "而") and flag in ("c", "p"):
                aux_count += 1
                grammar_cats["coord_conj"] += 1
            elif word in ("但", "但是", "然而", "不过", "却", "反而", "只是") and flag in ("c", "d"):
                aux_count += 1
                grammar_cats["adversative"] += 1
            elif word in ("因此", "因而", "从而", "进而", "由此", "由于", "因为", "所以") and flag in ("c", "p", "d"):
                aux_count += 1
                grammar_cats["causal_seq"] += 1

            # Framing prepositions
            if word in FRAMING:
                framing_terms[word] += 1
                aux_count += 1
                grammar_cats["framing_prep"] += 1

            # Self-reference / academic voice
            if word in SELF_ACADEMIC:
                self_acad_terms[word] += 1
            elif word in SELF_PERSONAL and flag == "r":
                self_pers_terms[word] += 1

            # Hedging & boosting (disambiguate statistical significance "显著" in academic mode)
            if word in HEDGING:
                hedging_terms[word] += 1
            elif word in BOOSTING:
                is_stat_sig = (
                    preset == "academic"
                    and word == "显著"
                    and (
                        prev_word in ("不", "未", "非", "统计", "水平", "上", "均", "仍", "依然", "依旧", "较为", "不够")
                        or next_word in ("水平", "正", "负", "相关", "性", "影响", "提升", "促进", "抑制", "降低", "增强", "改善", "高于", "低于", "为", "通过")
                    )
                )
                if not is_stat_sig:
                    boosting_terms[word] += 1

            # Discourse markers
            cat = DISCOURSE_TO_CAT.get(word)
            if cat is not None:
                # Guard single-char/ambiguous conjunctions via POS when applicable
                if word in ("同时", "另外", "最后", "相反") or flag != "n":
                    discourse_terms[word] += 1
                    discourse_cats[cat] += 1

            # Academic reporting verbs
            if word in REPORTING_VERBS and flag.startswith("v"):
                reporting_terms[word] += 1

    words = max(1, len(word_tokens))
    word_rate = 1000.0 / words
    unit_rate = 1000.0 / units

    # Sentence & clause analysis
    sentences_by_para = [sentence_parts(p.text) for p in paragraphs]
    all_sentences = [s for parts in sentences_by_para for s in parts]
    if not all_sentences:
        all_sentences = [p.text for p in paragraphs]
        sentences_by_para = [[p.text] for p in paragraphs]

    sent_lengths = [len(UNITS_BASIC.findall(s)) for s in all_sentences]
    clause_counts = [len([c for c in CLAUSE_BREAK.split(s) if UNITS_BASIC.search(c)]) for s in all_sentences]
    para_lengths = [len(UNITS_BASIC.findall(p.text)) for p in paragraphs]
    para_sent_counts = [len(parts) for parts in sentences_by_para]

    # Punctuation
    punctuation = Counter(PUNCT_BY_CHAR[ch] for ch in prose if ch in PUNCT_BY_CHAR)
    punctuation["period"] -= len(re.findall(r"(?<=\d)\.(?=\d)", prose))
    punctuation = +punctuation

    # Paragraph opening patterns
    open_discourse = 0
    open_enum = 0
    open_framing = 0
    for p in paragraphs:
        head = p.text[:24]
        is_enum = bool(ENUM_OPEN_RE.match(head))
        is_disc = bool(DISCOURSE_OPEN_RE.match(head))
        is_fram = bool(FRAMING_OPEN_RE.match(head))
        if is_enum:
            open_enum += 1
        if is_disc:
            open_discourse += 1
        if is_fram:
            open_framing += 1

    para_open_trans = sum(
        bool(ENUM_OPEN_RE.match(p.text[:24]) or DISCOURSE_OPEN_RE.match(p.text[:24]))
        for p in paragraphs
    )

    # Stance summary
    self_total = sum(self_acad_terms.values()) + sum(self_pers_terms.values())
    hedge_total = sum(hedging_terms.values())
    boost_total = sum(boosting_terms.values())
    hedge_balance = (
        hedge_total / (hedge_total + boost_total)
        if (hedge_total + boost_total) >= 5
        else None
    )

    p25 = quantile(para_lengths, 0.25)
    p50 = quantile(para_lengths, 0.50)
    p75 = quantile(para_lengths, 0.75)
    para_cv = (p75 - p25) / max(1.0, p50)

    stance_counts = Counter({
        "self_academic": sum(self_acad_terms.values()),
        "self_personal": sum(self_pers_terms.values()),
        "hedging": hedge_total,
        "boosting": boost_total,
        "framing": sum(framing_terms.values()),
    })

    scalars = {
        "self_ref_rate": self_total * word_rate,
        "hedging_rate": hedge_total * word_rate,
        "boosting_rate": boost_total * word_rate,
        "hedge_balance": hedge_balance,
        "de_rate": de_count * word_rate,
        "aux_rate": aux_count * word_rate,
        "mattr_word": mattr(word_tokens, window=50),
        "discourse_rate": sum(discourse_terms.values()) * word_rate,
        "para_open_transition_pct": 100.0 * para_open_trans / len(paragraphs),
        "enum_frame_rate": discourse_cats["enumerative"] * word_rate,
        "sentence_median": quantile(sent_lengths, 0.5),
        "sentence_long_pct": 100.0 * sum(length >= 70 for length in sent_lengths) / len(sent_lengths),
        "clauses_per_sentence": sum(clause_counts) / len(clause_counts),
        "paragraph_median": p50,
        "paragraph_sentences": quantile(para_sent_counts, 0.5),
        "paragraph_cv": para_cv,
        "punct_rate": sum(punctuation.values()) * unit_rate,
        "semicolon_colon_rate": (punctuation["semicolon"] + punctuation["colon"]) * unit_rate,
    }

    distributions = {
        "stance_mix": distribution(stance_counts),
        "grammar_mix": distribution(grammar_cats),
        "discourse_mix": distribution(discourse_cats),
        "sentence_bins": histogram(sent_lengths, SENTENCE_BIN_BOUNDS),
        "paragraph_bins": histogram(para_lengths, PARAGRAPH_BIN_BOUNDS),
        "punctuation": distribution(punctuation),
    }

    observations = {
        "heading_rate": len(doc.headings) * unit_rate,
        "list_rate": doc.list_items * unit_rate,
        "number_rate": len(NUMERIC.findall(prose)) * unit_rate,
        "citation_rate": sum(p.citations for p in paragraphs) * unit_rate,
        "reporting_verb_rate": sum(reporting_terms.values()) * word_rate,
        "paren_note_rate": sum(p.paren_notes for p in paragraphs) * unit_rate,
        "book_quote_rate": sum(p.book_quotes for p in paragraphs) * unit_rate,
    }

    locations = [
        {
            "line": p.line,
            "section": p.section_title,
            "excerpt": p.text[:80],
            "units": size,
            "sentences": len(parts),
            "sentence_max": max(len(UNITS_BASIC.findall(part)) for part in parts),
        }
        for p, size, parts in zip(paragraphs, para_lengths, sentences_by_para)
    ]

    return {
        "units": units,
        "words": words,
        "han_pct": 100.0 * sum(len(t) == 1 and "\u3400" <= t <= "\u9fff" for t in char_units) / units,
        "sentences": len(sent_lengths),
        "paragraphs": len(paragraphs),
        "headings": len(doc.headings),
        "scalars": scalars,
        "distributions": distributions,
        "observations": observations,
        "locations": locations,
        "health": doc.health,
        "signatures": {
            "framing": dict(framing_terms.most_common(12)),
            "discourse": dict(discourse_terms.most_common(12)),
            "hedging": dict(hedging_terms.most_common(10)),
            "boosting": dict(boosting_terms.most_common(10)),
            "reporting": dict(reporting_terms.most_common(10)),
            "self_ref": dict((self_acad_terms + self_pers_terms).most_common(8)),
            "openings": {
                "discourse_pct": 100.0 * open_discourse / len(paragraphs),
                "enum_pct": 100.0 * open_enum / len(paragraphs),
                "framing_pct": 100.0 * open_framing / len(paragraphs),
            },
        },
    }


def _normalize_hard_anchor(value: str) -> str:
    """Normalize benign CJK/ASCII whitespace inside numbers+units (e.g. '2024 年' == '2024年')."""
    if NUMERIC.fullmatch(value):
        return re.sub(r"\s+", "", value)
    return value


def protected_blocks(text: str):
    bibliography = next(
        (
            match.start()
            for match in re.finditer(r"(?m)^ {0,3}#{1,6} +(.+)$", text)
            if END_SECTION.match(match[1])
        ),
        len(text),
    )
    for block in MD_BLOCK.finditer(text, 0, bibliography):
        yield block.start(), block.end(), block[0]
    if bibliography < len(text):
        yield bibliography, len(text), text[bibliography:]


def replace_protected_spans(text: str):
    """Spans skipped during literal replacement (hard anchors + quoted text + blocks)."""
    cursor = 0
    for start, end, value in protected_blocks(text):
        for inline in REPLACE_GUARD.finditer(text, cursor, start):
            yield inline.start(), inline.end(), inline[0]
        yield start, end, value
        cursor = end
    for inline in REPLACE_GUARD.finditer(text, cursor):
        yield inline.start(), inline.end(), inline[0]


def tiered_anchors(text: str) -> tuple[Counter, Counter]:
    """Return (hard_anchors, soft_anchors) counters for tiered verification."""
    hard: Counter = Counter()
    soft: Counter = Counter()
    cursor = 0
    segments: list[tuple[int, int]] = []
    for start, end, value in protected_blocks(text):
        segments.append((cursor, start))
        hard[value.strip()] += 1
        cursor = end
    segments.append((cursor, len(text)))

    for seg_start, seg_end in segments:
        chunk = text[seg_start:seg_end]
        for m in HARD_GUARD.finditer(chunk):
            hard[_normalize_hard_anchor(m[0])] += 1
        for m in SOFT_GUARD.finditer(chunk):
            soft[m[0]] += 1
    return hard, soft


def anchor_delta(before: str, after: str) -> dict:
    """Compare hard and soft anchors between original and candidate drafts."""
    before_hard, before_soft = tiered_anchors(before)
    after_hard, after_soft = tiered_anchors(after)

    def _diff(orig: Counter, cand: Counter) -> list[dict]:
        return [
            {"change": label, "literal": value, "count": count}
            for label, differences in (("缺失", orig - cand), ("新增", cand - orig))
            for value, count in sorted(differences.items())
        ]

    return {
        "hard": _diff(before_hard, after_hard),
        "soft": _diff(before_soft, after_soft),
    }
