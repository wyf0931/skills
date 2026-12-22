# Validation

Date: 2026-12-22.

## Completed

- Collection structure checker: 18 skills, 0 errors. Names, descriptions, bundled relative links, and self-contained resource paths checked.
- Installer unit tests: 4 passed. Complete bundle copy (`data-collector` with references), preflight conflict handling, unknown names, and broken symlink conflicts covered.
- Frontmatter format covers plain scalars, JSON-quoted scalars, folded/literal block scalars, and nested metadata used by `spec-pipeline`.
- Skills repository was reorganized into `engineering/`, `data/`, and `research/`; old placeholder/writing skills were removed from the public collection.
- Secret/path scan completed across all skill files before publishing: no personal absolute paths, cookies, API keys, or user-specific UUIDs found.

## Not established

- Native discovery and execution on every host. `npx skills add https://github.com/wyf0931/skills --list` was executed after publishing on 2026-12-22 and discovered all 18 skills.
- Independent behavior evaluation of each skill on a real task.
- Runtime testing of Python scripts that require external network access or optional dependencies (`httpx`, `jieba`, `uv`).

## Small next checks

After installation, confirm native discovery with the actual host/version and run a realistic task plus an edge case. Record the host, version, loading method, result, and limitations here. Never label an untested host as tested.
