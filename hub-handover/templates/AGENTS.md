# AGENTS.md — 个人多 Agent 总控中心（示例骨架）

> 只放入口导航、核心铁律与两跳路由，严控在 **180 行 / 8 KB 以内**（Codex 向上累计读取 `AGENTS.md` 默认上限 32 KiB，超限会静默截断后续文件）。
> 动态排位看 [FOCUS.md](FOCUS.md)，全盘项目目录看 [PROJECTS_MAP.md](PROJECTS_MAP.md)。

## 开工必读顺序（两跳直达）

1. 读本文件，明确边界、红线与模块隔离规则。
2. 读 `FOCUS.md`，掌握当前主线排位、硬截止日与暂缓清单。
3. 进入具体项目前，按 `PROJECTS_MAP.md` 中的相对路径直接跳到对应子项目的 `AGENTS.md` / `PROJECT.md`。

## 核心铁律

1. **禁止脑补与替用户拍板**：个人背景、关键事实、项目取舍以用户最新确认事实为准（见 `memory/profile.md`）。
2. **高风险与外部动作先确认**：对外发布、删除文件、推远端仓库、修改不相关子项目，必须先说明影响并获确认。
3. **单一事实源，不双写**：全局排位只写 `FOCUS.md`，单项目细节留各项目自己的 `PROJECT.md`（参考 `docs/project-template.md` 顶部 20 行状态机），日常琐事留日记软件。
4. **专席不直接改总账**：业务窗口完成真实文件改动或交付后，往 `handover/` 写入 ≤10 行回执，由唯一总管窗口统一合入 `FOCUS.md`；纯聊天/查资料窗口免交接。建议同时启用 `PreToolUse` 写保护钩子（`--guard-hook`）硬拦截非总管写入。
5. **用确定性体检替代理想化自律**：总管归档回执时顺手跑 `handover_tool.py --audit`（1 秒机械体检），并定期把 `FOCUS.md` 压在 60–80 行以内。

## 显式模块隔离（防指令打架）

- **内容创作 / 写作任务**：只加载内容库与写作风格规则，**不要加载**代码工程规范或排障清单。
- **代码开发 / 架构排障任务**：只加载目标代码仓的工程规范，**不要加载**对外写作口语或营销表达规则。
- **路径写法约定**：所有给 AI 看的路由表一律使用显式相对路径（如 `memory/decisions.md`），**不使用裸 `[[双链]]`**，避免 CLI Agent 全局猜路径或读错重名归档稿。

## 文档路由

| 文档 | 用途 |
| :--- | :--- |
| [FOCUS.md](FOCUS.md) | 唯一动态状态总账：当前排位、硬截止日、暂缓清单与跨项目待办 |
| [PROJECTS_MAP.md](PROJECTS_MAP.md) | 外部所有代码仓、内容库与工具目录索引 |
| [memory/profile.md](memory/profile.md) | 个人长期记忆：身份背景、能力边界、生活约束与偏好习惯（按需加载） |
| [memory/decisions.md](memory/decisions.md) | 重大方向拍板、推翻记录与跨场景避坑红线（顶部置顶常驻红线 + 倒序写入） |
| [memory/people.md](memory/people.md) | 重要人际关系背景与相处边界（真实使用时建议加入 `.gitignore`） |
| [docs/project-template.md](docs/project-template.md) | 长线子项目文档模板（顶部前 20 行状态机规范） |
| [handover/README.md](handover/README.md) | 跨窗口轻量交接回执规范 |
