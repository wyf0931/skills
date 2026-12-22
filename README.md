# Skills

[English](README.md) · [简体中文](README.zh-CN.md)

Scott's personal agent skills for engineering, data collection, and research. Each skill is a self-contained folder; install only the skills you need.

| Category | Skills |
| --- | --- |
| **Engineering** | [elite-coder](engineering/elite-coder/SKILL.md) — principal-engineer delivery and debugging playbook · [spec-pipeline](engineering/spec-pipeline/SKILL.md) — deterministic spec-first task pipeline |
| **Data** | [data-collector](data/data-collector/SKILL.md) — multi-source collection, cleaning, and structured persistence · [youtube-collector](data/youtube-collector/SKILL.md) — yt-dlp metadata and transcript collection · [domain-ip-investigation](data/domain-ip-investigation/SKILL.md) — domain/IP, DNS, CDN, WHOIS, ICP, and TLS investigation · [arxiv-hub](data/arxiv-hub/SKILL.md) — arXiv search and full-text reading · [hackernews-hub](data/hackernews-hub/SKILL.md) — Hacker News search, stories, comments, and profiles · [reddit-hub](data/reddit-hub/SKILL.md) — Reddit community research · [wikipedia-hub](data/wikipedia-hub/SKILL.md) — multilingual Wikipedia search and reading · [spa-web-scraping](data/spa-web-scraping/SKILL.md) — JS-rendered SPA reconnaissance and structured extraction |
| **Research** | [research-discovery](research/research-discovery/SKILL.md) — topic exploration and candidate research questions · [research-proposition](research/research-proposition/SKILL.md) — propositions, hypotheses, and scope checks · [paper-paradigm](research/paper-paradigm/SKILL.md) — argument-chain audit and paper framework · [research-evidence](research/research-evidence/SKILL.md) — traceable evidence matrices · [research-execution](research/research-execution/SKILL.md) — executable research workflow and status boundaries · [style-distillation](research/style-distillation/SKILL.md) — quantifiable Chinese style profiles and rewrite checks · [cn-empirical-journal-style](research/cn-empirical-journal-style/SKILL.md) — Chinese empirical economics/management journal style · [sasq-journal-style](research/sasq-journal-style/SKILL.md) — 《南亚研究季刊》 journal style |

## Use

Quick install with [Skills CLI](https://github.com/vercel-labs/skills) (Node.js required):

```sh
npx skills add https://github.com/wyf0931/skills --skill research-discovery
```

Install several related skills at once:

```sh
npx skills add https://github.com/wyf0931/skills --skill research-discovery --skill research-proposition --skill paper-paradigm --skill research-evidence --skill research-execution
```

Search for other mature skills with the Skills CLI or [skills.sh](https://skills.sh); this repository only keeps self-authored and research skills. To list all skills here:

```sh
npx skills add https://github.com/wyf0931/skills --list
```

The CLI prompts for target agents; add `-g` for global installation.

Alternatively, clone this repository and use the Python installer:

```sh
git clone https://github.com/wyf0931/skills.git
cd skills
python3 scripts/install.py pi research-discovery research-proposition paper-paradigm
```

Replace `pi` with `codex`, `claude`, `hermes`, or `dsh`. Python 3.10+ is needed only for repository tools. Use `--project /path/to/project` for project scope or `--dest /path/to/skills` for a configured root. Existing skills are never overwritten. Hermes project skills require trust after review. No agent configuration is changed.

Alternatively, copy a complete skill folder yourself. Install the **skill**, not the category tree. Ask the agent to use its name, or explicitly read its `SKILL.md`.

The skills follow the Agent Skills format (`<skill>/SKILL.md` plus optional `references/` and `scripts/`). Paths, invocation, and trust differ by host; see [validation](docs/validation.md).

## Contribute

Follow [AGENTS.md](AGENTS.md). Keep skills self-contained, keep personal paths and credentials out, and keep both READMEs in sync.

```sh
python3 scripts/check.py
python3 -m unittest discover -s tests
```

[CC BY-SA 4.0](LICENSE).
