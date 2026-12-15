#!/usr/bin/env python3
"""End-to-end automated tests for hub-handover/scripts/handover_tool.py.

Zero third-party dependencies (Python unittest standard library only).
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL_PATH = REPO_ROOT / "hub-handover" / "scripts" / "handover_tool.py"


def run_tool(
    args: list[str],
    stdin_payload: dict | str | None = None,
    cwd: pathlib.Path | None = None,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(TOOL_PATH), *args]
    input_text = None
    if isinstance(stdin_payload, dict):
        input_text = json.dumps(stdin_payload, ensure_ascii=False)
    elif isinstance(stdin_payload, str):
        input_text = stdin_payload
    env = os.environ.copy()
    env.pop("HUB_DIR", None)
    env.pop("HUB_HANDOVER_DIR", None)
    return subprocess.run(
        cmd,
        input=input_text,
        text=True,
        encoding="utf-8",
        capture_output=True,
        cwd=str(cwd) if cwd else None,
        env=env,
        check=False,
    )


class HubHandoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.hub = pathlib.Path(self._tmp.name) / "my-hub"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_init_and_clean_audit(self) -> None:
        res = run_tool(["--init", str(self.hub), "--with-hooks"])
        self.assertEqual(res.returncode, 0, res.stderr)

        expected = [
            "AGENTS.md",
            "CLAUDE.md",
            "FOCUS.md",
            "PROJECTS_MAP.md",
            "memory/profile.md",
            "memory/decisions.md",
            "memory/people.md",
            "docs/project-template.md",
            "handover/README.md",
            ".agents/hooks.json",
        ]
        for rel in expected:
            self.assertTrue((self.hub / rel).is_file(), f"Missing {rel}")

        self.assertEqual((self.hub / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")

        hooks_cfg = json.loads((self.hub / ".agents" / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("hub-handover-inbox", hooks_cfg)
        self.assertIn("hub-handover-guard", hooks_cfg)

        # Second --init must skip existing files without overwriting user edits.
        (self.hub / "FOCUS.md").write_text("# Custom Focus\n", encoding="utf-8")
        res2 = run_tool(["--init", str(self.hub)])
        self.assertEqual(res2.returncode, 0)
        self.assertEqual((self.hub / "FOCUS.md").read_text(encoding="utf-8"), "# Custom Focus\n")

        # Freshly initialized templates must pass --audit with zero WARN/FAIL.
        res_force = run_tool(["--init", str(self.hub), "--force"])
        self.assertEqual(res_force.returncode, 0)
        audit = run_tool(["--hub-dir", str(self.hub), "--audit", "--json"])
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        report = json.loads(audit.stdout)
        self.assertEqual(report["findings"], [], f"Unexpected findings on clean template: {report['findings']}")

    def test_write_prehook_and_archive_piggyback(self) -> None:
        run_tool(["--init", str(self.hub)])
        run_tool(["--hub-dir", str(self.hub), "--set-hub", "conv-hub-1"])

        w = run_tool([
            "--hub-dir", str(self.hub),
            "--write",
            "--project", "demo-app",
            "--session", "conv-worker-1",
            "--done", "完成首版验收",
            "--files", "README.md",
        ])
        self.assertEqual(w.returncode, 0, w.stderr)

        # Non-hub session gets empty injection.
        p_other = run_tool(
            ["--hub-dir", str(self.hub), "--pre-hook"],
            stdin_payload={"conversationId": "conv-worker-1", "invocationNum": 0, "initialNumSteps": 1},
        )
        self.assertEqual(p_other.returncode, 0)
        self.assertEqual(json.loads(p_other.stdout)["injectSteps"], [])

        # Mid-turn invocationNum > 0 is skipped cleanly.
        p_mid = run_tool(
            ["--hub-dir", str(self.hub), "--pre-hook"],
            stdin_payload={"conversationId": "conv-hub-1", "invocationNum": 2, "initialNumSteps": 5},
        )
        self.assertEqual(json.loads(p_mid.stdout)["injectSteps"], [])

        # Bound hub session at invocationNum == 0 receives receipt notice.
        p_hub = run_tool(
            ["--hub-dir", str(self.hub), "--pre-hook"],
            stdin_payload={"conversationId": "conv-hub-1", "invocationNum": 0, "initialNumSteps": 99},
        )
        steps = json.loads(p_hub.stdout)["injectSteps"]
        self.assertEqual(len(steps), 1)
        self.assertIn("demo-app", steps[0]["systemMessage"]["systemMessage"])

        # Archive on clean hub stays silent on audit.
        arch = run_tool(["--hub-dir", str(self.hub), "--archive"])
        self.assertEqual(arch.returncode, 0)
        self.assertNotIn("[AUDIT]", arch.stdout)

        # Delete CLAUDE.md and archive again -> piggyback audit surfaces warning.
        (self.hub / "CLAUDE.md").unlink()
        run_tool(["--hub-dir", str(self.hub), "--write", "--project", "demo-app", "--done", "第二轮"])
        arch2 = run_tool(["--hub-dir", str(self.hub), "--archive"])
        self.assertEqual(arch2.returncode, 0)
        self.assertIn("[AUDIT]", arch2.stdout)
        self.assertIn("CLAUDE.md", arch2.stdout)

    def test_guard_hook_antigravity_and_claude_code(self) -> None:
        run_tool(["--init", str(self.hub)])
        focus_path = str(self.hub / "FOCUS.md")
        decisions_path = str(self.hub / "memory" / "decisions.md")
        unprotected_path = str(self.hub / "scratch.md")

        # 1. Unbound hub -> Antigravity force_ask; --strict -> deny.
        g_unbound = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "any-conv",
                "cwd": str(self.hub),
                "toolCall": {"name": "edit_file", "args": {"Path": focus_path}},
            },
        )
        self.assertEqual(g_unbound.returncode, 0)
        self.assertEqual(json.loads(g_unbound.stdout)["decision"], "force_ask")

        g_strict = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook", "--strict"],
            stdin_payload={
                "conversationId": "any-conv",
                "cwd": str(self.hub),
                "toolCall": {"name": "edit_file", "args": {"Path": focus_path}},
            },
        )
        self.assertEqual(g_strict.returncode, 0)
        self.assertEqual(json.loads(g_strict.stdout)["decision"], "deny")

        # 2. Bind hub session.
        run_tool(["--hub-dir", str(self.hub), "--set-hub", "hub-main"])

        # Bound hub allowed.
        g_allow = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "hub-main",
                "cwd": str(self.hub),
                "toolCall": {"name": "edit_file", "args": {"Path": focus_path}},
            },
        )
        self.assertEqual(json.loads(g_allow.stdout)["decision"], "allow")

        # Non-hub denied (including relative ../ traversal).
        g_deny = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "worker-x",
                "cwd": str(self.hub / "docs"),
                "toolCall": {"name": "write_file", "args": {"Path": "../FOCUS.md"}},
            },
        )
        self.assertEqual(g_deny.returncode, 0)
        self.assertEqual(json.loads(g_deny.stdout)["decision"], "deny")

        # Non-hub denied on AGENTS.md, CLAUDE.md, and memory/*.md as well.
        for protected_entry in ("AGENTS.md", "CLAUDE.md", "memory/profile.md", "memory/people.md"):
            g_entry = run_tool(
                ["--hub-dir", str(self.hub), "--guard-hook"],
                stdin_payload={
                    "conversationId": "worker-x",
                    "cwd": str(self.hub),
                    "toolCall": {"name": "edit_file", "args": {"Path": str(self.hub / protected_entry)}},
                },
            )
            self.assertEqual(json.loads(g_entry.stdout)["decision"], "deny", protected_entry)

        # Non-hub writing unprotected file allowed.
        g_other = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "worker-x",
                "cwd": str(self.hub),
                "toolCall": {"name": "write_file", "args": {"Path": unprotected_path}},
            },
        )
        self.assertEqual(json.loads(g_other.stdout)["decision"], "allow")

        # Custom protected directory via .hub_protect.json.
        ext_daily = pathlib.Path(self._tmp.name) / "external-daily"
        ext_daily.mkdir()
        (self.hub / "handover" / ".hub_protect.json").write_text(
            json.dumps({"extraPaths": [str(ext_daily)]}),
            encoding="utf-8",
        )
        g_ext = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "worker-x",
                "cwd": str(ext_daily),
                "toolCall": {"name": "edit_file", "args": {"Path": str(ext_daily / "2026-12-12.md")}},
            },
        )
        self.assertEqual(json.loads(g_ext.stdout)["decision"], "deny")

        # Shell command: read-only allowed, mutating denied.
        g_sh_read = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "worker-x",
                "cwd": str(self.hub),
                "toolCall": {"name": "run_command", "args": {"CommandLine": "Get-Content FOCUS.md"}},
            },
        )
        self.assertEqual(json.loads(g_sh_read.stdout)["decision"], "allow")

        g_sh_write = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "conversationId": "worker-x",
                "cwd": str(self.hub),
                "toolCall": {"name": "run_command", "args": {"CommandLine": "Set-Content FOCUS.md 'hack'"}},
            },
        )
        self.assertEqual(json.loads(g_sh_write.stdout)["decision"], "deny")

        # 3. Claude Code protocol (exit 2 + stderr on deny, exit 0 on allow).
        cc_deny = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "session_id": "cc-worker",
                "cwd": str(self.hub),
                "tool_name": "Edit",
                "tool_input": {"file_path": decisions_path},
            },
        )
        self.assertEqual(cc_deny.returncode, 2)
        self.assertIn("写保护硬拦截", cc_deny.stderr)

        cc_allow = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "session_id": "hub-main",
                "cwd": str(self.hub),
                "tool_name": "Edit",
                "tool_input": {"file_path": decisions_path},
            },
        )
        self.assertEqual(cc_allow.returncode, 0)

        cc_bash_deny = run_tool(
            ["--hub-dir", str(self.hub), "--guard-hook"],
            stdin_payload={
                "session_id": "cc-worker",
                "cwd": str(self.hub),
                "tool_name": "Bash",
                "tool_input": {"command": "echo hacked >> FOCUS.md"},
            },
        )
        self.assertEqual(cc_bash_deny.returncode, 2)

    def test_audit_detects_all_failure_classes(self) -> None:
        run_tool(["--init", str(self.hub)])

        # Trigger CLAUDE.md missing, broken intra-hub link, bare wikilink, overdue date, checked bloat, secret, Codex 32 KiB.
        (self.hub / "CLAUDE.md").unlink()
        (self.hub / "sub").mkdir()
        (self.hub / "sub" / "AGENTS.md").write_text("x" * 33000, encoding="utf-8")

        agents_extra = "\n[Broken](docs/does-not-exist.md)\n参考 [[decisions]]\n"
        (self.hub / "AGENTS.md").write_text(
            (self.hub / "AGENTS.md").read_text(encoding="utf-8") + agents_extra,
            encoding="utf-8",
        )

        focus_text = (self.hub / "FOCUS.md").read_text(encoding="utf-8").replace("YYYY-MM-DD", "2026-11-30", 1)
        focus_extra = "\n" + "\n".join(f"- [x] done {i}" for i in range(6)) + "\n- **2026-01-10**：过期节点\n"
        (self.hub / "FOCUS.md").write_text(
            focus_text + focus_extra,
            encoding="utf-8",
        )

        # Dynamically construct synthetic token so static scanners never flag this test file.
        fake_token = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2"
        (self.hub / "docs" / "notes.md").write_text(f"token = {fake_token}\n", encoding="utf-8")

        res = run_tool(["--hub-dir", str(self.hub), "--audit", "--json", "--today", "2026-12-12"])
        self.assertEqual(res.returncode, 1)
        report = json.loads(res.stdout)
        checks = {item["check"] for item in report["findings"]}

        self.assertIn("codex_budget", checks)
        self.assertIn("claude_bridge", checks)
        self.assertIn("focus_health", checks)
        self.assertIn("broken_link", checks)
        self.assertIn("wikilink_ambiguity", checks)
        self.assertIn("secret_leak", checks)
        # Ensure stale FOCUS.md update date (>7 days) is reported.
        focus_msgs = [item["message"] for item in report["findings"] if item["check"] == "focus_health"]
        self.assertTrue(any("更新日期停留在 2026-11-30" in m for m in focus_msgs), focus_msgs)
        # Ensure secret value itself is never echoed in output.
        self.assertNotIn(fake_token, res.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
