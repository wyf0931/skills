# 用指定文风处理文稿

从项目根目录设置脚本和风格包路径（脚本通过 `uv run` 执行，自动按目标包的 `preset` 口径解析文稿）：

```bash
engine=.agents/skills/style-distillation/scripts/style.py
style=.agents/skills/academic-ir-style

uv run "$engine" audit draft.md --profile "$style" \
  --out style_report.md --json style_report.json
```

## 审查

读取用户原稿、目标包的 `rules.md`、`style_brief.md` 与 `fewshot.md`，结合 `audit` 输出的 6 组距离和前 5 项优先偏离，把量化差异落实到具体段落。每类问题给出：优先级、行号/章节、量化或规则证据、具体改法与 1 处简短示范。若 `audit` 提示原稿存在跨页断段或水印噪音，先提醒用户确认或用 `prepare` 清洗后再作判断。原稿保持原路径不动。

## 改写

1. **基线与事实锚定**：先跑 `audit` 建基线，记录原稿的核心论点、实体、数字与单位、引文归属、因果方向、否定与限定条件。将必须逐字保留的关键术语、人名或原句写入 `facts.txt`（每行一条）。
2. **规则替换与局部/结构改写**：
   * 若包内配置了已批准的 `replacements`，先运行 `apply` 另存候选稿并逐句核对；
   * 再按诊断优先级调整视角与情态（如审慎限定 vs 断言强度）、逻辑衔接、句内分句与段落节奏；用户明确要求深度优化时，可调整段落展开顺序，但须逐段回查原论点与引文归属。图表、代码块、参考文献按原样保留。
3. **分级验收与编辑复核**：运行 `verify` 比较原稿与候选稿：
   * 退出码 `0` 表示通过机器检查（风格距离达标、**强锚点**零变动、异常长句段比例未恶化）；退出码 `2` 表示至少一项未过（报告仍会写出）；退出码 `1` 表示执行失败。
   * 对报告中的**软提醒**（中文概念双引号、括号注释变动）及实质改写句逐一人工复核，确认事实、限定条件、引文归属与语言自然度未漂移。通常两轮改写即可收敛；未通过则回退至最近通过版本。
4. **交付**：保存 `rewritten.md`、`style_report.md` 与 `change_log.md`（写明改动位置、对应规则、改前/改后距离与人工核对过的保真项）。若原稿本身已贴合目标文风，直接交付审查结论与保留原稿的理由。

```bash
uv run "$engine" apply draft.md --profile "$style" --out rule-candidate.md
uv run "$engine" verify draft.md candidate.md --profile "$style" \
  --facts facts.txt --out style_report.md --json style_report.json
```

无逐字必留清单时省略 `--facts`。所有输出路径必须与原稿和风格配置分开。

## 按题目和提纲起草

1. 提取标题、受众、篇幅、提纲与已授权事实来源，列出每节写作任务与证据；缺来源处显式标「待补来源」或「待确认」，不编造事实或引用。
2. 参照 `rules.md`、`style_brief.md` 与 `fewshot.md` 生成初稿，按章节部位控制句段长度、情态审慎度与衔接方式。
3. 对初稿运行 `audit` 核对量化区间并抽查自然度；若有二稿，用 `verify` 比较首稿与二稿的风格收敛与强锚点保留。
4. 交付 `drafted.md`、`style_report.md` 与简短 `change_log.md`（列出所有仍带「待补来源 / 待确认」项）。用户仅需对话回复时，直接在聊天中交付同等结构内容。
