#!/usr/bin/env python3
"""Deterministic check for project doc sync, dead links, and L1/L2 consistency.

Supports two modes:
1. CLI mode:  python check_docs_sync.py [--root PATH]
2. Hook mode: python check_docs_sync.py --hook  (reads Antigravity Stop hook JSON on stdin)
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass, field

L2_PROGRESS_NAMES = {"PROJECT.md", "FOCUS.md", "ROADMAP.md"}
MAP_NAMES = {"DIRECTORY_MAP.md", "PROJECTS_MAP.md"}
SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "obsidian://", "#")
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
PHASE_IN_L1_RE = re.compile(r"(当前阶段|Phase\s*\d+.*(?:进行中|完成|当前))", re.I)


@dataclass
class CheckReport:
    """Aggregated findings for doc sync and integrity checks."""

    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def has_findings(self) -> bool:
        return bool(self.warnings or self.errors)

    def format_lines(self) -> list[str]:
        return [f"[ERROR] {e}" for e in self.errors] + [f"[WARN] {w}" for w in self.warnings]


def _resolve_git_root(start: pathlib.Path) -> pathlib.Path | None:
    try:
        res = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if res.returncode == 0 and res.stdout.strip():
            return pathlib.Path(res.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _git_changed_files(root: pathlib.Path) -> list[tuple[str, str]]:
    """Return list of (status_code, relative_posix_path) for uncommitted changes."""
    try:
        res = subprocess.run(
            ["git", "-C", str(root), "-c", "core.quotePath=false", "status", "--porcelain"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if res.returncode != 0:
            return []
    except (OSError, subprocess.SubprocessError):
        return []

    changes: list[tuple[str, str]] = []
    for raw in res.stdout.splitlines():
        if len(raw) < 4:
            continue
        status = raw[:2]
        rel = raw[3:].strip().strip('"')
        if " -> " in rel:
            rel = rel.split(" -> ", 1)[1].strip().strip('"')
        changes.append((status, rel.replace("\\", "/")))
    return changes


def _collect_doc_files(root: pathlib.Path) -> list[pathlib.Path]:
    candidates = [
        root / "AGENTS.md",
        root / "PROJECT.md",
        root / "FOCUS.md",
        root / "DIRECTORY_MAP.md",
        root / "PROJECTS_MAP.md",
        root / "AGENTS_COORDINATION.md",
    ]
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        candidates.extend(sorted(docs_dir.glob("*.md")))
    return [p for p in candidates if p.is_file()]


def _strip_fenced_code(text: str) -> str:
    """Drop fenced code blocks so template examples are not parsed as real links."""
    lines: list[str] = []
    in_fence = False
    fence_marker = ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "````")):
            marker = stripped[:4] if stripped.startswith("````") else stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
                continue
            if stripped.startswith(fence_marker):
                in_fence = False
                fence_marker = ""
                continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def _check_links(root: pathlib.Path, doc_files: list[pathlib.Path], report: CheckReport) -> None:
    for doc in doc_files:
        text = _strip_fenced_code(doc.read_text(encoding="utf-8", errors="replace"))
        for match in MD_LINK_RE.finditer(text):
            target = match.group(1).strip("<>")
            if not target or "{{" in target or target.startswith(SKIP_LINK_PREFIXES):
                continue
            if target.startswith("file:///"):
                decoded = urllib.parse.unquote(target[len("file:///") :]).split("#", 1)[0]
                resolved = pathlib.Path(decoded.replace("/", os.sep))
            else:
                rel = urllib.parse.unquote(target).split("#", 1)[0]
                if not rel:
                    continue
                resolved = (doc.parent / rel).resolve()
            if not resolved.exists():
                rel_doc = doc.relative_to(root) if doc.is_relative_to(root) else doc
                report.errors.append(f"Broken link in {rel_doc}: {target}")


def _check_l1_l2_duplication(root: pathlib.Path, report: CheckReport) -> None:
    agents_md = root / "AGENTS.md"
    has_l2 = any((root / name).is_file() for name in L2_PROGRESS_NAMES)
    if not (agents_md.is_file() and has_l2):
        return
    text = _strip_fenced_code(agents_md.read_text(encoding="utf-8", errors="replace"))
    for idx, line in enumerate(text.splitlines(), 1):
        if PHASE_IN_L1_RE.search(line):
            report.warnings.append(
                f"AGENTS.md:{idx} 疑似写了动态阶段进度（建议只在 PROJECT.md/FOCUS.md 维护，防止双写打架）"
            )
            break


def _is_l2_progress(rel_path: str) -> bool:
    name = pathlib.PurePosixPath(rel_path).name
    return name in L2_PROGRESS_NAMES


def _is_non_code_meta(rel_path: str) -> bool:
    name = pathlib.PurePosixPath(rel_path).name
    if name in L2_PROGRESS_NAMES or name in MAP_NAMES or name in {"AGENTS.md", "AGENTS_COORDINATION.md", "README.md", ".gitignore"}:
        return True
    if rel_path.startswith(("docs/", ".agents/", ".obsidian/")):
        return True
    return False


def _check_git_progress_sync(root: pathlib.Path, report: CheckReport) -> None:
    git_root = _resolve_git_root(root)
    if not git_root:
        return
    changes = _git_changed_files(git_root)
    if not changes:
        return

    has_l2_in_repo = any((git_root / n).is_file() or (git_root / "docs" / n).is_file() for n in L2_PROGRESS_NAMES)
    if not has_l2_in_repo:
        return

    l2_touched = any(_is_l2_progress(p) for _, p in changes)
    map_touched = any(pathlib.PurePosixPath(p).name in MAP_NAMES for _, p in changes)
    work_changes = [p for _, p in changes if not _is_non_code_meta(p)]
    untracked_work = [p for st, p in changes if st == "??" and not _is_non_code_meta(p)]

    if work_changes and not l2_touched:
        sample = ", ".join(work_changes[:3])
        extra = f" 等 {len(work_changes)} 项" if len(work_changes) > 3 else ""
        report.warnings.append(
            f"业务/代码已改动（{sample}{extra}），但 L2 进度文档（PROJECT.md / FOCUS.md / ROADMAP.md）未更新。"
            "请确认是微调不涉及阶段变化，还是忘了同步进度与打勾清单。"
        )
    if untracked_work and not map_touched and any((git_root / m).is_file() for m in MAP_NAMES):
        report.warnings.append(
            f"存在未追踪新文件/目录（{untracked_work[0]} 等），请顺手核对 DIRECTORY_MAP.md / PROJECTS_MAP.md 是否需要更新。"
        )


def run_checks(root: pathlib.Path) -> CheckReport:
    """Execute link integrity, L1/L2 separation, and git progress sync checks."""
    report = CheckReport()
    doc_files = _collect_doc_files(root)
    _check_links(root, doc_files, report)
    _check_l1_l2_duplication(root, report)
    _check_git_progress_sync(root, report)
    return report


def _run_hook_mode() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {}

    # Prevent infinite continuation loops when the model already acknowledged once.
    if payload.get("continuationActive"):
        print(json.dumps({"decision": "allow"}))
        return 0

    term_reason = payload.get("terminationReason", "NO_TOOL_CALL")
    if term_reason != "NO_TOOL_CALL":
        print(json.dumps({"decision": "allow"}))
        return 0

    ws_paths = payload.get("workspacePaths") or []
    cwd_str = payload.get("cwd") or (ws_paths[0] if ws_paths else os.getcwd())
    root = pathlib.Path(cwd_str).resolve()
    report = run_checks(root)

    if report.has_findings:
        reason = "[check_docs_sync] 请在结束前快速确认：\n" + "\n".join(report.format_lines())
        print(json.dumps({"decision": "continue", "reason": reason}, ensure_ascii=False))
    else:
        print(json.dumps({"decision": "allow"}))
    return 0


def _run_cli_mode(root: pathlib.Path) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = run_checks(root)
    if not report.has_findings:
        print(f"[OK] {root} 文档链接与进度同步检查通过。")
        return 0
    for line in report.format_lines():
        print(line)
    return 1 if report.errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Check project doc sync and broken links.")
    parser.add_argument("--root", default=os.getcwd(), help="Project root directory (CLI mode).")
    parser.add_argument("--hook", action="store_true", help="Run as Antigravity Stop hook.")
    args = parser.parse_args()
    if args.hook:
        return _run_hook_mode()
    return _run_cli_mode(pathlib.Path(args.root).resolve())


if __name__ == "__main__":
    raise SystemExit(main())
