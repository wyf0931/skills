# 从语料建立可复用文风

脚本采用 PEP 723 内联依赖（`jieba`），在项目根目录通过 `uv run` 直接执行，无需手动配置虚拟环境。

## 1. 语料准备与体检

明确文种、场景、预期读者，以及要拟合的文字部位（全文、摘要、正文节选差异较大时分开建包）。每篇源文档对应一个 UTF-8 Markdown 或纯文本文件。

* **样本划分**：尽量采集不同主题的同类文章，至少 **3 篇**独立训练文章（建议 **5 篇以上**以启用留一交叉验证 LOO-CV）。条件允许时，另准备 **2 篇以上**目标文风留出集，以及 **2 篇以上**同题材/近似篇幅的其他文风对照集。同一原稿的版本与节选只保留一份且不可跨集合泄漏。未单独指定留出集且训练 ≥5 篇时，脚本按正文哈希固定划出约 1/5。
* **语料体检（`lint`）**：先扫描目录中的 OCR 页码、CNKI 版权水印、HTML 表格、学术前置元数据、文末英文 Abstract、无 `#` 中文标题、疑似残留脚注与跨页句中断段。
* **可逆清洗（`prepare`）**：当语料来自 PDF/OCR 粗清稿时，先生成洁净工作副本（绝不覆盖原稿），并抽查 `prepare_report.json` 中的拼接与裁剪记录：

```bash
engine=.agents/skills/style-distillation/scripts/style.py

# 1) 体检
uv run "$engine" lint corpora/raw-papers --preset academic

# 2) 生成洁净工作副本（part 可选 body | abstract | all）
uv run "$engine" prepare corpora/raw-papers \
  --out corpora/clean-train --preset academic --part body
```

## 2. 建包与校准

```bash
uv run "$engine" build \
  --corpus corpora/clean-train \
  --holdout corpora/clean-holdout \
  --contrast corpora/clean-contrast \
  --preset academic \
  --out .agents/skills/academic-ir-style \
  --title '国际关系学术论文' \
  --scope '中文国际关系与科技政治类学术论文正文'
```

* `--holdout` 与 `--contrast` 均可省略；`--preset` 支持 `general`（默认）与 `academic`；`--config config.json` 可覆盖权重、最低改善量与已批准字面替换；加 `--strict-health` 可在语料仍有版式噪音时直接拦截建包。
* 若环境限制直接写入 `.agents`，可先在可写目录生成同名完整 skill，复核后再移入 `.agents/skills/`。

## 3. 把统计画像转化为可执行规则

1. **检查校准与离群样本**：阅读生成包的 `style_brief.md` 与 `eval_set/calibration.json`。
   * 关注 **LOO-CV 内部一致性**与疑似离群文档：若某篇训练稿被标为离群，优先核查其是否仍有版式破损或题材偏离；
   * 关注留出 vs. 对照的 **AUROC** 与 **Cliff's δ**（详见 [度量口径](./metrics.md)）。若区分度弱，先核查题材、文本部位与语料清洁度，再调权重。
2. **补全 `rules.md`**：结合 `style_brief.md` 汇总的高频框定词、话语标记、Hedging/Boosting 情态词、引述动词和段首展开模式，再按代表段落定位抽读 2–3 篇原稿的开篇、中段与收束。每条规则写清：**适用条件、怎么改、何时保留原表达**，至少在两篇独立样本上印证后再沉淀为通用规则。
3. **补全 `fewshot.md`**：将代表段落精炼为 2–3 组「改前 / 改后」短例（标注来源或「自编」），避免整段搬运原稿或暴露敏感内容。
4. **回归验证与交付**：取一份留出文稿走 `audit`，取一份粗稿走改写 + `verify` 验收，记录到 `eval_set/regressions.md`。更新旧包时先建到独立同名暂存目录，核对新旧规则与留出表现，合并人工规则后再替换。

生成的 `xxx-style` 自带 `references/fit.md`，可独立使用；若需量化检查与验收，再与同级 `style-distillation` 引擎一并拷贝至目标项目的 `.agents/skills/`。
