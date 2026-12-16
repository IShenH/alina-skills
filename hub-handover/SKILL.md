---
name: hub-handover
description: >-
  跨会话与个人多 Agent 总控枢纽协同技能：支持一键初始化极简 Markdown 总控工作台（含 CLAUDE.md 跨工具桥接与顶部 20 行项目状态机模板），
  业务专席收工时写入不超过 10 行的轻量交接回执到 handover/ 收件箱，
  通过 PreToolUse 代码级写保护钩子（兼容 Antigravity 与 Claude Code）硬拦非总管误改总账，
  唯一总管会话通过 PreInvocation 钩子无感拉取或扫描 transcript.jsonl 兜底并自动附带 1 秒零依赖机械体检（--audit），
  内置周度瘦身核对（Dreaming 极简版）与对话成果留存三问。当用户说“初始化个人总控”、“收工同步给总管”、“交接一下”、
  “收一下各会话进度”、“体检一下总账”或“做一次周度瘦身核对”时使用。
---

# 跨会话个人总控协同（Hub Handover）

遵循 **“专席管本库、轻回执传总控、钩子硬拦防误写、总管统一落盘、1 秒机械体检替代理想化自律”** 原则，解决一人多线作战时“多项目分仓并行开窗、窗口间断层、并发改乱总账、上下文越用越胖”的问题。

> **路径约定**：下文 `<HUB_DIR>` 指你的个人总控目录（如 `~/Me` 或 `D:\Me`），`<SKILL_DIR>` 指本技能所在目录。脚本默认读取 `--hub-dir` / `--handover-dir` > 环境变量 `HUB_DIR` / `HUB_HANDOVER_DIR` > 向上自动发现含 `FOCUS.md` + `handover/` 的根目录。

---

## 模式 0：首次初始化个人总控工作台

当用户希望在新目录搭建一套极简个人多 Agent 总控枢纽时，直接运行一键初始化命令（**默认跳过已存在文件，不误覆盖**）：

```bash
python "<SKILL_DIR>/scripts/handover_tool.py" --init "<HUB_DIR>"
```

默认写入 9 份纯 Markdown 骨架：
- `AGENTS.md`（顶层红线、模块隔离与两跳路由，严控 < 180 行 / 8 KB，避开 Codex 32 KiB 累计截断）
- `CLAUDE.md`（仅 1 行 `@AGENTS.md`，兼容 Claude Code 新旧版并避开 Windows 软链坑）
- `FOCUS.md`（唯一动态状态总账，硬约束压在 60–80 行以内）
- `PROJECTS_MAP.md`（外部项目索引，全相对路径、禁用裸 `[[双链]]`）
- `memory/profile.md`（个人长期记忆：身份背景、能力边界、生活约束与偏好习惯，按需加载）
- `memory/decisions.md`（重大方向拍板、推翻记录与跨场景避坑红线，顶部置顶常驻红线 + 倒序写入）
- `memory/people.md`（重要人际关系背景与相处边界，真实使用时建议加入 `.gitignore`）
- `docs/project-template.md`（长线子项目模板，顶部锁死前 20 行「当前状态 + 已证伪假设」状态机）
- `handover/README.md`（轻回执收件箱规范）

### 启用自动拉取与代码级 `PreToolUse` 写保护（强烈建议）

1. **Antigravity**：
   - 初始化时加 `--with-hooks` 会自动生成工作区级 `<HUB_DIR>/.agents/hooks.json`（含 `PreInvocation` 收件箱提醒 + `PreToolUse` 写保护硬拦）。
   - **作用域提示**：工作区级 `hooks.json` 只能拦住“在 `<HUB_DIR>` 下开的非总管窗口”；如果希望连其他项目目录（如 `projects/foo`）里的窗口跨目录误改 `<HUB_DIR>/FOCUS.md` 也一并硬拦，把 `<SKILL_DIR>/templates/hooks/antigravity.hooks.json` 合并到全局 `~/.gemini/config/hooks.json`。
