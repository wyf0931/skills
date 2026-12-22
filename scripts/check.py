#!/usr/bin/env python3
"""Validate this collection's Agent Skills packages."""

import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ("engineering", "data", "research")
NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def parse_frontmatter(text):
    errors, fields = [], {}
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        raw = lines[index]
        if not raw.strip() or raw.lstrip().startswith("#"):
            index += 1
            continue
        if raw[0].isspace():
            errors.append(f"unexpected indentation: {raw}")
            index += 1
            continue
        key, separator, rest = raw.partition(":")
        if not separator or not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            errors.append(f"invalid metadata line: {raw}")
            index += 1
            continue
        if key in fields:
            errors.append(f"duplicate metadata: {key}")
            index += 1
            continue
        rest = rest.strip()
        index += 1
        if rest in (">", ">-", ">+", "|", "|-", "|+"):
            style = rest[0]
            block = []
            while index < len(lines):
                line = lines[index]
                if line.strip() and not line[0].isspace():
                    break
                block.append(line)
                index += 1
            while block and not block[-1].strip():
                block.pop()
            indent = min(
                (len(line) - len(line.lstrip(" ")) for line in block if line.strip()),
                default=0,
            )
            parts = [line[indent:] if line.strip() else "" for line in block]
            if style == ">":
                paragraphs, buffer = [], []
                for part in parts:
                    if part.strip():
                        buffer.append(part.strip())
                    elif buffer:
                        paragraphs.append(" ".join(buffer))
                        buffer = []
                if buffer:
                    paragraphs.append(" ".join(buffer))
                fields[key] = "\n".join(paragraphs)
            else:
                fields[key] = "\n".join(parts)
        elif rest == "":
            nested = []
            while index < len(lines):
                line = lines[index]
                if line.strip() and not line[0].isspace():
                    break
                nested.append(line)
                index += 1
            fields[key] = "\n".join(nested).strip()
        elif rest.startswith('"'):
            try:
                fields[key] = json.loads(rest)
            except ValueError:
                errors.append(f"invalid quoted scalar: {raw}")
                fields[key] = ""
        else:
            if rest[:1] in "[{&*!|>'" or ": " in rest or " #" in rest:
                errors.append(f"quote this scalar using JSON double quotes: {raw}")
                fields[key] = ""
            else:
                fields[key] = rest
    return fields, errors


def check(root=ROOT):
    errors, names = [], set()
    skills = sorted(p for category in CATEGORIES for p in (root / category).glob("*/SKILL.md"))
    for path in skills:
        text = path.read_text(encoding="utf-8")
        parts = text.split("---\n", 2)
        if len(parts) != 3 or parts[0]:
            errors.append(f"{path}: missing frontmatter")
            continue
        fields, frontmatter_errors = parse_frontmatter(parts[1])
        errors.extend(f"{path}: {error}" for error in frontmatter_errors)
        name = fields.get("name", "")
        if not isinstance(name, str) or not NAME_RE.fullmatch(name) or len(name) > 64 or name != path.parent.name:
            errors.append(f"{path}: invalid name")
        if name in names:
            errors.append(f"{path}: duplicate skill name")
        names.add(name)
        description = fields.get("description", "")
        if not isinstance(description, str) or not 1 <= len(description) <= 1024:
            errors.append(f"{path}: missing/oversized description")
        if not parts[2].strip():
            errors.append(f"{path}: empty skill body")
        for file in path.parent.rglob("*.md"):
            for link in re.findall(r"\]\(([^)\s]+)", file.read_text(encoding="utf-8")):
                if "://" in link or link.startswith("#") or link.startswith("mailto:"):
                    continue
                target = (file.parent / unquote(link.split("#")[0])).resolve()
                if not target.is_relative_to(path.parent.resolve()) or not target.exists():
                    errors.append(f"{file}: missing or non-portable link: {link}")
    if not skills:
        errors.append("No skills found")
    return skills, errors


if __name__ == "__main__":
    skills, errors = check()
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(skills)} skills; {len(errors)} structure errors (not a runtime test)")
    sys.exit(bool(errors))
