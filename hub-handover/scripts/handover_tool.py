#!/usr/bin/env python3
"""Cross-session handover, write-guard, and audit tool for a local Markdown personal agent hub.

Zero third-party dependencies (Python standard library only).

Modes:
1. --init HUB_DIR:     Initialize a minimal Markdown hub skeleton from templates/.
2. --write:            Write a compact <=10-line handover receipt into handover/.
3. --archive:          Archive (or --delete) processed receipts, plus silent brief audit.
4. --scan-transcripts: List recent non-current agent sessions for fallback lookup.
5. --pre-hook:         PreInvocation hook that injects pending receipts once per turn.
6. --guard-hook:       PreToolUse hook (Antigravity + Claude Code) blocking non-hub writes.
7. --audit:            1-second deterministic health check (size, bridges, links, secrets).
8. --set-hub:          Bind hooks exclusively to one hub conversation/session ID.
9. --clear-hub:        Remove hub conversation/session ID binding.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import time
from typing import Any

HOOK_STATE_FILE = pathlib.Path(tempfile.gettempdir()) / "hub_handover_hook_state.json"
HUB_SESSION_FILENAME = ".hub_session.json"
HUB_PROTECT_FILENAME = ".hub_protect.json"
DEFAULT_PROTECTED_RELPATHS = (
    "AGENTS.md",
    "CLAUDE.md",
    "FOCUS.md",
    "PROJECTS_MAP.md",
    "docs/decisions.md",
    "memory/profile.md",
    "memory/decisions.md",
    "memory/people.md",
)

IGNORED_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "archive",
}

TEXT_AUDIT_EXTS = {
    ".md",
    ".txt",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".env",
    ".py",
    ".sh",
    ".ps1",
    ".js",
    ".ts",
    ".cfg",
    ".ini",
}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("api-key-sk", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("github-pat-classic", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("github-pat-fine", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "private-key-block",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ),
)

SECRET_PLACEHOLDER_HINTS = (
    "xxxx",
    "example",
    "placeholder",
    "your_",
    "your-",
    "dummy",
    "fake",
    "sample",
    "00000000",
)

DIRECT_WRITE_TOOLS = {
    "write_file",
    "edit_file",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "write",
    "edit",
    "multiedit",
    "notebookedit",
}

SHELL_TOOLS = {
    "run_command",
    "bash",
}

SHELL_MUTATION_RE = re.compile(
    r"(?:^|[^-\d])>>?"
    r"|\|\s*(?:tee|out-file|set-content|add-content)\b"
    r"|\b(?:set-content|out-file|add-content|clear-content|remove-item|move-item|rename-item|rm|mv|unlink|truncate)\b"
    r"|\bsed\b[^|;&]*\s-i\b"
    r"|\.write_(?:text|bytes)\s*\("
    r"|\bopen\s*\([^)]*['\"][wa+]",
    re.IGNORECASE,
)


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def _default_brain_dir() -> pathlib.Path:
    return pathlib.Path(
        os.environ.get(
            "HUB_BRAIN_DIR",
            str(pathlib.Path.home() / ".gemini" / "antigravity" / "brain"),
        )
    )


def _find_hub_root(start: pathlib.Path) -> pathlib.Path | None:
    cur = start.resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / "FOCUS.md").is_file() and (candidate / "handover").is_dir():
            return candidate
    return None


def _resolve_hub_dir(args: argparse.Namespace) -> pathlib.Path:
    if getattr(args, "hub_dir", None):
        return pathlib.Path(args.hub_dir).expanduser().resolve()
    if getattr(args, "handover_dir", None):
        hd = pathlib.Path(args.handover_dir).expanduser().resolve()
        return hd.parent
    env_hub = os.environ.get("HUB_DIR", "").strip()
    if env_hub:
        return pathlib.Path(env_hub).expanduser().resolve()
    env_hd = os.environ.get("HUB_HANDOVER_DIR", "").strip()
    if env_hd:
        return pathlib.Path(env_hd).expanduser().resolve().parent
    found = _find_hub_root(pathlib.Path.cwd())
    if found is not None:
        return found
    return pathlib.Path.cwd().resolve()


def _resolve_handover_dir(args: argparse.Namespace) -> pathlib.Path:
    if getattr(args, "handover_dir", None):
        return pathlib.Path(args.handover_dir).expanduser().resolve()
    if getattr(args, "hub_dir", None):
        return (pathlib.Path(args.hub_dir).expanduser().resolve() / "handover")
    env_hd = os.environ.get("HUB_HANDOVER_DIR", "").strip()
    if env_hd:
        return pathlib.Path(env_hd).expanduser().resolve()
    env_hub = os.environ.get("HUB_DIR", "").strip()
    if env_hub:
        return pathlib.Path(env_hub).expanduser().resolve() / "handover"
    found = _find_hub_root(pathlib.Path.cwd())
    if found is not None:
        return found / "handover"
    return pathlib.Path.cwd().resolve() / "handover"


def _norm_path(path_value: str | pathlib.Path, base: pathlib.Path | None = None) -> str:
    p = pathlib.Path(str(path_value)).expanduser()
    if not p.is_absolute() and base is not None:
        p = base / p
    return os.path.normcase(os.path.realpath(str(p)))


def _sanitize_slug(value: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", value.strip()).strip("-")
    return (cleaned or "session")[:40]


def _pending_receipts(handover_dir: pathlib.Path) -> list[pathlib.Path]:
    if not handover_dir.is_dir():
        return []
    return [
        p
        for p in sorted(handover_dir.iterdir())
        if p.is_file() and p.suffix.lower() == ".md" and p.name.upper() != "README.MD"
    ]


def _hub_session_path(handover_dir: pathlib.Path) -> pathlib.Path:
    return handover_dir / HUB_SESSION_FILENAME


def _load_hub_session_data(handover_dir: pathlib.Path) -> dict[str, Any]:
    path = _hub_session_path(handover_dir)
    try:
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _load_allowed_hub_ids(handover_dir: pathlib.Path) -> set[str]:
    data = _load_hub_session_data(handover_dir)
    ids: set[str] = set()
    primary = str(data.get("hubConversationId", "")).strip()
    if primary:
        ids.add(primary)
    extra = data.get("extraHubIds", [])
    if isinstance(extra, list):
        for item in extra:
            val = str(item).strip()
            if val:
                ids.add(val)
    return ids


# ---------------------------------------------------------------------------
# Mode: --init
# ---------------------------------------------------------------------------


def cmd_init(args: argparse.Namespace) -> int:
    target_hub = pathlib.Path(args.init).expanduser().resolve()
    skill_dir = pathlib.Path(__file__).resolve().parent.parent
    templates_dir = skill_dir / "templates"
    if not templates_dir.is_dir():
        print(f"[ERR] 未找到模板目录: {templates_dir}", file=sys.stderr)
        return 2

    target_hub.mkdir(parents=True, exist_ok=True)
    created: list[str] = []
    skipped: list[str] = []

    for src in sorted(templates_dir.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(templates_dir)
        if rel.parts and rel.parts[0] == "hooks":
            continue
        dst = target_hub / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists() and not args.force:
            skipped.append(rel.as_posix())
            continue
        shutil.copy2(src, dst)
        created.append(rel.as_posix())

    (target_hub / "handover").mkdir(parents=True, exist_ok=True)

    if args.with_hooks:
        hook_tpl = templates_dir / "hooks" / "antigravity.hooks.json"
        hook_dst = target_hub / ".agents" / "hooks.json"
        if hook_dst.exists() and not args.force:
            skipped.append(".agents/hooks.json")
        elif hook_tpl.is_file():
            raw = hook_tpl.read_text(encoding="utf-8")
            py_exe = os.path.normpath(sys.executable)
            data = json.loads(raw)
            for hook_group in data.values():
                for event_key in ("PreInvocation", "PreToolUse"):
                    entries = hook_group.get(event_key, [])
                    for entry in entries:
                        targets = entry.get("hooks", [entry]) if isinstance(entry, dict) else []
                        for h in targets:
                            if isinstance(h, dict) and "command" in h:
                                cmd = str(h["command"])
                                cmd = cmd.replace("<SKILL_DIR>", skill_dir.as_posix())
                                cmd = cmd.replace("<HUB_DIR>", target_hub.as_posix())
                                if cmd.startswith("python "):
                                    cmd = f'"{py_exe}" ' + cmd[len("python ") :]
                                h["command"] = cmd
            hook_dst.parent.mkdir(parents=True, exist_ok=True)
            hook_dst.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            created.append(".agents/hooks.json")

    print(f"[OK] 总控初始化完成: {target_hub}")
    if created:
        print(f"  新建 ({len(created)}): {', '.join(created)}")
    if skipped:
        print(f"  已跳过已有文件 ({len(skipped)}): {', '.join(skipped)}")
    if not args.with_hooks:
        print(
            "  提示：如需启用 Antigravity/Claude Code 自动提醒与写保护钩子，"
            "可加 --with-hooks 或参考 templates/hooks/。"
        )
    return 0


# ---------------------------------------------------------------------------
# Mode: --write / --archive / --scan-transcripts
# ---------------------------------------------------------------------------


def cmd_write(args: argparse.Namespace) -> int:
    handover_dir = _resolve_handover_dir(args)
    handover_dir.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now()
    slug = _sanitize_slug(args.project)
    base_name = f"{now.strftime('%Y%m%d-%H%M%S')}-{slug}"
    target = handover_dir / f"{base_name}.md"
    suffix = 1
    while target.exists():
        target = handover_dir / f"{base_name}-{suffix}.md"
        suffix += 1

    lines = [
        f"# Handover｜{args.project}",
        f"- **时间**：{now.strftime('%Y-%m-%d %H:%M')}",
        f"- **来源会话**：{args.session or '未注明'}",
        f"- **本轮产出**：{args.done}",
        f"- **本地已改**：{args.files or '无'}",
        f"- **总控建议**：{args.sync_hint or '仅留档'}",
        f"- **下一步**：{args.next_action or '待定'}",
    ]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] 已写入交接回执: {target}")
    return 0


def cmd_archive(args: argparse.Namespace) -> int:
    handover_dir = _resolve_handover_dir(args)
    hub_dir = _resolve_hub_dir(args)
    files = _pending_receipts(handover_dir)
    if not files:
        print("[OK] handover 目录没有待清理的回执。")
    elif args.delete:
        for p in files:
            p.unlink()
        print(f"[OK] 已删除 {len(files)} 份已处理回执。")
    else:
        done_dir = handover_dir / "done"
        done_dir.mkdir(parents=True, exist_ok=True)
        for p in files:
            dst = done_dir / p.name
            if dst.exists():
                dst = done_dir / f"{p.stem}-{int(time.time())}{p.suffix}"
            p.replace(dst)
        print(f"[OK] 已归档 {len(files)} 份回执至 {done_dir}")

    # Piggyback silent brief audit on high-frequency hub archive workflow.
    if not args.no_audit and (
        (hub_dir / "FOCUS.md").is_file() or (hub_dir / "AGENTS.md").is_file()
    ):
        report = run_audit(hub_dir, handover_dir, stale_days=args.stale_days)
        issues = [f for f in report["findings"] if f["level"] in {"FAIL", "WARN"}]
        if issues:
            print(f"[AUDIT] 顺手体检发现 {len(issues)} 项提醒（完整报告运行 --audit）：")
            for item in issues:
                print(f"  - [{item['level']}] {item['message']}")
    return 0


def _summarize_transcript(transcript_path: pathlib.Path) -> tuple[str, str, int]:
    """Extract first and last meaningful user message preview and step count."""
    first_user = ""
    last_user = ""
    steps = 0
    try:
        with transcript_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                steps += 1
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if obj.get("type") == "USER_INPUT" and obj.get("source") == "USER_EXPLICIT":
                    raw_text = str(obj.get("content", ""))
                    raw_text = re.sub(r"<ADDITIONAL_METADATA>.*", "", raw_text, flags=re.S)
                    raw_text = raw_text.replace("<USER_REQUEST>", "").replace("</USER_REQUEST>", "")
                    text = re.sub(r"\s+", " ", raw_text).strip()
                    if text:
                        if not first_user:
                            first_user = text[:70]
                        last_user = text[:70]
    except OSError:
        pass
    return first_user, last_user, steps


def cmd_scan_transcripts(args: argparse.Namespace) -> int:
    brain_dir = pathlib.Path(args.brain_dir).expanduser()
    if not brain_dir.is_dir():
        print(f"[WARN] 未找到目录: {brain_dir}")
        return 0

    cutoff = time.time() - args.hours * 3600
    items: list[tuple[float, str, pathlib.Path]] = []
    for entry in brain_dir.iterdir():
        if not entry.is_dir():
            continue
        if args.exclude_id and entry.name == args.exclude_id:
            continue
        t_path = entry / ".system_generated" / "logs" / "transcript.jsonl"
        if not t_path.is_file():
            continue
        mtime = t_path.stat().st_mtime
        if mtime >= cutoff:
            items.append((mtime, entry.name, t_path))

    items.sort(reverse=True)
    if not items:
        print(f"[INFO] 最近 {args.hours} 小时内没有其他活跃会话记录。")
        return 0

    print(f"最近 {args.hours} 小时内活跃的其他会话（共 {len(items)} 个）：")
    for mtime, conv_id, t_path in items[: args.limit]:
        ts = dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
        first_u, last_u, steps = _summarize_transcript(t_path)
        print(f"- [{ts}] {conv_id} ({steps} steps)")
        if first_u:
            print(f"  开题：{first_u}")
        if last_u and last_u != first_u:
            print(f"  最近：{last_u}")
        print(f"  路径：{t_path}")
    return 0


# ---------------------------------------------------------------------------
# Mode: --set-hub / --clear-hub / --pre-hook
# ---------------------------------------------------------------------------


def cmd_set_hub(args: argparse.Namespace) -> int:
    handover_dir = _resolve_handover_dir(args)
    handover_dir.mkdir(parents=True, exist_ok=True)
    conv_id = args.set_hub.strip()
    if not conv_id:
        print("[ERR] --set-hub 不能为空。", file=sys.stderr)
        return 2
    existing = _load_hub_session_data(handover_dir)
    payload: dict[str, Any] = {
        "hubConversationId": conv_id,
        "updatedAt": dt.datetime.now().isoformat(timespec="seconds"),
    }
    if isinstance(existing.get("extraHubIds"), list) and existing["extraHubIds"]:
        payload["extraHubIds"] = existing["extraHubIds"]
    path = _hub_session_path(handover_dir)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] 已将总管钩子（PreInvocation / PreToolUse）专绑到会话: {conv_id}")
    return 0


def cmd_clear_hub(args: argparse.Namespace) -> int:
    path = _hub_session_path(_resolve_handover_dir(args))
    if path.is_file():
        path.unlink()
        print("[OK] 已解除总管会话 ID 专绑。")
    else:
        print("[OK] 当前未配置总管会话专绑。")
    return 0


def _load_hook_state() -> dict[str, Any]:
    try:
        if HOOK_STATE_FILE.is_file():
            data = json.loads(HOOK_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_hook_state(state: dict[str, Any]) -> None:
    try:
        HOOK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def cmd_pre_hook(args: argparse.Namespace) -> int:
    raw = sys.stdin.read().strip()
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}

    # Gate on first model invocation in a turn to avoid repeated overhead across tool loops.
    inv_num = payload.get("invocationNum")
    if isinstance(inv_num, int) and inv_num > 0:
        print(json.dumps({"injectSteps": [], "terminationBehavior": ""}))
        return 0

    handover_dir = _resolve_handover_dir(args)
    allowed_ids = _load_allowed_hub_ids(handover_dir)
    conv_id = str(payload.get("conversationId", "")).strip()
    if allowed_ids and conv_id not in allowed_ids:
        print(json.dumps({"injectSteps": [], "terminationBehavior": ""}))
        return 0

    files = _pending_receipts(handover_dir)
    if not files:
        print(json.dumps({"injectSteps": [], "terminationBehavior": ""}))
        return 0

    conv_key = conv_id or "default"
    turn_anchor = str(payload.get("initialNumSteps", ""))
    fp_raw = "|".join(f"{p.name}:{int(p.stat().st_mtime_ns)}" for p in files)
    fingerprint = hashlib.sha256(fp_raw.encode("utf-8")).hexdigest()[:16]
    dedup_key = f"{conv_key}:{turn_anchor}:{fingerprint}"

    state = _load_hook_state()
    if state.get("lastKey") == dedup_key:
        print(json.dumps({"injectSteps": [], "terminationBehavior": ""}))
        return 0

    state["lastKey"] = dedup_key
    _save_hook_state(state)

    file_list = ", ".join(p.name for p in files)
    msg = (
        f"[hub-handover] 检测到 {handover_dir} 中有 {len(files)} 份未处理专席回执：{file_list}。"
        "请在回复用户前先读取这些回执，按需同步更新 FOCUS.md / PROJECTS_MAP.md / memory/decisions.md，"
        "处理后运行 handover_tool.py --archive 清空收件箱。"
    )
    out = {
        "injectSteps": [{"systemMessage": {"systemMessage": msg}}],
        "terminationBehavior": "",
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------
# Mode: --guard-hook (PreToolUse write-protection for Antigravity + Claude Code)
# ---------------------------------------------------------------------------


def _load_protected_targets(
    hub_dir: pathlib.Path,
    handover_dir: pathlib.Path,
    cli_protect: list[str],
) -> list[tuple[str, str, str]]:
    """Return list of (display_label, normalized_abs_path, basename_lower)."""
    raw_entries: list[str] = list(DEFAULT_PROTECTED_RELPATHS)
    cfg_path = handover_dir / HUB_PROTECT_FILENAME
    try:
        if cfg_path.is_file():
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(cfg, dict):
                if isinstance(cfg.get("protectedPaths"), list):
                    raw_entries = [str(x) for x in cfg["protectedPaths"] if str(x).strip()]
                if isinstance(cfg.get("extraPaths"), list):
                    raw_entries.extend(str(x) for x in cfg["extraPaths"] if str(x).strip())
    except (OSError, json.JSONDecodeError):
        pass

    raw_entries.extend(str(x) for x in cli_protect if str(x).strip())

    seen: set[str] = set()
    targets: list[tuple[str, str, str]] = []
    for entry in raw_entries:
        norm = _norm_path(entry, base=hub_dir)
        if norm in seen:
            continue
        seen.add(norm)
        basename = pathlib.Path(norm).name.lower()
        targets.append((entry, norm, basename))
    return targets


def _match_path_to_protected(
    candidate_path: str,
    cwd_path: pathlib.Path,
    protected: list[tuple[str, str, str]],
) -> str | None:
    if not candidate_path.strip():
        return None
    cand_norm = _norm_path(candidate_path, base=cwd_path)
    for label, prot_norm, _ in protected:
        if cand_norm == prot_norm or cand_norm.startswith(prot_norm + os.sep):
            return label
    return None


def _match_shell_to_protected(
    command: str,
    protected: list[tuple[str, str, str]],
) -> str | None:
    if not command.strip():
        return None
    if not SHELL_MUTATION_RE.search(command):
        return None
    cmd_norm_slashes = command.replace("\\", "/")
    cmd_lower = cmd_norm_slashes.lower()
    for label, prot_norm, basename in protected:
        prot_slash = prot_norm.replace("\\", "/").lower()
        if prot_slash in cmd_lower:
            return label
        label_slash = label.replace("\\", "/").lower()
        if label_slash and re.search(
            rf"(?:^|[\s\"'/\\]){re.escape(label_slash)}(?:$|[\s\"'/\\:;|&])",
            cmd_lower,
        ):
            return label
        if basename and re.search(
            rf"(?:^|[\s\"'/\\]){re.escape(basename)}(?:$|[\s\"'/\\:;|&])",
            cmd_lower,
        ):
            return label
    return None


def _emit_guard_result(protocol: str, action: str, reason: str = "") -> int:
    """Emit protocol-compliant PreToolUse decision.

    Antigravity: exit 0 + stdout JSON {"decision": "allow"|"deny"|"force_ask", ...}
    Claude Code: allow -> exit 0; deny -> stderr + exit 2; ask -> exit 0 + hookSpecificOutput JSON.
    """
    if protocol == "antigravity":
        payload: dict[str, Any] = {"decision": action}
        if reason:
            payload["reason"] = reason
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    if action == "allow":
        return 0
    if action == "deny":
        print(reason, file=sys.stderr)
        return 2
    out = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


def cmd_guard_hook(args: argparse.Namespace) -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict):
        return 0

    if isinstance(payload.get("toolCall"), dict):
        protocol = "antigravity"
        tc = payload["toolCall"]
        tool_name = str(tc.get("name", "")).strip()
        tool_args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
        session_id = str(payload.get("conversationId", "")).strip()
    elif "tool_name" in payload:
        protocol = "claude_code"
        tool_name = str(payload.get("tool_name", "")).strip()
        tool_args = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
        session_id = str(payload.get("session_id", "")).strip()
    else:
        return 0

    tool_lower = tool_name.lower()
    if tool_lower not in DIRECT_WRITE_TOOLS and tool_lower not in SHELL_TOOLS:
        return _emit_guard_result(protocol, "allow")

    hub_dir = _resolve_hub_dir(args)
    handover_dir = _resolve_handover_dir(args)
    protected = _load_protected_targets(hub_dir, handover_dir, args.protect or [])
    cwd_raw = str(payload.get("cwd", "")).strip()
    cwd_path = pathlib.Path(cwd_raw).expanduser() if cwd_raw else pathlib.Path.cwd()

    matched: str | None = None
    if tool_lower in DIRECT_WRITE_TOOLS:
        for key in ("Path", "TargetFile", "file_path", "path", "notebook_path"):
            val = tool_args.get(key)
            if isinstance(val, str) and val.strip():
                matched = _match_path_to_protected(val, cwd_path, protected)
                if matched:
                    break
    elif tool_lower in SHELL_TOOLS:
        cmd_str = str(tool_args.get("CommandLine") or tool_args.get("command") or "")
        matched = _match_shell_to_protected(cmd_str, protected)

    if not matched:
        return _emit_guard_result(protocol, "allow")

    allowed_ids = _load_allowed_hub_ids(handover_dir)
    if allowed_ids:
        if session_id and session_id in allowed_ids:
            return _emit_guard_result(protocol, "allow")
        reason = (
            f"[hub-handover] 写保护硬拦截：受保护总控文件 ({matched}) 仅允许已绑定的总管会话修改。"
            "请不要直接修改总账，改为运行 handover_tool.py --write 提交 <=10 行交接回执到 handover/。"
        )
        return _emit_guard_result(protocol, "deny", reason)

    if args.strict:
        reason = (
            f"[hub-handover] 写保护硬拦截：受保护文件 ({matched}) 尚未绑定总管会话 ID（.hub_session.json），"
            "--strict 模式下拒绝写入。请先在总管窗口运行 handover_tool.py --set-hub <conversationId>。"
        )
        return _emit_guard_result(protocol, "deny", reason)

    reason = (
        f"[hub-handover] 即将修改受保护总控文件 ({matched})，但尚未通过 --set-hub 绑定总管会话 ID。"
        "请确认当前是否为总管窗口，建议尽快执行 handover_tool.py --set-hub <conversationId> 启用自动区分。"
    )
    action = "force_ask" if protocol == "antigravity" else "ask"
    return _emit_guard_result(protocol, action, reason)


# ---------------------------------------------------------------------------
# Mode: --audit (1-second zero-dependency deterministic hub health audit)
# ---------------------------------------------------------------------------


def _strip_code_spans(md_text: str) -> str:
    text = re.sub(r"```.*?```", "", md_text, flags=re.S)
    text = re.sub(r"`[^`\n]+`", "", text)
    return text


def _is_placeholder_secret(matched_text: str) -> bool:
    lower = matched_text.lower()
    if any(hint in lower for hint in SECRET_PLACEHOLDER_HINTS):
        return True
    # Repeated single char body like sk-aaaaaaaaaaaa...
    body = matched_text.split("-", 1)[-1].split("_", 1)[-1]
    if len(set(body)) <= 3:
        return True
    return False


def _walk_hub_files(hub_dir: pathlib.Path) -> list[pathlib.Path]:
    result: list[pathlib.Path] = []
    for root, dirs, files in os.walk(hub_dir):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
        root_path = pathlib.Path(root)
        for name in files:
            result.append(root_path / name)
    return result


def run_audit(
    hub_dir: pathlib.Path,
    handover_dir: pathlib.Path,
    stale_days: int = 30,
    today: dt.date | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    today_date = today or dt.date.today()
    findings: list[dict[str, str]] = []
    stats: dict[str, Any] = {}

    def add(level: str, check: str, message: str) -> None:
        findings.append({"level": level, "check": check, "message": message})

    if not hub_dir.is_dir():
        add("FAIL", "hub_dir", f"总控目录不存在: {hub_dir}")
        return {
            "hub_dir": str(hub_dir),
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
            "findings": findings,
            "stats": stats,
        }

    all_files = _walk_hub_files(hub_dir)

    # 1. AGENTS.md size & Codex 32 KiB cumulative budget
    agents_md = hub_dir / "AGENTS.md"
    if not agents_md.is_file():
        add("FAIL", "agents_size", "缺少顶层入口文件 AGENTS.md。")
    else:
        raw_bytes = agents_md.read_bytes()
        lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
        stats["agents_lines"] = len(lines)
        stats["agents_bytes"] = len(raw_bytes)
        if len(lines) > 200:
            add("FAIL", "agents_size", f"AGENTS.md 达到 {len(lines)} 行（超 200 行红线），请压缩为纯导航。")
        elif len(lines) > 180:
            add("WARN", "agents_size", f"AGENTS.md 达到 {len(lines)} 行（建议压在 180 行以内）。")
        if len(raw_bytes) > 16384:
            add("FAIL", "agents_size", f"AGENTS.md 体积 {len(raw_bytes)} B（超 16 KB），挤压上下文预算。")
        elif len(raw_bytes) > 8192:
            add("WARN", "agents_size", f"AGENTS.md 体积 {len(raw_bytes)} B（建议控在 8 KB 以内）。")

    all_agents = [p for p in all_files if p.name == "AGENTS.md"]
    total_agents_bytes = sum(p.stat().st_size for p in all_agents)
    stats["cumulative_agents_bytes"] = total_agents_bytes
    if total_agents_bytes >= 32768:
        add(
            "FAIL",
            "codex_budget",
            f"目录树内 {len(all_agents)} 份 AGENTS.md 累计 {total_agents_bytes} B（>= 32 KiB），"
            "Codex 将触发静默截断。",
        )
    elif total_agents_bytes >= 28672:
        add(
            "WARN",
            "codex_budget",
            f"目录树内 {len(all_agents)} 份 AGENTS.md 累计 {total_agents_bytes} B（逼近 Codex 32 KiB 上限）。",
        )

    # 2. CLAUDE.md bridge & shielding check
    claude_md = hub_dir / "CLAUDE.md"
    if not claude_md.exists() and not claude_md.is_symlink():
        add("WARN", "claude_bridge", "缺少 CLAUDE.md 桥接文件（建议新建 1 行文件写入 @AGENTS.md 兼容 Claude Code）。")
    elif claude_md.is_symlink():
        add("WARN", "claude_bridge", "CLAUDE.md 是软链接（Windows 易失效且 Claude Edit 工具拒写），建议改为 1 行普通文件 @AGENTS.md。")
    else:
        claude_text = claude_md.read_text(encoding="utf-8", errors="replace")
        if "@AGENTS.md" not in claude_text:
            add("WARN", "claude_bridge", "CLAUDE.md 未包含 @AGENTS.md，可能会在 Claude Code 中屏蔽 AGENTS.md。")

    for conflict in (hub_dir / "CLAUDE.local.md", hub_dir / ".claude" / "CLAUDE.md"):
        if conflict.is_file():
            rel = conflict.relative_to(hub_dir).as_posix()
            add("WARN", "claude_bridge", f"检测到 {rel}，请确认未在 Claude Code 中屏蔽顶层 AGENTS.md。")

    # 3. FOCUS.md bloat & overdue dates
    focus_md = hub_dir / "FOCUS.md"
    if not focus_md.is_file():
        add("FAIL", "focus_health", "缺少核心总账 FOCUS.md。")
    else:
        focus_text = focus_md.read_text(encoding="utf-8", errors="replace")
        focus_lines = focus_text.splitlines()
        stats["focus_lines"] = len(focus_lines)
        if len(focus_lines) > 120:
            add("FAIL", "focus_health", f"FOCUS.md 膨胀至 {len(focus_lines)} 行（目标 60–80 行），请做减法。")
        elif len(focus_lines) > 80:
            add("WARN", "focus_health", f"FOCUS.md 为 {len(focus_lines)} 行（略超 80 行建议上限）。")

        checked_count = len(re.findall(r"^\s*-\s*\[[xX]\]", focus_text, flags=re.M))
        stats["focus_checked_tasks"] = checked_count
        if checked_count >= 5:
            add("WARN", "focus_health", f"FOCUS.md 残留 {checked_count} 条已完成待办 `- [x]`，建议清理出顶层。")

        # Freshness check on FOCUS.md header update date (>7 days triggers WARN)
        for raw_line in focus_lines[:10]:
            if "更新" in raw_line or "Updated" in raw_line:
                m_upd = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", raw_line)
                if m_upd:
                    try:
                        upd_date = dt.date(int(m_upd.group(1)), int(m_upd.group(2)), int(m_upd.group(3)))
                        age_days = (today_date - upd_date).days
                        stats["focus_age_days"] = age_days
                        if age_days > 7:
                            add(
                                "WARN",
                                "focus_health",
                                f"FOCUS.md 更新日期停留在 {m_upd.group(0)}（已过去 {age_days} 天），建议做一次周度核对刷新。",
                            )
                    except ValueError:
                        pass
                break

        overdue: list[str] = []
        deadline_line_re = re.compile(
            r"^\s*-\s*(?:\*\*)?20\d{2}-\d{2}-\d{2}|(?:截止|deadline|ddl|\bdue\b)",
            re.IGNORECASE,
        )
        for idx, raw_line in enumerate(focus_lines, 1):
            if "更新" in raw_line or "Updated" in raw_line or "✅" in raw_line:
                continue
            if re.match(r"^\s*-\s*\[[xX]\]", raw_line):
                continue
            cleaned_line = re.sub(r"~~.*?~~", "", raw_line)
            if not deadline_line_re.search(cleaned_line):
                continue
            # Ignore parenthetical historical notes such as (2026-11-12 起 90 天).
            cleaned_line = re.sub(r"[（(][^）)]*[）)]", "", cleaned_line)
            for m in re.finditer(r"\b(20\d{2})-(\d{2})-(\d{2})\b", cleaned_line):
                try:
                    d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                except ValueError:
                    continue
                if d < today_date - dt.timedelta(days=1):
                    overdue.append(f"L{idx}:{m.group(0)}")
        if overdue:
            sample = ", ".join(overdue[:5])
            extra = f" 等共 {len(overdue)} 处" if len(overdue) > 5 else ""
            add("WARN", "focus_health", f"FOCUS.md 存在未划线的历史/过期日期：{sample}{extra}。")

    # 4. Relative links & bare [[wikilink]] ambiguity
    md_stems: dict[str, list[str]] = {}
    for p in all_files:
        if p.suffix.lower() == ".md":
            md_stems.setdefault(p.stem.lower(), []).append(p.relative_to(hub_dir).as_posix())

    core_docs: list[pathlib.Path] = []
    for name in ("AGENTS.md", "FOCUS.md", "PROJECTS_MAP.md", "handover/README.md"):
        p = hub_dir / name
        if p.is_file():
            core_docs.append(p)
    for subdir in ("docs", "memory"):
        d = hub_dir / subdir
        if d.is_dir():
            core_docs.extend(sorted(d.glob("*.md")))

    link_re = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)\)")
    wikilink_re = re.compile(r"\[\[([^\[\]|#]+)(?:[#|][^\[\]]*)?\]\]")
    routing_names = {"AGENTS.md", "FOCUS.md", "PROJECTS_MAP.md"}

    for doc in core_docs:
        rel_doc = doc.relative_to(hub_dir).as_posix()
        text = _strip_code_spans(doc.read_text(encoding="utf-8", errors="replace"))
        for m in link_re.finditer(text):
            target = m.group(1).strip()
            if (
                not target
                or target.startswith(("#", "http://", "https://", "mailto:", "file://"))
                or "<" in target
                or ">" in target
            ):
                continue
            target_path_str = target.split("#", 1)[0].split("?", 1)[0]
            if not target_path_str:
                continue
            resolved = (doc.parent / target_path_str).resolve()
            if not resolved.exists():
                if target_path_str.startswith("../"):
                    add("WARN", "broken_link", f"{rel_doc} 中的外部相对链接目标不存在：{target_path_str}")
                else:
                    add("FAIL", "broken_link", f"{rel_doc} 存在库内断链：{target_path_str}")

        if doc.name in routing_names:
            found_wiki = sorted(set(m.group(1).strip() for m in wikilink_re.finditer(text)))
            if found_wiki:
                ambiguous = [
                    w for w in found_wiki if len(md_stems.get(w.lower(), [])) > 1
                ]
                extra = f"（其中存在重名歧义：{', '.join(ambiguous)}）" if ambiguous else ""
                add(
                    "WARN",
                    "wikilink_ambiguity",
                    f"{rel_doc} 使用了裸双链 [[{found_wiki[0]}]]{extra}，建议改为显式相对路径避免 CLI Agent 读错。",
                )

    # 5. Plaintext secret scan
    for p in all_files:
        if p.suffix.lower() not in TEXT_AUDIT_EXTS:
            continue
        try:
            if p.stat().st_size > 512 * 1024:
                continue
            content = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel_p = p.relative_to(hub_dir).as_posix()
        for line_no, line in enumerate(content.splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                m = pat.search(line)
                if m and not _is_placeholder_secret(m.group(0)):
                    add("FAIL", "secret_leak", f"疑似明文密钥泄漏 ({label})：{rel_p}:L{line_no}")

    # 6. Handover inbox backlog & stale done archive / stale rules
    pending = _pending_receipts(handover_dir)
    stats["pending_receipts"] = len(pending)
    if len(pending) >= 5:
        add("WARN", "handover_backlog", f"handover/ 堆积了 {len(pending)} 份未处理回执，请尽快在总管窗口合入并 --archive。")

    now_ts = time.time()
    stale_cutoff = now_ts - stale_days * 86400
    done_dir = handover_dir / "done"
    if done_dir.is_dir():
        stale_done = [
            p
            for p in done_dir.iterdir()
            if p.is_file() and p.suffix.lower() == ".md" and p.stat().st_mtime < stale_cutoff
        ]
        if stale_done:
            add(
                "WARN",
                "stale_archive",
                f"handover/done/ 中有 {len(stale_done)} 份归档回执超过 {stale_days} 天，建议清理。",
            )

    for sub in ("rules", "sop"):
        sub_dir = hub_dir / sub
        if sub_dir.is_dir():
            stale_rules = [
                p.relative_to(hub_dir).as_posix()
                for p in sorted(sub_dir.rglob("*.md"))
                if p.stat().st_mtime < stale_cutoff
            ]
            if stale_rules:
                sample = ", ".join(stale_rules[:3])
                add(
                    "WARN",
                    "stale_rules",
                    f"{sub}/ 下有 {len(stale_rules)} 份规则超过 {stale_days} 天未更新（如 {sample}），建议复核是否过时。",
                )

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "hub_dir": str(hub_dir),
        "elapsed_ms": elapsed_ms,
        "findings": findings,
        "stats": stats,
    }


def cmd_audit(args: argparse.Namespace) -> int:
    hub_dir = _resolve_hub_dir(args)
    handover_dir = _resolve_handover_dir(args)
    today_override = None
    if args.today:
        try:
            today_override = dt.date.fromisoformat(args.today)
        except ValueError:
            print(f"[ERR] --today 格式须为 YYYY-MM-DD: {args.today}", file=sys.stderr)
            return 2

    report = run_audit(hub_dir, handover_dir, stale_days=args.stale_days, today=today_override)
    findings = report["findings"]
    fails = [f for f in findings if f["level"] == "FAIL"]
    warns = [f for f in findings if f["level"] == "WARN"]

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if fails else 0

    if args.brief:
        if fails or warns:
            for item in fails + warns:
                print(f"[{item['level']}] {item['message']}")
        return 1 if fails else 0

    status = "FAIL" if fails else ("WARN" if warns else "PASS")
    print(
        f"[AUDIT {status}] {hub_dir} ({report['elapsed_ms']} ms) | "
        f"FAIL={len(fails)}, WARN={len(warns)}"
    )
    stats = report["stats"]
    if stats:
        summary_parts = []
        if "agents_lines" in stats:
            summary_parts.append(f"AGENTS.md={stats['agents_lines']}行/{stats['agents_bytes']}B")
        if "cumulative_agents_bytes" in stats:
            summary_parts.append(f"累计AGENTS={stats['cumulative_agents_bytes']}B/32768B")
        if "focus_lines" in stats:
            summary_parts.append(f"FOCUS.md={stats['focus_lines']}行")
        if "pending_receipts" in stats:
            summary_parts.append(f"待处理回执={stats['pending_receipts']}")
        if summary_parts:
            print("  指标：" + " | ".join(summary_parts))

    if not findings:
        print("  全部机械体检项通过，无硬伤。")
    else:
        for item in findings:
            print(f"  - [{item['level']}] ({item['check']}) {item['message']}")
    return 1 if fails else 0


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Cross-session handover, PreToolUse guard, and 1-second audit utility for a local Markdown agent hub."
    )
    parser.add_argument("--hub-dir", default=None, help="Hub root directory (auto-discovered if omitted).")
    parser.add_argument("--handover-dir", default=None, help="Handover inbox directory.")
    parser.add_argument("--brain-dir", default=str(_default_brain_dir()), help="Session transcript directory.")

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--init", metavar="HUB_DIR", help="Initialize hub skeleton files into HUB_DIR.")
    mode.add_argument("--write", action="store_true", help="Write a compact handover receipt.")
    mode.add_argument("--archive", action="store_true", help="Archive or delete processed receipts.")
    mode.add_argument("--scan-transcripts", action="store_true", help="Scan recent session transcripts.")
    mode.add_argument("--pre-hook", action="store_true", help="Run as Antigravity PreInvocation hook.")
    mode.add_argument("--guard-hook", action="store_true", help="Run as PreToolUse write-protection hook (Antigravity / Claude Code).")
    mode.add_argument("--audit", action="store_true", help="Run 1-second deterministic mechanical hub audit.")
    mode.add_argument("--set-hub", metavar="CONV_ID", help="Bind hooks exclusively to one hub conversation/session ID.")
    mode.add_argument("--clear-hub", action="store_true", help="Remove hub conversation/session ID binding.")

    parser.add_argument("--force", action="store_true", help="Overwrite existing files (--init).")
    parser.add_argument("--with-hooks", action="store_true", help="Also generate .agents/hooks.json (--init).")

    parser.add_argument("--project", default="unknown", help="Project name or path (--write).")
    parser.add_argument("--session", default="", help="Source session ID or tool (--write).")
    parser.add_argument("--done", default="", help="Completed facts summary (--write).")
    parser.add_argument("--files", default="", help="Modified local files (--write).")
    parser.add_argument("--sync-hint", default="", help="Suggested hub updates (--write).")
    parser.add_argument("--next-action", default="", help="Next single action (--write).")

    parser.add_argument("--delete", action="store_true", help="Delete instead of archiving (--archive).")
    parser.add_argument("--no-audit", action="store_true", help="Skip silent brief audit after --archive.")

    parser.add_argument("--hours", type=float, default=24.0, help="Lookback hours (--scan-transcripts).")
    parser.add_argument("--limit", type=int, default=10, help="Max sessions listed (--scan-transcripts).")
    parser.add_argument("--exclude-id", default="", help="Conversation ID to exclude (--scan-transcripts).")

    parser.add_argument("--protect", action="append", default=[], help="Extra protected path for --guard-hook (repeatable).")
    parser.add_argument("--strict", action="store_true", help="Deny writes when .hub_session.json is unbound (--guard-hook).")

    parser.add_argument("--brief", action="store_true", help="Print only WARN/FAIL lines (--audit).")
    parser.add_argument("--json", action="store_true", help="Output JSON report (--audit).")
    parser.add_argument("--stale-days", type=int, default=30, help="Stale threshold in days (--audit / --archive).")
    parser.add_argument("--today", default="", help="Override YYYY-MM-DD date for testing (--audit).")
    return parser


def main() -> int:
    _configure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args()
    if args.init is not None:
        return cmd_init(args)
    if args.write:
        if not args.done:
            parser.error("--write requires --done")
        return cmd_write(args)
    if args.archive:
        return cmd_archive(args)
    if args.scan_transcripts:
        return cmd_scan_transcripts(args)
    if args.pre_hook:
        return cmd_pre_hook(args)
    if args.guard_hook:
        return cmd_guard_hook(args)
    if args.audit:
        return cmd_audit(args)
    if args.set_hub is not None:
        return cmd_set_hub(args)
    if args.clear_hub:
        return cmd_clear_hub(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
