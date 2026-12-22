#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["jieba>=0.42.1"]
# ///
"""Build, lint, prepare, audit, fit and verify a reusable Chinese style profile (v2)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))

from measure import (
    DEFAULT_WEIGHTS,
    FAMILY_ORDER,
    HISTOGRAMS,
    OBSERVATIONS,
    PARAGRAPH_BIN_LABELS,
    PRESET_WEIGHTS,
    SCALARS,
    SENTENCE_BIN_LABELS,
    anchor_delta,
    auroc,
    average_distribution,
    cliffs_delta,
    js_distance,
    measure,
    quantile,
    register_user_words,
    replace_protected_spans,
)
from preprocess import (
    OCR_PAGE,
    PRESETS,
    UNITS_BASIC,
    clean_document,
    extract_document,
    inspect_health,
)

SCHEMA = 2
MIN_TRAIN_UNITS = 150
MIN_AUDIT_UNITS = 100
METHOD = "zh-stylometry-v2"
SUFFIXES = {".md", ".txt", ".markdown"}

BUCKET_DISPLAY = {
    "sentence_bins": SENTENCE_BIN_LABELS,
    "paragraph_bins": PARAGRAPH_BIN_LABELS,
    "stance_mix": {
        "self_academic": "学术自指(本文/本研究/笔者)",
        "self_personal": "人称自指(我们/我)",
        "hedging": "审慎限定(Hedging)",
        "boosting": "断言强化(Boosting)",
        "framing": "框定介词(基于/围绕/通过)",
    },
    "grammar_mix": {
        "aspect_aux": "动态助词(了/着/过)",
        "mod_aux": "结构助词(地/得)",
        "coord_conj": "并列连词(与/及/以及/或/而)",
        "adversative": "转折连词(但/然而/不过/却)",
        "causal_seq": "因果递进(因此/从而/进而/由于)",
        "framing_prep": "框定介词(基于/通过/关于/作为)",
    },
    "discourse_mix": {
        "additive": "递进并列(此外/同时/不仅如此)",
        "contrast": "转折对比(然而/不过/相比之下)",
        "causal": "因果推论(因此/由此/鉴于此)",
        "enumerative": "序数分点(一是/第一/其一/首先)",
        "summary": "总结收束(总体来看/综上所述/总之)",
        "meta": "元话语引导(值得注意的是/换言之/具体来看)",
    },
    "punctuation": {
        "comma": "逗号",
        "enumeration": "顿号",
        "period": "句号",
        "colon": "冒号",
        "semicolon": "分号",
        "question": "问号",
        "exclamation": "感叹号",
        "parenthesis": "括号",
        "dash": "破折号",
        "quote": "引号",
    },
}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def json_text(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def atomic_write(path: Path, value: str) -> None:
    """Replace an output file only after it has been written successfully."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(value)
            tmp.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def make_stats(values: list[float]) -> dict[str, float]:
    return dict(zip(("p10", "p50", "p90"), (quantile(values, frac) for frac in (0.1, 0.5, 0.9))))


def matching_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise ValueError(f"找不到路径 {path}")
    return sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in SUFFIXES)


def safe_excerpt(value: str) -> str:
    return value.replace("|", "｜").replace("\n", " ").replace("`", "ˋ").replace("<", "‹").replace(">", "›")


def format_bucket_name(hist_key: str, item_key: str) -> str:
    return BUCKET_DISPLAY.get(hist_key, {}).get(item_key, item_key)


def emit(content: str, path: Path | None) -> None:
    if path is None:
        print(content, end="")
    else:
        atomic_write(path, content)


def forbid_outputs(outputs, *inputs) -> None:
    source_paths = {path.resolve() for path in inputs if path is not None}
    used = set()
    for path in outputs:
        if path is None:
            continue
        resolved = path.resolve()
        if resolved in used or resolved in source_paths:
            raise ValueError(f"输出需要独立路径 {path}")
        used.add(resolved)


# ---------------------------------------------------------------------------
# Subcommand: lint & prepare
# ---------------------------------------------------------------------------

def cmd_lint(args) -> int:
    files = matching_files(args.source)
    if not files:
        raise ValueError("未找到 Markdown 或纯文本文件")
    forbid_outputs((args.out, args.json), args.source)

    results = []
    for path in files:
        raw = read(path)
        health = inspect_health(raw, preset=args.preset)
        rel = Path(os.path.relpath(path.resolve(), Path.cwd())).as_posix()
        results.append({"path": rel, **health})

    clean_count = sum(1 for r in results if r["clean"])
    md_lines = [
        "# 语料健康体检报告",
        "",
        f"模式：`{args.preset}`。共检查 {len(results)} 篇，完全洁净 {clean_count} 篇，发现需注意项 {len(results) - clean_count} 篇。",
        "",
    ]
    for r in results:
        if r["clean"]:
            md_lines.append(f"- [通过] `{r['path']}`：未发现明显版式或噪音残留。")
        else:
            md_lines.append(f"- [需关注] `{r['path']}`：{'；'.join(r['issues'])}。")
            if r["sample_mid_break_lines"]:
                md_lines.append(f"  - 疑似跨页断段行号示例：{r['sample_mid_break_lines']}")
            if r["sample_orphan_footnote_lines"]:
                md_lines.append(f"  - 疑似残留脚注行号示例：{r['sample_orphan_footnote_lines']}")

    if clean_count < len(results):
        md_lines.extend([
            "",
            "建议：运行 `prepare` 生成洁净工作副本并复核清洗日志，再用洁净副本执行 `build`。",
        ])

    emit("\n".join(md_lines) + "\n", args.out)
    if args.json:
        emit(json_text({"preset": args.preset, "total": len(results), "clean": clean_count, "files": results}), args.json)
    return 0


