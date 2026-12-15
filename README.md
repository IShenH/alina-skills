# alina-skills

**English** | [简体中文](./README.zh-CN.md)

A lightweight collection of Markdown-first Agent Skills for solo builders, indie makers, and power users of AI coding/writing agents.

Core philosophy: **Plain Markdown + single-file, zero-dependency Python scripts that sit cleanly on top of your existing agent clients (Claude Code, Codex, Antigravity, Cursor, Obsidian) — no databases, no background daemons, no heavy frameworks.**

---

## Skills Included

| Skill | Directory | Focus | Problem It Solves |
| :--- | :--- | :--- | :--- |
| **`hub-handover`** ⭐ | [`hub-handover/`](./hub-handover) | Cross-session personal hub & multi-window coordination | Keeps multi-repo, multi-window workflows in sync without concurrent overwrites, bloated context, or window-closing anxiety |
| **`project-doc-bootstrap`** | [`project-doc-bootstrap/`](./project-doc-bootstrap) | 4-layer project doc skeleton + sync checker | Scaffolds `AGENTS.md`, `PROJECT.md`, directory maps, and `docs/` with a single source of truth plus a `Stop` hook for dead links and stale progress |
| **`voice-profile`** | [`voice-profile/`](./voice-profile) | Personal writing voice profile (plain Markdown) | Aligns drafts and edits to your real voice using evidence-backed profiling and 2-hit staging promotion, strictly isolated from coding rules |
| **`high-eq-chat`** | [`high-eq-chat/`](./high-eq-chat) | Empathetic thinking & communication coach | Helps you understand the other person's reality first and articulate independent views clearly without sounding preachy or robotic |
| **`my_reflection`** | [`my_reflection/`](./my_reflection) | Session reflection & knowledge capture | Turns a debugging, study, or build session into a durable Markdown note or project archive |
| **`concept-learning`** | [`concept-learning/`](./concept-learning) | Concept explanation & staged learning | Crisp one-shot explanations by default; opt-in staged teaching with recall checks when needed |
| **`hermes-remote-pair`** | [`hermes-remote-pair/`](./hermes-remote-pair) | Remote agent-to-agent HTTP pairing | Lightweight, battle-tested bidirectional HTTP collaboration between agents (`client` + `server` sub-skills) |

---

## Quick Install

### Option 1: Ask your Agent to install it (Recommended)
Send this prompt to Claude Code, Codex, or Antigravity:

```text
Install this skill for me: https://github.com/IShenH/alina-skills/tree/main/hub-handover
```
*(Replace `hub-handover` with any skill folder listed above.)*

### Option 2: Use the `skills` CLI
```bash
npx skills add IShenH/alina-skills
```

### Option 3: Manual copy
Clone this repository and copy any skill folder into your client's skills directory (for example `~/.codex/skills/`, `~/.agents/skills/`, or a workspace `.agents/skills/`).

---

## Featured: `hub-handover` — Minimal Personal Multi-Agent Hub

If you juggle multiple local repositories (code + writing + ops) across separate windows and days, and don't want to maintain SQLite lock engines or fragile background daemons just to keep your master ledger straight, `hub-handover` gives you a lean, zero-dependency closed loop:

1. **One-command hub scaffold (`--init` + `templates/`)**
   - Generates `AGENTS.md` (with explicit module isolation and Codex 32 KiB cumulative budget reminders), a 1-line `CLAUDE.md` (`@AGENTS.md` bridge to avoid Claude Code shadowing and Windows symlink pitfalls), a compact 60–80 line `FOCUS.md`, `PROJECTS_MAP.md`, a `memory/` layer (`profile.md`, `decisions.md`, `people.md`), and a sub-project template with a top-20-line state machine.
2. **Append-only receipt inbox (`--write` / `--pre-hook` / `--archive`)**
   - Worker windows never edit the master ledger directly. After real deliverables, they append a `<=10`-line receipt into `handover/`. A single bound hub session ingests pending receipts via a `PreInvocation` hook, updates the master files once, and archives the inbox — preventing concurrent overwrites with zero databases.
3. **Code-level `PreToolUse` write-protection guard (`--guard-hook`)**
   - Verbal "do not edit" rules degrade in long conversations. `--guard-hook` enforces hard blocks on core hub & memory files (`AGENTS.md`, `CLAUDE.md`, `FOCUS.md`, `PROJECTS_MAP.md`, `memory/profile.md`, `memory/decisions.md`, `memory/people.md`, plus legacy `docs/decisions.md` and custom `extraPaths` via `.hub_protect.json`).
   - One script auto-detects **Antigravity** (`exit 0` + JSON `deny`) and **Claude Code** (`exit 2` + `stderr`), allowing only the bound hub session ID in `.hub_session.json`.
4. **1-second deterministic audit (`--audit`)**
   - Zero-token local health check covering `AGENTS.md` line/byte limits & Codex 32 KiB cumulative truncation risk, `CLAUDE.md` bridge conflicts, `FOCUS.md` bloat, overdue dates & 7-day staleness, broken intra-hub links & bare `[[wikilink]]` ambiguity, plaintext secret leaks, and stale archives.
   - Rides silently at the end of `--archive` (zero noise when clean; surfaces warnings immediately when something drifts).
5. **3-question conversation retention filter**
   - Clear boundary for read-only chat windows (zero handover needed) plus a 10-line extraction prompt to eliminate window-closing anxiety.

**Honest boundaries**: Workspace-level `PreToolUse` hooks only guard sessions opened inside the hub folder; to block cross-repo writes from other workspaces, register the hook globally (`~/.gemini/config/hooks.json` or `~/.claude/settings.json`). Shell command matching catches accidental mutations, not adversarial sandboxing — pair it with Git for full rollback safety.

See [`hub-handover/SKILL.md`](./hub-handover/SKILL.md) for full instructions.

---

## Local Validation & Tests

```bash
python tests/validate_skills.py
python tests/test_hub_handover.py
```

---

## License

MIT © 2026 IShenH