2. **Claude Code**：
   - 参考 `<SKILL_DIR>/templates/hooks/claude-code.settings.json`，合并到 `.claude/settings.json`（工作区级）或 `~/.claude/settings.json`（全局跨仓库硬拦）。
   - 脚本自动识别协议：Antigravity 返回 `exit 0` + `{"decision": "deny"}`，Claude Code 返回 `exit 2` + `stderr`。
3. **自定义受保护文件清单**：
   - 默认保护 `AGENTS.md`、`CLAUDE.md`、`FOCUS.md`、`PROJECTS_MAP.md`、`memory/profile.md`、`memory/decisions.md`、`memory/people.md`（同时兼容旧版 `docs/decisions.md`）。
   - 如需追加外部文件或目录（例如日记目录 `Daily/`），在 `<HUB_DIR>/handover/.hub_protect.json` 中写入：
     ```json
     {
       "extraPaths": ["/path/to/your/Daily"]
     }
     ```
4. **绑定唯一总管会话**：在总管窗口运行一次 `--set-hub <conversationId>`（同时生效于 `PreInvocation` 和 `PreToolUse`）。未绑定前，首次写受保护文件会触发弹窗确认（加 `--strict` 则直接拒绝）。

---

## 模式 A：子会话 / 业务专席收工上报

**免交接硬边界**：纯聊天、查资料、学习文章、讨论思路，且**未改动项目文件、未完成对外交付、未正式拍板方向**的窗口 → **一律不写回执**，聊完直接关闭。

仅当满足以下任一真实变更条件时触发：
- 阶段里程碑达成或关键产出落地（代码验收、文章定稿、版本发布等）；
- 新增/归档了项目目录或改变了项目定位（需同步 `PROJECTS_MAP.md`）；
- 做出重大方向调整或推翻旧判断（需记入 `memory/decisions.md`）；
- 出现新的硬截止日期或关键阻塞点。

**执行步骤（禁止在业务窗口直接修改 `<HUB_DIR>/FOCUS.md`，已配 `PreToolUse` 钩子时会被直接硬拦）：**
1. 先更新本项目自身的 `PROJECT.md`（优先刷新顶部 20 行状态机）；
2. 运行脚本写入 10 行以内轻量回执到 `<HUB_DIR>/handover/`：
   ```bash
   python "<SKILL_DIR>/scripts/handover_tool.py" --write \
     --hub-dir "<HUB_DIR>" \
     --project "<项目名或路径>" \
     --session "<会话ID或工具名>" \
     --done "<本轮实际完成的事（仅写已验证事实）>" \
     --files "<本轮改动的关键文件>" \
     --sync-hint "<建议总控更新哪份文档>" \
     --next-action "<该项目下一步唯一动作>"
   ```

---

## 模式 B：总管收口与跨会话兜底（在唯一总管窗口触发）

0. **总管会话专绑（防其他窗口误触发提醒或绕过写保护）**：
   新开总管会话接班时执行一次（写入 `handover/.hub_session.json`；如同时用多客户端，可在该文件 `extraHubIds` 数组补充额外受信任会话 ID）：
   ```bash
   python "<SKILL_DIR>/scripts/handover_tool.py" --hub-dir "<HUB_DIR>" --set-hub "<conversationId>"
   ```
1. **收集各专席动态**：
   - **主通道**：读取 `<HUB_DIR>/handover/` 下所有未处理的回执 `.md` 文件（跳过 `README.md`）。
   - **跨会话兜底**（漏写回执时）：扫描近期活跃会话的 `transcript.jsonl`：
     ```bash
     python "<SKILL_DIR>/scripts/handover_tool.py" --scan-transcripts --hours 24
     ```
2. **统一落盘（守住唯一事实源，不双写）**：
   - 阶段排位、硬截止日、跨项目待办变化 → 更新 `FOCUS.md`；
   - 新项目/目录或状态切换 → 更新 `PROJECTS_MAP.md`；
   - 重大拍板、推翻错判或跨项目踩坑红线 → 顶部倒序写入 `memory/decisions.md`。