def cmd_prepare(args) -> int:
    source = args.source
    out_dir = args.out
    if source.resolve() == out_dir.resolve():
        raise ValueError("输出目录不能与源目录相同，以保护原稿")
    files = matching_files(source)
    if not files:
        raise ValueError("未找到 Markdown 或纯文本文件")

    out_dir.mkdir(parents=True, exist_ok=True)
    report_items = []
    for path in files:
        rel = Path(path.name) if source.is_file() else path.relative_to(source)
        dest = out_dir / rel
        if dest.resolve() == path.resolve():
            raise ValueError(f"输出文件不能覆盖原稿 {path}")
        raw = read(path)
        cleaned, log = clean_document(raw, preset=args.preset, part=args.part)
        if not cleaned.strip():
            report_items.append({
                "source": str(path),
                "output": None,
                "skipped": "清洗后正文为空",
                "log": log,
            })
            continue
        atomic_write(dest, cleaned)
        report_items.append({
            "source": Path(os.path.relpath(path.resolve(), Path.cwd())).as_posix(),
            "output": Path(os.path.relpath(dest.resolve(), Path.cwd())).as_posix(),
            "stitched_breaks": len(log["stitched_breaks"]),
            "removed_cnki_footers": log["removed_cnki_footers"],
            "removed_html_tables": log["removed_html_tables"],
            "removed_front_meta_lines": log["removed_front_meta_lines"],
            "removed_orphan_footnotes": len(log["removed_orphan_footnotes"]),
            "promoted_headings": len(log["promoted_headings"]),
            "truncated_reason": log["truncated_reason"],
            "details": log,
        })

    report_path = args.report if args.report else (out_dir / "prepare_report.json")
    summary = {
        "preset": args.preset,
        "part": args.part,
        "processed": len(report_items),
        "written": sum(1 for item in report_items if item.get("output")),
        "items": report_items,
    }
    atomic_write(report_path, json_text(summary))
    print(
        json_text({
            "out_dir": str(out_dir),
            "report": str(report_path),
            "processed": summary["processed"],
            "written": summary["written"],
            "total_stitched_breaks": sum(i.get("stitched_breaks", 0) for i in report_items),
            "total_removed_cnki": sum(i.get("removed_cnki_footers", 0) for i in report_items),
            "total_removed_html_tables": sum(i.get("removed_html_tables", 0) for i in report_items),
            "total_removed_orphan_footnotes": sum(i.get("removed_orphan_footnotes", 0) for i in report_items),
        }),
        end="",
    )
    return 0


# ---------------------------------------------------------------------------
# Modeling, Scoring & LOO-CV
# ---------------------------------------------------------------------------

def train_model(documents: list[dict]) -> dict:
    samples = [item["stats"] for item in documents]

    def key_stats(section: str, keys) -> dict:
        result = {}
        for key in keys:
            values = [sample[section][key] for sample in samples if sample[section].get(key) is not None]
            if values:
                result[key] = make_stats(values)
        return result

    distributions = {}
    for key in HISTOGRAMS:
        examples = [sample["distributions"][key] for sample in samples]
        target = average_distribution(examples)
        distributions[key] = {
            "target": target,
            "training_deviation": make_stats([js_distance(example, target) for example in examples]),
        }

    return {
        "scalars": key_stats("scalars", SCALARS),
        "observations": key_stats("observations", OBSERVATIONS),
        "distributions": distributions,
        "paragraph_units": make_stats([p["units"] for s in samples for p in s["locations"]]),
        "sentence_max": make_stats([p["sentence_max"] for s in samples for p in s["locations"]]),
    }


def score(stats: dict, model: dict, weights: dict[str, float], feature_subset=None) -> dict:
    families: dict[str, list[float]] = defaultdict(list)
    features = {}
    for key, (group, label, floor) in SCALARS.items():
        value = stats["scalars"].get(key)
        if key not in model["scalars"] or value is None or (feature_subset is not None and key not in feature_subset):
            continue
        band = model["scalars"][key]
        scale = max(floor, (band["p90"] - band["p10"]) / 2.0)
        standardized = abs(value - band["p50"]) / scale
        distance = standardized / (1.0 + standardized)
        direction = "偏高" if value > band["p90"] else "偏低" if value < band["p10"] else "在参考区间"
        features[key] = {
            "group": group,
            "label": label,
            "value": value,
            "distance": distance,
            "direction": direction,
            "target": band,
        }
        families[group].append(distance)

    for key, (group, label) in HISTOGRAMS.items():
        if feature_subset is not None and key not in feature_subset:
            continue
        reference = model["distributions"][key]
        value = js_distance(stats["distributions"][key], reference["target"])
        band = reference["training_deviation"]
        features[key] = {
            "group": group,
            "label": label,
            "value": value,
            "distance": value,
            "direction": "偏离构成" if value > band["p90"] else "在参考区间",
            "target": band,
        }
        families[group].append(value)

    distances = {group: mean(values) for group, values in families.items()}
    combined = sum(distances[g] * weights[g] for g in distances) / sum(weights[g] for g in distances)
    return {"distance": combined, "groups": distances, "features": features}


