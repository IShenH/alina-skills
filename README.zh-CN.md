# alina-skills

[English](./README.md) | **简体中文**

一套面向个人开发者、超级个体与 AI 重度用户的轻量 Agent Skills 合集。

核心设计原则：**纯 Markdown + 零外部依赖脚本，依附在你原有的 Agent 客户端（Claude Code / Codex / Antigravity / Cursor / Obsidian）之上，不造重型框架。**

---

## 技能一览

| Skill | 目录 | 定位 | 解决什么问题 |
| :--- | :--- | :--- | :--- |
| **`hub-handover`** ⭐ | [`hub-handover/`](./hub-handover) | 个人多 Agent 跨会话总控协同 + 极简总控骨架 | 一人多线作战时，多项目分仓开窗断层、并发改乱总账、上下文越用越胖、关窗不知留什么 |
| **`project-doc-bootstrap`** | [`project-doc-bootstrap/`](./project-doc-bootstrap) | 项目四层极简文档体系 + 同步自检脚本 | 为新项目或存量项目搭建 `AGENTS.md` / `PROJECT.md` / 地图 / `docs/` 骨架，规范单一事实源并附带 `Stop` 钩子查死链与漏更进度 |
| **`voice-profile`** | [`voice-profile/`](./voice-profile) | 个人写作语气与风格档案（纯 Markdown） | 写作/改稿时贴近个人真实口吻，通过「双证据建档 + 待观察区二次出现才转正」防止一次性口嗨污染规则，与代码任务严格隔离 |
| **`high-eq-chat`** | [`high-eq-chat/`](./high-eq-chat) | 理解他人与高情商表达教练 | 基于「感受切入 → 具体共情 → 现实连接 → 思想延伸 → 独立表达」，用于回复打磨、表达诊断与情景对练 |
| **`my_reflection`** | [`my_reflection/`](./my_reflection) | 会话复盘与知识沉淀 | 把一次调试、学习或开发会话快速整理成长期 Markdown 笔记或项目归档 |
| **`concept-learning`** | [`concept-learning/`](./concept-learning) | 概念讲解与分阶段学习 | 默认轻量一次性讲透，按需开启分阶段教学与回忆自测 |
| **`hermes-remote-pair`** | [`hermes-remote-pair/`](./hermes-remote-pair) | Hermes 远程 Agent 协作 | 轻量化、可落地的 Agent-to-Agent HTTP 双向协作（含 client / server 两个子 skill） |

---

## 快速安装

### 方式一：直接让你的 Agent 安装（推荐）
把下面这句话发给你的 Claude Code / Codex / Antigravity：

```text
帮我安装这个 skill：https://github.com/IShenH/alina-skills/tree/main/hub-handover
```
*(把末尾的 `hub-handover` 换成你想装的任意子目录名即可。)*

### 方式二：使用 `skills` CLI
```bash
npx skills add IShenH/alina-skills
```

### 方式三：手动复制
Clone 本仓库后，把对应 skill 子目录复制到你客户端的 skills 目录（如 `~/.codex/skills/`、`~/.agents/skills/` 或项目内的 `.agents/skills/`）。

---

## 主打推荐：`hub-handover` 个人多 Agent 总控工作台

如果你同时推进多个分散在不同目录的项目，既写代码又做内容，又不想为了管记忆去折腾 SQLite 写锁或重型后台服务，`hub-handover` 提供了一套纯 Markdown + 单文件零依赖 Python 脚本的极简闭环：

1. **一键初始化极简骨架（`--init` + `templates/`）**：`AGENTS.md`（含显式模块隔离与 Codex 32 KiB 累计字节提醒）+ 1 行 `CLAUDE.md`（`@AGENTS.md` 跨工具桥接）+ 60–80 行 `FOCUS.md` + `PROJECTS_MAP.md` + `memory/` 长期记忆层（`profile.md` / `decisions.md` / `people.md`）+ 顶部 20 行状态机子项目模板。
2. **轻信箱交接（`--write` / `--pre-hook` / `--archive`）**：业务窗口禁止直接改总账，完成真实交付后往 `handover/` 追加 ≤10 行独立回执；唯一总管窗口通过 `PreInvocation` 钩子自动感知并统一合入归档，零数据库防并发覆盖。
3. **代码级写保护硬拦（`--guard-hook`）**：兼容 **Antigravity**（JSON `deny`）与 **Claude Code**（`exit 2`）的 `PreToolUse` 钩子，复用 `.hub_session.json` 只放行总管会话，非总管试图改总账直接硬拦截并纠偏（配合 Git 做完整护栏）。
4. **1 秒确定性机械体检 + 极简瘦身（`--audit`）**：0 Token 消耗 1 秒扫完入口超行、Codex 32 KiB 截断风险、`CLAUDE.md` 屏蔽坑、`FOCUS.md` 过期日期与超 7 天未更新、断链与裸 `[[双链]]` 歧义、明文密钥泄漏，并挂在 `--archive` 后静默顺手触发（全绿零打扰）。
5. **对话成果留存三问**：附带免交接硬边界与关窗提炼口令，消除每次关窗口前的心理负担。

详细说明见 [`hub-handover/SKILL.md`](./hub-handover/SKILL.md)。

---

## License

MIT © 2026 IShenH
