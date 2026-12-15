#!/usr/bin/env python3
"""Validate all skills registered in .claude-plugin/marketplace.json."""

from __future__ import annotations

import json
import pathlib
import py_compile
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MARKETPLACE_PATH = REPO_ROOT / ".claude-plugin" / "marketplace.json"

FORBIDDEN_PATTERNS = [
    re.compile(r"C:\\Users\\[A-Za-z0-9._-]+\\", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\Program Files\\obsidian", re.IGNORECASE),
    re.compile(r"[A-Za-z0-9._%+-]+@(?:gmail|qq|163)\.com", re.IGNORECASE),
]


def parse_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---", text, flags=re.S)
    if not match:
        return {}
    result: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            result[k.strip()] = v.strip()
    return result


def main() -> int:
    errors: list[str] = []

    if not MARKETPLACE_PATH.is_file():
        print(f"[FAIL] Missing {MARKETPLACE_PATH}")
        return 1

    data = json.loads(MARKETPLACE_PATH.read_text(encoding="utf-8"))
    plugins = data.get("plugins", [])
    if not plugins:
        errors.append("marketplace.json has no plugins entries.")

    skill_paths: list[str] = []
    for plugin in plugins:
        skill_paths.extend(plugin.get("skills", []))

    for rel in skill_paths:
        skill_dir = (REPO_ROOT / rel).resolve()
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"Missing SKILL.md in {rel}")
            continue
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        fm = parse_frontmatter(text)
        if not fm.get("name"):
            errors.append(f"{rel}/SKILL.md missing frontmatter 'name'")
        if not fm.get("description"):
            errors.append(f"{rel}/SKILL.md missing frontmatter 'description'")

    for file_path in REPO_ROOT.rglob("*"):
        if ".git" in file_path.parts or not file_path.is_file():
            continue
        if file_path.resolve() == pathlib.Path(__file__).resolve():
            continue
        if file_path.suffix == ".py":
            try:
                py_compile.compile(str(file_path), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"Python syntax error in {file_path}: {exc}")
        if file_path.suffix in {".md", ".py", ".json", ".txt", ".example"}:
            content = file_path.read_text(encoding="utf-8", errors="replace")
            for pat in FORBIDDEN_PATTERNS:
                if pat.search(content):
                    errors.append(f"Forbidden private string matched ({pat.pattern}) in {file_path.relative_to(REPO_ROOT)}")

    if errors:
        print("[FAIL] Skill validation failed:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"[OK] Validated {len(skill_paths)} skills in alina-skills. All checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
