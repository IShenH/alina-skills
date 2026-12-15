---
name: project-doc-bootstrap
description: >-
  为新项目或存量项目搭建四层极简文档体系（AGENTS.md、PROJECT.md/FOCUS.md、DIRECTORY_MAP.md/PROJECTS_MAP.md、docs/ 等），
  规范单一事实源、非目标边界、决策留痕与安全隔离。当用户提到“开启新项目”、“立项建库”、
  “初始化项目文档”、“重构项目文档”或“设计文档体系”时使用。
---

# 项目四层文档体系设计（Project Doc Bootstrap）

用最小维护成本建立“AI 每次接手秒懂、人类方便查进度、文档不左右打架”的项目骨架。

## 一、先选项目形态（不硬套单一模板）

动手前先判断项目属于哪一类，按需裁剪目录，不硬凑无用文件夹：
- **形态 A · 软件 / AI 产品型**：`AGENTS.md` + `PROJECT.md` + `DIRECTORY_MAP.md` + `docs/` + `core/`、`adapters/`、`prompts/`、`tests/`、`data/`。
- **形态 B · 实验收录 / 开源改造型**：`AGENTS.md` + `README.md`（门面索引）+ `projects/`（各自独立 git）+ `notes/` + `记录.md`。
- **形态 C · 总控枢纽 / 工作台型**：`AGENTS.md` + `FOCUS.md` / `ROADMAP.md` + `PROJECTS_MAP.md` + `docs/`（共用档案、基建账本、决策记录）+ 外部唯一事实源声明。

## 二、四层金字塔定位（单一事实源，禁止双写）

1. **L1 `AGENTS.md`（入口与宪法，≤ 45 行）**：
   * 只放：一句话定位 + 开工必读顺序 + 核心铁律 + 外部唯一事实源声明 + 文档路由表。
   * **禁止**在此重复写“当前阶段：Phase X”，动态进度只放在 L2，彻底避免两头修改不一致。
2. **L2 `PROJECT.md` / `FOCUS.md`（唯一动态总账）**：
   * 放：定位与切口、**非目标（本阶段明确不做）**、核心工作流、验证指标、阶段打勾进度、最后核对日期与下一步唯一动作。
3. **L3 地图与专题设计（`DIRECTORY_MAP.md` / `PROJECTS_MAP.md` + `docs/`）**：
   * 地图文件：规定文件归位规则与统一生命周期状态（`Active` / `Incubating` / `Ready` / `Frozen` / `Archived`）。
   * `docs/architecture.md`：端到端技术流、关键选型理由（不只罗列技术词）与刻意延后的边界。
   * `docs/decisions.md`（按需启用）：记“日期 ｜ 拍板决定 ｜ 推翻了什么错判/原因”，防止隔几周再走弯路。
4. **L4 资产、归档与隔离（`prompts/`、`archive/`、`data/`、`ops/`）**：
   * `prompts/` 与代码解耦；`archive/` 标明仅作参考；`.env`、`data/`、`ops/`、`.obsidian/` 与个人隐私资产必须进 `.gitignore`。

## 三、建架流程（新项目 vs 存量治理）

### 流程 A：新项目从零立项（开工前先对齐 5 件事）
1. **给谁用 & 痛点**（目标用户与切口）
2. **输入 → 处理 → 输出**（最小闭环）
3. **不可违背的红线与非目标**（隐私、成本、明确先不碰什么）
4. **外部依赖与外部唯一事实源**（模型/API、依赖的外部库或 Obsidian 路径）
5. **怎么算验证成功**（阶段 1 可观察的交付或付费/行为指标）

### 流程 B：存量项目重构（已有代码与文档的治理）
1. **盘点实况与漏登项**：扫出实际目录与文档差异，先对现实建账。
2. **处置过时旧档**：明确标记历史文档已废弃，防止后续 Agent 继续沿用过时信息。
3. **评估路径依赖再动目录**：先排查代码硬编码、`.venv`、IDE 历史会话与外部链接引用，不盲目搬迁物理目录。
4. **重整四层并验链**：用 [references/templates.md](./references/templates.md) 合并去重，核对全部路径链接存在。

## 四、事实口径、自检与推进同步

* **严格区分信息状态**：区分**已实测事实**（跑过测试/命令验证）、**判断**（选型理由）与**待确认假设**；代码写了不等于验收通过，不编造量化效果。
* **初始化 / 收工自检**（可运行 [scripts/check_docs_sync.py](./scripts/check_docs_sync.py) 自动检查）：
  1. 确认 `.gitignore` 覆盖 `.env`、`.env.*`、`data/`、`ops/`、`.obsidian/` 与本地隐私/大媒体目录。
  2. 逐条核验路由表与文档中的文件链接均真实存在。
  3. 确认各文档名词、阶段口径一致（无 L1 与 L2 打架）。
* **防遗漏自动化（按需启用）**：对于重点工程项目，可按 [templates.md](./references/templates.md) 第 6 节接入 `.agents/hooks.json` 的 `Stop` 钩子调用 `check_docs_sync.py --hook`——仅当业务/代码有改动而 L2 进度未更新（或出现死链）时自动提醒模型核对，避免无谓打断纯聊天。
* **推进期同步**：目录变动更新 L3 地图；方案或流程调整更新 `architecture.md` 与 L2；重大方向拍板或错判推翻写入 `docs/decisions.md`；阶段推进**只更新 L2**。
