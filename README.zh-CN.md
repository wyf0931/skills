# Skills

[English](README.md) · [简体中文](README.zh-CN.md)

Scott 的个人 Agent skills，覆盖工程、数据采集与研究写作。每个 skill 都是自包含目录，按需安装即可。

| 分类 | Skills |
| --- | --- |
| **Engineering · 工程** | [elite-coder](engineering/elite-coder/SKILL.md) — 资深工程师交付、根因排查与四层自验 · [spec-pipeline](engineering/spec-pipeline/SKILL.md) — 确定性的 spec-first 任务流水线 |
| **Data · 数据** | [data-collector](data/data-collector/SKILL.md) — 多源采集、清洗与结构化沉淀 · [youtube-collector](data/youtube-collector/SKILL.md) — 基于 yt-dlp 的元数据与字幕采集 · [domain-ip-investigation](data/domain-ip-investigation/SKILL.md) — 域名/IP、DNS、CDN、WHOIS、ICP 与 TLS 排查 · [arxiv-hub](data/arxiv-hub/SKILL.md) — arXiv 论文搜索与全文阅读 · [hackernews-hub](data/hackernews-hub/SKILL.md) — Hacker News 搜索、热帖、评论与用户资料 · [reddit-hub](data/reddit-hub/SKILL.md) — Reddit 社区研究 · [wikipedia-hub](data/wikipedia-hub/SKILL.md) — 多语言 Wikipedia 搜索与阅读 · [spa-web-scraping](data/spa-web-scraping/SKILL.md) — JS 渲染 SPA 侦察与结构化提取 |
| **Research · 研究** | [research-discovery](research/research-discovery/SKILL.md) — 选题探索与候选研究问题 · [research-proposition](research/research-proposition/SKILL.md) — 研究命题、假设与边界打磨 · [paper-paradigm](research/paper-paradigm/SKILL.md) — 论文框架与论证链审计 · [research-evidence](research/research-evidence/SKILL.md) — 可追溯证据矩阵 · [research-execution](research/research-execution/SKILL.md) — 可执行研究流程与状态边界 · [style-distillation](research/style-distillation/SKILL.md) — 可量化中文文风蒸馏与改写验收 · [cn-empirical-journal-style](research/cn-empirical-journal-style/SKILL.md) — 中文经管实证核心期刊文风 · [sasq-journal-style](research/sasq-journal-style/SKILL.md) — 《南亚研究季刊》文风 |

## 使用

使用 [Skills CLI](https://github.com/vercel-labs/skills) 快速安装（需要 Node.js）：

```sh
npx skills add https://github.com/wyf0931/skills --skill research-discovery
```

一次安装多个相关 skill：

```sh
npx skills add https://github.com/wyf0931/skills --skill research-discovery --skill research-proposition --skill paper-paradigm --skill research-evidence --skill research-execution
```

其他成熟外部技能请通过 Skills CLI 或 [skills.sh](https://skills.sh) 搜索安装；本仓库只保留自研与研究类 skills。查看本仓库可用技能：

```sh
npx skills add https://github.com/wyf0931/skills --list
```

CLI 会提示选择目标 Agent；添加 `-g` 可全局安装。

也可以克隆仓库，使用 Python 安装器：

```sh
git clone https://github.com/wyf0931/skills.git
cd skills
python3 scripts/install.py pi research-discovery research-proposition paper-paradigm
```

将 `pi` 换成 `codex`、`claude`、`hermes` 或 `dsh`。仓库工具需要 Python 3.10+。
添加 `--project /path/to/project` 安装到项目，或用 `--dest /path/to/skills` 指定已配置的目录。已有 skill 不会被覆盖。
Hermes 项目技能需审阅后信任；安装器不修改 Agent 配置。

也可以手动复制完整 skill 文件夹。安装单个 **skill**，不要直接安装整棵分类目录。
让 Agent 使用对应名称，或明确要求它读取 `SKILL.md`。

采用 Agent Skills 格式（`<skill>/SKILL.md` 以及可选的 `references/`、`scripts/`）；各平台的目录、调用和信任机制有区别，详见[验证记录](docs/validation.md)。

## 维护

遵循 [AGENTS.md](AGENTS.md)。保持 skill 自包含，不写个人路径或凭据，同步维护两份 README。

```sh
python3 scripts/check.py
python3 -m unittest discover -s tests
```

[CC BY-SA 4.0](LICENSE)。
