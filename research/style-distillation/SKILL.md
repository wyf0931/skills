---
name: style-distillation
description: 从用户指定且已校对的中文文档蒸馏可量化的文风，生成可复用的 xxx-style 项目 skill。支持语料体检与可逆预处理、基于分词与词性的多维文体提取、小样本稳健校准，也可用已有文风包审查、改写或按提纲起草文稿（兼顾通用文本与科研论文）。
---

# 文风蒸馏

- **构建新文风**：读 [蒸馏流程](./references/distill.md)。先用 `lint` / `prepare` 做语料体检与可逆清洗，再用 `build` 生成 `xxx-style` 风格包（自动附带 `style_brief.md` 画像），最后结合样本补完 `rules.md` 和 `fewshot.md`。
- **使用已有文风**：加载目标 `xxx-style` 下的 `profile.json`、`rules.md`、`fewshot.md` 与 `style_brief.md`，按 [文稿工作流](./references/fit.md) 执行审查、改写或起草。
- **度量口径与配置**：见 [度量口径](./references/metrics.md)。支持 `--preset general`（通用中文）与 `--preset academic`（科研论文，自动处理元数据/跨页断段/学术情态与逻辑框架）。
- **分工与边界**：脚本通过 `uv run` 执行（PEP 723 内联依赖 `jieba`），负责语料体检、量化度量、规则替换与分级锚点验收；文稿改写、修辞规则提炼及事实/自然度复核由当前 agent 完成。语料严格来自用户指定的文件或目录，绝不修改原始语料文件。