3. **清空已处理回执并顺手静默体检**：
   ```bash
   python "<SKILL_DIR>/scripts/handover_tool.py" --hub-dir "<HUB_DIR>" --archive
   ```
   *(归档后会自动附带跑一次 0.1 秒精简版 `--audit`：全绿零输出不打扰，有超行/断链/过期日期/明文密钥等硬伤才立刻提醒；可用 `--no-audit` 关闭，或 `--delete` 直接删除回执。)*

---

## 模式 C：1 秒机械体检 + 瘦身核对（Dreaming 极简版，在总管窗口触发）

当用户说“体检一下总账”或“做一次周度瘦身核对”时执行。核心原则：**机械检查交给脚本 1 秒扫完，语义删改先呈报审查表，获本人确认后再落盘，严禁静默删改总账或 `memory/`。**

1. **先跑 1 秒零依赖机械体检（零 Token 消耗）**：
   ```bash
   python "<SKILL_DIR>/scripts/handover_tool.py" --hub-dir "<HUB_DIR>" --audit
   ```
   自动检查 6 类硬伤：`AGENTS.md` 行数与 Codex 32 KiB 累计字节、`CLAUDE.md` 桥接与屏蔽冲突、`FOCUS.md` 膨胀/残留 `[x]`/过期日期/超 7 天未更新、库内断链与裸 `[[双链]]` 歧义、明文 API Key 泄漏、`handover/` 堆积与超 30 天旧归档/僵尸规则。
2. **顶层瘦身（控 `FOCUS.md` 体积在 60–80 行以内）**：
   - 挑出已打勾 `- [x]` 且完成超过 **7 天** 的待办、已过期的带删除线 `~~...~~` 截止日，提议移出顶层；
   - 单个项目现状描述超过 3 行时，提议压回 1–2 句，细节留给子项目 `PROJECT.md`。
3. **口径校准（仅核对 `Active` 项目）**：
   - 对照 `PROJECTS_MAP.md` 中状态为 `Active` 的项目，核对各自核心入口文件与 `FOCUS.md` 是否一致，仅列出偏差项。
4. **高门槛提拔（防垃圾经验污染 `memory/`）**：
   - 回看过去 7 天 `handover/done/` 中的归档回执；
   - 仅在出现**重大方向拍板/推翻旧判断**或**跨两个以上项目的共性基建/排障规则**时提议沉淀；达不到门槛则直接写“本周无新增”。
5. **固定呈报格式（控制在一屏以内，等用户拍板后再改文件）**：
   - `0. 机械体检结果（--audit）`
   - `1. 建议瘦身/删除（Prune）`
   - `2. 发现口径冲突（Correct）`
   - `3. 建议提拔沉淀（Promote）`
   - `4. 旧回执清理`
   - 结尾请用户回复“全部同意”或指定条目编号，确认后再一次性落盘。

---

## 附：对话成果留存三问（解决“舍不得关窗 / 不知留什么”）

判断一段聊深了的对话值不值得沉淀落盘，**不要问“有没有用”，只问这 3 个硬问题**（一条都不中则直接关闭，底层日志仍有底账）：

1. **有没有变成下一步的具体载体？**（如修改了项目文件、定出文章大纲、敲定了新排期）
2. **有没有推翻以前的某个判断或踩出可复用的坑？**（只留 1–2 句结论，扔掉来回推导的过程）
3. **有没有后续写作或决策要直接引用的硬数据 / 外部对照？**（存成极简对照表或素材条）

**直接扔掉的三类内容**：来回确认的讨论过程、已经听懂的基础概念大段解释、“以后也许用得上”的泛泛灵感。

**关窗前偷懒口令**：
> “我准备关这个窗口了。按‘只留具体载体、核心结论、硬数据，扔掉过程和解释’的标准，帮我把这次对话提炼成不超过 10 行，并说明该存进哪个文件（如果没必要存就直接告诉我）。”