def loo_cross_validation(train_items: list[dict], weights: dict[str, float]) -> list[dict]:
    """Leave-One-Out CV on training corpus to assess internal cohesion and spot outliers."""
    if len(train_items) < 4:
        return []
    results = []
    for idx, held in enumerate(train_items):
        others = [item for i, item in enumerate(train_items) if i != idx]
        sub_model = train_model(others)
        res = score(held["stats"], sub_model, weights)
        results.append({
            "path": held["path"],
            "distance": res["distance"],
            "groups": res["groups"],
            "health_issues": held["stats"]["health"].get("issues", []),
        })
    dists = [r["distance"] for r in results]
    p50 = quantile(dists, 0.5)
    spread = max(0.05, quantile(dists, 0.9) - quantile(dists, 0.1))
    threshold = p50 + 1.25 * spread
    for r in results:
        r["outlier"] = r["distance"] > threshold
    return results


def signatures(text: str, preset: str) -> tuple[str, set]:
    doc = extract_document(text, preset=preset)
    tokens = [u.casefold() for p in doc.paragraphs for u in UNITS_BASIC.findall(p.text)]
    fingerprint = hashlib.sha256(" ".join(tokens).encode()).hexdigest()
    shingles = set(zip(tokens, tokens[1:], tokens[2:], tokens[3:], tokens[4:]))
    return fingerprint, shingles


def read_corpus(args, preset: str) -> dict[str, list[dict]]:
    sets = {"train": matching_files(args.corpus)}
    if args.holdout:
        sets["holdout"] = matching_files(args.holdout)
        if not sets["holdout"]:
            raise ValueError("留出目录中没有 Markdown 或纯文本文件")
    if args.contrast:
        sets["contrast"] = matching_files(args.contrast)
        if not sets["contrast"]:
            raise ValueError("对照目录中没有 Markdown 或纯文本文件")

    items: dict[str, list[dict]] = defaultdict(list)
    seen = []
    for role, paths in sets.items():
        for path in paths:
            raw = read(path)
            if any(OCR_PAGE.fullmatch(line.strip()) for line in raw.splitlines()):
                raise ValueError(f"{path} 含 OCR 页码标题。请先运行 `prepare` 清洗或提供已校对正文")
            try:
                stats = measure(raw, preset=preset)
            except ValueError as error:
                raise ValueError(f"{path}: {error}") from error
            if stats["units"] < MIN_TRAIN_UNITS or stats["han_pct"] < 50:
                raise ValueError(f"{path} 需要至少 {MIN_TRAIN_UNITS} 个正文单位，且汉字至少占 50%")
            if args.strict_health and not stats["health"]["clean"]:
                raise ValueError(
                    f"{path} 存在未清洗的版式噪音（{'；'.join(stats['health']['issues'])}），请先运行 `prepare`"
                )
            fingerprint, shingles = signatures(raw, preset=preset)
            for previous, other in seen:
                union_len = len(shingles | other)
                min_len = min(len(shingles), len(other))
                if fingerprint == previous["sha256_body"] or (
                    union_len and len(shingles & other) / union_len >= 0.82
                ) or (min_len and len(shingles & other) / min_len >= 0.90):
                    raise ValueError(f"检测到重复、近似重复或节选 {previous['path']} / {path}，请按原始文章去重")
            item = {
                "path": Path(os.path.relpath(path.resolve(), Path.cwd())).as_posix(),
                "sha256_body": fingerprint,
                "stats": stats,
            }
            seen.append((item, shingles))
            items[role].append(item)

    if not args.holdout and len(items["train"]) >= 5:
        ordered = sorted(items["train"], key=lambda item: item["sha256_body"])
        count = max(1, len(ordered) // 5)
        items["holdout"], items["train"] = ordered[:count], ordered[count:]
    if len(items["train"]) < 3:
        raise ValueError("至少需要三篇独立训练文章。请以文档为单位提供样本")
    return items


def load_options(path: Path | None, preset: str) -> tuple[dict[str, float], float, list[dict]]:
    base_weights = dict(PRESET_WEIGHTS[preset])
    if path is None:
        return base_weights, 0.01, []
    config = json.loads(read(path))
    allowed = {"weights", "min_improvement", "replacements"}
    if not isinstance(config, dict) or config.keys() - allowed:
        raise ValueError("配置仅支持 weights、min_improvement、replacements")
    overrides = config.get("weights", {})
    if not isinstance(overrides, dict) or overrides.keys() - DEFAULT_WEIGHTS.keys():
        raise ValueError(f"权重键必须是现有特征组名：{', '.join(DEFAULT_WEIGHTS.keys())}")
    weights = base_weights | overrides
    if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in weights.values()):
        raise ValueError("特征组权重必须是有限正数")
    minimum = config.get("min_improvement", 0.01)
    if type(minimum) not in (int, float) or not 0 < minimum < 1:
        raise ValueError("最低改善量必须介于 0 和 1 之间")
    replacements = config.get("replacements", [])
    if not isinstance(replacements, list) or any(
        not isinstance(pair, dict)
        or pair.keys() != {"from", "to"}
        or not all(isinstance(v, str) and "\n" not in v and "\r" not in v for v in pair.values())
        or not pair["from"].strip()
        or pair["from"] == pair["to"]
        for pair in replacements
    ):
        raise ValueError('替换规则使用 [{"from": "原文", "to": "改文"}]，仅接受单行表达')
    if len({pair["from"] for pair in replacements}) != len(replacements):
        raise ValueError("同一原文只能定义一条替换")
    return weights, minimum, replacements


def render_style_brief(
    title: str,
    scope: str,
    preset: str,
    train_items: list[dict],
    representative: list[dict],
    calibration: dict,
    loo_results: list[dict],
    model: dict,
) -> str:
    """Generate a quantitative-to-rhetorical bridge brief to guide rules.md & fewshot.md."""
    agg = {k: Counter() for k in ("framing", "discourse", "hedging", "boosting", "reporting", "self_ref")}
    open_disc, open_enum, open_fram = [], [], []
    health_warnings = []

    for item in train_items:
        sig = item["stats"]["signatures"]
        for k in agg:
            agg[k].update(sig[k])
        open_disc.append(sig["openings"]["discourse_pct"])
        open_enum.append(sig["openings"]["enum_pct"])
        open_fram.append(sig["openings"]["framing_pct"])
        issues = item["stats"]["health"].get("issues", [])
        if issues:
            health_warnings.append(f"`{item['path']}`：{'；'.join(issues)}")

    def _fmt_top(counter: Counter, n: int = 8) -> str:
        if not counter:
            return "（训练语料中未显著出现）"
        return "、".join(f"{w}({c})" for w, c in counter.most_common(n))

    lines = [
        f"# {title} — 蒸馏风格画像（供提炼 rules.md 与 fewshot.md）",
        "",
        f"- **适用范围**：{scope}",
        f"- **预设模式**：`{preset}` · **校准状态**：`{calibration['status']}`",
        f"- **语料规模**：训练 {calibration['training_documents']} 篇 / 留出 {calibration['holdout_documents']} 篇 / 对照 {calibration['contrast_documents']} 篇",
    ]
    if calibration.get("auroc") is not None:
        lines.append(
            f"- **区分度验证**：AUROC = `{calibration['auroc']:.3f}`，Cliff's δ = `{calibration['cliffs_delta']:.3f}`，"
            f"留出中位数 `{calibration['holdout_distances']['p50']:.3f}` vs 对照中位数 `{calibration['contrast_distances']['p50']:.3f}`"
        )
    if calibration.get("loo_distances"):
        loo = calibration["loo_distances"]
        outliers = [r["path"] for r in loo_results if r["outlier"]]
        lines.append(
            f"- **训练内部一致性（LOO-CV）**：P10–P90 = `{loo['p10']:.3f}–{loo['p90']:.3f}`（中位数 `{loo['p50']:.3f}`）"
            + (f"；⚠️ 疑似离群样本：{', '.join(f'`{p}`' for p in outliers)}" if outliers else "；未检出显著离群样本")
        )

    if health_warnings:
        lines.extend(["", "## 语料健康提醒", ""])
        lines.append("以下训练文档仍残留部分版式或断段特征（建议先用 `prepare` 清洗后重建以获得更精确轮廓）：")
        lines.extend(f"- {w}" for w in health_warnings)

    lines.extend([
        "",
        "## 高频语言与修辞特征（训练语料汇总）",
        "",
        f"- **高频框定介词**：{_fmt_top(agg['framing'], 10)}",
        f"- **高频话语与逻辑衔接**：{_fmt_top(agg['discourse'], 10)}",
        f"- **高频审慎限定（Hedging）**：{_fmt_top(agg['hedging'], 8)}",
        f"- **高频断言强化（Boosting）**：{_fmt_top(agg['boosting'], 8)}",
        f"- **高频学术引述动词**：{_fmt_top(agg['reporting'], 10)}",
        f"- **高频视角与自指词**：{_fmt_top(agg['self_ref'], 6)}",
        f"- **段首展开模式（中位数）**：逻辑衔接开头 `{quantile(open_disc, 0.5):.1f}%` · "
        f"序数分点开头 `{quantile(open_enum, 0.5):.1f}%` · 框定语境开头 `{quantile(open_fram, 0.5):.1f}%`",
        "",
        "## 结构观察（中位数 / P10–P90）",
        "",
    ])
    for key, label in OBSERVATIONS.items():
        band = model["observations"].get(key)
        if band:
            lines.append(f"- **{label}**：`{band['p50']:.2f}`（P10–P90：`{band['p10']:.2f}–{band['p90']:.2f}`）")

    lines.extend([
        "",
        "## 代表性训练段落定位（已剥离前置元数据与尾注）",
        "",
    ])
    for item in representative[:3]:
        locs = item["stats"]["locations"]
        picks = [("开篇", locs[0]), ("中段", locs[len(locs) // 2]), ("收束", locs[-1])]
        lines.append(f"### `{item['path']}`")
        for role, loc in picks:
            lines.append(
                f"- **{role}**（第 {loc['line']} 行，节「{safe_excerpt(loc['section'])}」，{loc['units']} 单位 / {loc['sentences']} 句）："
                f"「{safe_excerpt(loc['excerpt'])}…」"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Subcommand: build
# ---------------------------------------------------------------------------

def load_userdict(path: Path | None) -> list[list]:
    """Parse a jieba-compatible userdict file (word [freq] [tag], '#' comments allowed)."""
    if path is None:
        return []
    entries: list[list] = []
    seen: set[str] = set()
    for raw in read(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        word = parts[0]
        if word in seen:
            continue
        seen.add(word)
        freq = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 5000
        tag = parts[2] if len(parts) >= 3 else "n"
        entries.append([word, freq, tag])
    return entries


def cmd_build(args) -> int:
    target = args.out
    if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*-style", target.name) or len(target.name) > 64:
        raise ValueError("输出目录名需用小写字母、数字和连字符，并以 -style 结尾")
    if target.exists() or target.is_symlink():
        raise ValueError(f"输出目录已存在 {target}，请先生成到独立同名暂存位置再核对更新")
    for label in (args.title, args.scope):
        if not label.strip() or any(ch in label for ch in "\r\n"):
            raise ValueError("标题和范围须为非空单行文本")

    preset = args.preset
    custom_words = load_userdict(args.userdict)
    if custom_words:
        register_user_words(custom_words)
    weights, minimum, replacements = load_options(args.config, preset)
    items = read_corpus(args, preset)
    model = train_model(items["train"])
    loo_results = loo_cross_validation(items["train"], weights)

    evaluation = {"loo": loo_results, "holdout": [], "contrast": []}
    manifest = {}
    for role in ("train", "holdout", "contrast"):
        manifest[role] = []
        for item in items[role]:
            manifest[role].append({
                "path": item["path"],
                "sha256_body": item["sha256_body"],
                "units": item["stats"]["units"],
                "words": item["stats"]["words"],
                "paragraphs": item["stats"]["paragraphs"],
                "health_issues": item["stats"]["health"].get("issues", []),
            })
            if role != "train":
                res = score(item["stats"], model, weights)
                evaluation[role].append({
                    "path": item["path"],
                    "distance": res["distance"],
                    "groups": res["groups"],
                })

    heldout = [x["distance"] for x in evaluation["holdout"]]
    controls = [x["distance"] for x in evaluation["contrast"]]
    loo_dists = [x["distance"] for x in loo_results]
    auc = auroc(heldout, controls)
    delta = cliffs_delta(heldout, controls)

    if len(heldout) >= 2 and len(controls) >= 2 and auc is not None:
        if auc >= 0.80 and quantile(heldout, 0.5) < quantile(controls, 0.5):
            status = "小样本已校准"
        elif auc >= 0.60 and quantile(heldout, 0.5) < quantile(controls, 0.5):
            status = "弱区分（分布有重叠）"
        else:
            status = "对照区分未验证"
    elif len(loo_dists) >= 4:
        status = "仅内部留一验证（缺对照）"
    else:
        status = "探索性"

    calibration = {
        "status": status,
        "preset": preset,
        "training_documents": len(items["train"]),
        "holdout_documents": len(heldout),
        "contrast_documents": len(controls),
        "loo_distances": make_stats(loo_dists) if loo_dists else None,
        "loo_outliers": [r["path"] for r in loo_results if r["outlier"]],
        "holdout_distances": make_stats(heldout) if heldout else None,
        "contrast_distances": make_stats(controls) if controls else None,
        "auroc": auc,
        "cliffs_delta": delta,
    }

    profile = {
        "schema": SCHEMA,
        "method": METHOD,
        "preset": preset,
        "name": target.name,
        "title": args.title,
        "scope": args.scope,
        "weights": weights,
        "min_improvement": minimum,
        "replacements": replacements,
        "custom_words": custom_words,
        "calibration": calibration,
        "model": model,
    }

    skill_description = (
        f"使用{args.title}文风审查、改写已有文稿，或按题目、提纲和素材撰写新稿。适用范围为{args.scope}。"
    )
    skill_md = (
        f"---\nname: {target.name}\ndescription: {json.dumps(skill_description, ensure_ascii=False)}\n---\n\n"
        f"# {args.title}\n\n"
        f"使用同目录的 [profile.json](profile.json)、[rules.md](rules.md)、[fewshot.md](fewshot.md) 与 [style_brief.md](style_brief.md)，"
        "按 [fit.md](references/fit.md) 中的审查、改写和起草入口执行。"
        "若需量化检查与验收，可另行安装 `style-distillation` skill 提供脚本；未安装时可依据上述画像与规则人工执行同样流程。"
        "项目路径为 `.agents/skills`。\n"
    )

    rule_lines = [
        "# 文风规则",
        "",
        f"适用范围为{args.scope}。预设模式：`{preset}`；校准状态：「{status}」。",
        "完整量化分布见 [profile.json](profile.json)，高频词与代表段落画像见 [style_brief.md](style_brief.md)。",
        "",
        "## 量化参考区间",
        "",
        "| 特征组 | 指标 | 中位数 | 训练 P10–P90 |",
        "|---|---|---:|---:|",
    ]
    for key, (group, label, _) in SCALARS.items():
        band = model["scalars"].get(key)
        if band:
            rule_lines.append(f"| {group} | {label} | {band['p50']:.2f} | {band['p10']:.2f}–{band['p90']:.2f} |")
    rule_lines.extend([
        "",
        "## 可执行编辑规则（待结合 style_brief.md 与样本段落补全）",
        "",
        "1. **视角与情态**：写明自指偏好（如本文/本研究 vs 零主语）、审慎限定与断言克制规则。",
        "2. **逻辑衔接与段落推进**：写明段首过渡方式、序数框架（如一是/第一/其一）与总结收束动作。",
        "3. **句法与标点节奏**：写明句长、分句密度、长定语处理及分号/冒号/括号使用边界。",
        "4. **保留原则**：明确哪些专业术语、引文归属与原意限定不可改写。",
    ])

    representative = sorted(items["train"], key=lambda item: score(item["stats"], model, weights)["distance"])
    examples = [
        "# 样本定位",
        "",
        "以下位置来自拟合距离最近的训练文章（已跳过元数据与尾注）。请抽读原稿并提炼 2–3 组「改前/改后」对照短例。",
        "",
    ]
    for item in representative[:3]:
        locs = item["stats"]["locations"]
        for role, loc in (("开篇", locs[0]), ("中段", locs[len(locs) // 2]), ("收束", locs[-1])):
            examples.append(
                f"- {role}见 `{item['path']}:{loc['line']}`（{loc['units']} 单位）：「{safe_excerpt(loc['excerpt'][:55])}…」"
            )

    brief_md = render_style_brief(
        args.title, args.scope, preset, items["train"], representative, calibration, loo_results, model
    )

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".style-build-") as staging:
        folder = Path(staging) / target.name
        folder.mkdir()
        eval_set = folder / "eval_set"
        eval_set.mkdir()
        artifacts = {
            folder / "SKILL.md": skill_md,
            folder / "profile.json": json_text(profile),
            folder / "rules.md": "\n".join(rule_lines) + "\n",
            folder / "fewshot.md": "\n".join(examples) + "\n",
            folder / "style_brief.md": brief_md,
            folder / "references" / "fit.md": (
                Path(__file__).resolve().parents[1] / "references" / "fit.md"
            ).read_text(encoding="utf-8"),
            eval_set / "manifest.json": json_text(manifest),
            eval_set / "calibration.json": json_text(evaluation),
            eval_set / "regressions.md": (
                "# 回归样例\n\n"
                "遇到真实回归时记录输入、应保事实、失败特征、评审结论和校验命令。"
                "将样例留在回归集中，按文档追踪它与训练及留出集的关系。\n"
            ),
        }
        if custom_words:
            artifacts[folder / "userdict.txt"] = (
                "# 领域自定义词典（词 词频 词性），由 style.py 自动注入 jieba\n"
                + "\n".join(f"{w} {f} {t}" for w, f, t in custom_words)
                + "\n"
            )
        for path, content in artifacts.items():
            path.write_text(content, encoding="utf-8")
        folder.rename(target)

    print(json_text({"style_skill": str(target), "calibration": calibration}), end="")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: audit, apply, verify
# ---------------------------------------------------------------------------

def load_profile(path: Path) -> dict:
    if path.is_dir():
        path = path / "profile.json"
    profile = json.loads(read(path))
    if profile.get("schema") != SCHEMA or profile.get("method") != METHOD:
        raise ValueError(
            f"Profile 版本不兼容（期望 schema={SCHEMA}, method={METHOD}；"
            f"实际 schema={profile.get('schema')}, method={profile.get('method')}）。请使用当前脚本重新 build。"
        )
    if profile.get("custom_words"):
        register_user_words(profile["custom_words"])
    return profile


def diagnose(stats: dict, result: dict, profile: dict) -> list[dict]:
    evidence = []
    model = profile["model"]
    for key, feature in result["features"].items():
        if feature["direction"] == "在参考区间":
            continue
        row = {"key": key, **feature}
        if key in HISTOGRAMS:
            actual = stats["distributions"][key]
            expect = model["distributions"][key]["target"]
            parts = sorted(
                actual.keys() | expect.keys(),
                key=lambda part: (-abs(actual.get(part, 0.0) - expect.get(part, 0.0)), part),
            )
            row["buckets"] = [
                {
                    "item": part,
                    "label": format_bucket_name(key, part),
                    "draft": actual.get(part, 0.0),
                    "target": expect.get(part, 0.0),
                }
                for part in parts[:3]
            ]
        evidence.append(row)

    by_group = {}
    for row in sorted(evidence, key=lambda item: (-item["distance"], item["key"])):
        by_group.setdefault(row["group"], row)
    return sorted(
        by_group.values(),
        key=lambda row: (-profile["weights"][row["group"]] * result["groups"][row["group"]], FAMILY_ORDER[row["group"]]),
    )[:5]


def low_sample(stats: dict) -> bool:
    return stats["units"] < MIN_AUDIT_UNITS or stats["sentences"] < 4 or stats["han_pct"] < 50


def reading_flags(stats: dict, profile: dict) -> dict:
    model = profile["model"]
    units_limit = max(80.0, 1.35 * model["paragraph_units"]["p90"])
    sentence_limit = max(50.0, 1.35 * model["sentence_max"]["p90"])
    return {
        "paragraph_limit": units_limit,
        "sentence_limit": sentence_limit,
        "paragraphs": [
            p for p in stats["locations"] if p["units"] >= units_limit or p["sentence_max"] >= sentence_limit
        ],
    }


def anchors_required(path: Path | None, text: str) -> list[str]:
    if path is None:
        return []
    lines = [line.strip() for line in read(path).splitlines() if line.strip()]
    return [line for line in dict.fromkeys(lines) if line not in text]


def audit_text(text: str, profile: dict, facts: Path | None) -> dict:
    preset = profile.get("preset", "general")
    stats = measure(text, preset=preset)
    result = score(stats, profile["model"], profile["weights"])
    return {
        "distance": result["distance"],
        "groups": result["groups"],
        "features": result["features"],
        "stats": stats,
        "low_sample": low_sample(stats),
        "diagnosis": diagnose(stats, result, profile),
        "readability": reading_flags(stats, profile),
        "missing_required": anchors_required(facts, text),
        "health": stats["health"],
    }


def audit_markdown(report: dict, profile: dict) -> str:
    stats = report["stats"]
    output = [
        "# 文风审查",
        "",
        f"目标为 **{profile['title']}**（预设：`{profile.get('preset', 'general')}`，校准状态：「{profile['calibration']['status']}」）。",
        (
            f"综合距离 **{report['distance']:.3f}**（越低越接近目标轮廓）。"
            f"正文 {stats['units']} 单位 / {stats['words']} 词，{stats['sentences']} 句，{stats['paragraphs']} 段。"
        ),
    ]
    if report["low_sample"]:
        output.append("⚠️ 正文较短或与中文特征口径不匹配，分数仅作定位参考。")
    if not report["health"]["clean"]:
        output.append(f"⚠️ 稿件检测到版式噪音（{'；'.join(report['health']['issues'])}），建议先用 `prepare` 清洗以获更准度量。")

    output.extend(["", "## 各特征组距离", ""])
    for group in FAMILY_ORDER:
        if group in report["groups"]:
            output.append(f"- {group}：{report['groups'][group]:.3f}（权重 {profile['weights'][group]:.2f}）")

    output.extend(["", "## 优先处理", ""])
    for row in report["diagnosis"]:
        band = row["target"]
        output.append(
            f"- **{row['group']}**「{row['label']}」{row['direction']}：稿件 `{row['value']:.2f}`，"
            f"训练参考区间 `{band['p10']:.2f}–{band['p90']:.2f}`。"
        )
        if row.get("buckets"):
            changes = "，".join(
                f"{safe_excerpt(item['label'])} {item['draft']:.1%} → {item['target']:.1%}"
                for item in row["buckets"]
            )
            output.append(f"  - 偏离最大的分布项：{changes}（稿件 → 目标）。")
    if not report["diagnosis"]:
        output.append("量化特征中未发现超出训练参考区间的项目。")

    output.extend(["", "## 异常句段定位", ""])
    for row in report["readability"]["paragraphs"][:10]:
        output.append(
            f"- 第 {row['line']} 行（节「{safe_excerpt(row['section'])}」）：段长 {row['units']}，段内最长句 {row['sentence_max']}。"
            f"片段「{safe_excerpt(row['excerpt'][:65])}」"
        )
    if not report["readability"]["paragraphs"]:
        output.append("未标出异常长的句段。")

    output.extend(["", "## 结构与学术观察", ""])
    for key, label in OBSERVATIONS.items():
        val = stats["observations"][key]
        band = profile["model"]["observations"].get(key)
        ref = f"（训练中位数 {band['p50']:.2f}，P10–P90 {band['p10']:.2f}–{band['p90']:.2f}）" if band else ""
        output.append(f"- {label}：{val:.2f} {ref}")

    if report["missing_required"]:
        output.extend(["", "## 缺失的必留原文", ""])
        output.extend(f"- {safe_excerpt(value)}" for value in report["missing_required"])

    return "\n".join(output) + "\n"


def cmd_audit(args) -> int:
    profile_file = args.profile / "profile.json" if args.profile.is_dir() else args.profile
    forbid_outputs((args.out, args.json), args.draft, args.facts, profile_file)
    profile = load_profile(args.profile)
    result = audit_text(read(args.draft), profile, args.facts)
    emit(audit_markdown(result, profile), args.out)
    if args.json:
        emit(json_text(result), args.json)
    return 0


def replace_literals(text: str, replacements: list[dict]) -> tuple[str, Counter]:
    if not replacements:
        return text, Counter()
    mapping = {pair["from"]: pair["to"] for pair in replacements}
    expressions = re.compile("|".join(re.escape(key) for key in sorted(mapping, key=len, reverse=True)))
    applied: Counter = Counter()

    def replace(match: re.Match) -> str:
        applied[match[0]] += 1
        return mapping[match[0]]

    pieces = []
    cursor = 0
    for start, end, value in replace_protected_spans(text):
        pieces.append(expressions.sub(replace, text[cursor:start]))
        pieces.append(value)
        cursor = end
    pieces.append(expressions.sub(replace, text[cursor:]))
    return "".join(pieces), applied


def cmd_apply(args) -> int:
    profile_file = args.profile / "profile.json" if args.profile.is_dir() else args.profile
    forbid_outputs((args.out,), args.draft, profile_file)
    profile = load_profile(args.profile)
    original = read(args.draft)
    result, applied = replace_literals(original, profile["replacements"])
    if anchor_delta(original, result)["hard"]:
        raise ValueError("替换会改变强受保护锚点，未写出候选稿")
    emit(result, args.out)
    print(json_text({"candidate": str(args.out), "applied": dict(applied)}), end="")
    return 0


def cmd_verify(args) -> int:
    profile_file = args.profile / "profile.json" if args.profile.is_dir() else args.profile
    forbid_outputs((args.out, args.json), args.original, args.candidate, args.facts, profile_file)
    profile = load_profile(args.profile)
    preset = profile.get("preset", "general")
    before, after = read(args.original), read(args.candidate)
    original, candidate = measure(before, preset=preset), measure(after, preset=preset)

    base = score(original, profile["model"], profile["weights"])
    proposed = score(candidate, profile["model"], profile["weights"])
    comparable = base["features"].keys() & proposed["features"].keys()
    base = score(original, profile["model"], profile["weights"], comparable)
    proposed = score(candidate, profile["model"], profile["weights"], comparable)
    improvement = base["distance"] - proposed["distance"]

    delta = anchor_delta(before, after)
    hard_anchors = delta["hard"]
    soft_anchors = delta["soft"]
    missing = anchors_required(args.facts, after)

    base_flags, candidate_flags = reading_flags(original, profile), reading_flags(candidate, profile)
    base_rate = len(base_flags["paragraphs"]) / original["paragraphs"]
    candidate_rate = len(candidate_flags["paragraphs"]) / candidate["paragraphs"]

    style_pass = improvement >= profile["min_improvement"] and not (low_sample(original) or low_sample(candidate))
    anchors_pass = not (hard_anchors or missing)
    reading_pass = candidate_rate <= base_rate
    eligible = style_pass and anchors_pass and reading_pass

    report = {
        "eligible_for_editorial_review": eligible,
        "style": {
            "pass": style_pass,
            "before": base["distance"],
            "after": proposed["distance"],
            "improvement": improvement,
            "min_improvement": profile["min_improvement"],
            "before_groups": base["groups"],
            "after_groups": proposed["groups"],
            "low_sample": low_sample(original) or low_sample(candidate),
        },
        "literal_anchors": {
            "pass": anchors_pass,
            "hard_changes": hard_anchors,
            "soft_warnings": soft_anchors,
            "missing_required": missing,
        },
        "readability_proxy": {
            "pass": reading_pass,
            "before_rate": base_rate,
            "after_rate": candidate_rate,
            "locations": candidate_flags["paragraphs"],
        },
        "editorial_review": "待核对语义、事实、引文归属与可读性",
    }

    label = "可进入编辑复核" if eligible else "回退或修订候选稿"
    lines = [
        "# 文风改写验收",
        "",
        f"机器检查结论为「**{label}**」。",
        "",
        f"- 风格距离：`{base['distance']:.3f}` → `{proposed['distance']:.3f}`，"
        f"改善 `{improvement:.3f}`（最低要求 `{profile['min_improvement']:.3f}`）。"
        + (" 样本不足以据此自动通过。" if report["style"]["low_sample"] else ""),
        f"- 强锚点变化：{sum(r['count'] for r in hard_anchors)} 处，缺失必留片段：{len(missing)} 条。",
        f"- 软提醒变化（引号/括号注释，不阻断通过）：{sum(r['count'] for r in soft_anchors)} 处。",
        f"- 异常长句段比例：`{base_rate:.1%}` → `{candidate_rate:.1%}`。",
        "- 编辑复核待确认：事实、论点、否定与限定条件、引文归属以及实际自然度。",
    ]
    if hard_anchors:
        lines.extend(["", "## 强锚点差异（须核对修复）", ""])
        for row in hard_anchors[:15]:
            lines.append(f"- {row['change']} {row['count']} 次「{safe_excerpt(row['literal'][:120])}」")
    if missing:
        lines.extend(["", "## 缺失必留原文", ""])
        for value in missing[:15]:
            lines.append(f"- 缺失「{safe_excerpt(value)}」")
    if soft_anchors:
        lines.extend(["", "## 软提醒（引号或括号注释变动，请编辑复核）", ""])
        for row in soft_anchors[:12]:
            lines.append(f"- {row['change']} {row['count']} 次「{safe_excerpt(row['literal'][:100])}」")
    if candidate_flags["paragraphs"]:
        lines.extend(["", "## 候选稿中较长的句段", ""])
        for row in candidate_flags["paragraphs"][:10]:
            lines.append(f"- 第 {row['line']} 行起，段长 {row['units']}，段内最长句 {row['sentence_max']}。")

    emit("\n".join(lines) + "\n", args.out)
    if args.json:
        emit(json_text(report), args.json)
    return 0 if eligible else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    lint_cmd = commands.add_parser("lint", help="检查语料中的 OCR、水印、表格、断段与元数据残留")
    lint_cmd.add_argument("source", type=Path)
    lint_cmd.add_argument("--preset", choices=PRESETS, default="general")
    lint_cmd.add_argument("--out", type=Path)
    lint_cmd.add_argument("--json", type=Path)
    lint_cmd.set_defaults(handler=cmd_lint)

    prep_cmd = commands.add_parser("prepare", help="生成洁净可复核的语料工作副本（绝不改动原稿）")
    prep_cmd.add_argument("source", type=Path)
    prep_cmd.add_argument("--out", required=True, type=Path)
    prep_cmd.add_argument("--preset", choices=PRESETS, default="academic")
    prep_cmd.add_argument("--part", choices=("body", "abstract", "all"), default="body")
    prep_cmd.add_argument("--report", type=Path)
    prep_cmd.set_defaults(handler=cmd_prepare)

    create = commands.add_parser("build", help="从语料生成可复用的 xxx-style 文风 skill")
    create.add_argument("--corpus", required=True, type=Path)
    create.add_argument("--holdout", type=Path)
    create.add_argument("--contrast", type=Path)
    create.add_argument("--preset", choices=PRESETS, default="general")
    create.add_argument("--config", type=Path)
    create.add_argument("--userdict", type=Path, help="领域自定义词典文件（每行：词 [词频] [词性]）")
    create.add_argument("--out", required=True, type=Path)
    create.add_argument("--title", required=True)
    create.add_argument("--scope", required=True)
    create.add_argument("--strict-health", action="store_true", help="语料含未清洗噪音时拒绝建包")
    create.set_defaults(handler=cmd_build)

    review = commands.add_parser("audit", help="定位稿件与目标文风轮廓的差异")
    review.add_argument("draft", type=Path)
    review.set_defaults(handler=cmd_audit)

    rule = commands.add_parser("apply", help="执行已配置的字面替换，另存候选稿")
    rule.add_argument("draft", type=Path)
    rule.set_defaults(handler=cmd_apply)

    check = commands.add_parser("verify", help="比较原稿与候选稿（风格改善 + 分级锚点验收）")
    check.add_argument("original", type=Path)
    check.add_argument("candidate", type=Path)
    check.set_defaults(handler=cmd_verify)

    for command in (review, rule, check):
        command.add_argument("--profile", required=True, type=Path)
        command.add_argument("--out", type=Path, required=command is rule)
    for command in (review, check):
        command.add_argument("--json", type=Path)
        command.add_argument("--facts", type=Path, help="需逐字保留的片段，每行一条")

    args = parser.parse_args()
    try:
        return args.handler(args) or 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"style: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
