# 项目核心文档模板

按选定的项目形态替换 `{{占位符}}`，删掉不适用的条目，保持克制与简洁。

---

## 1. L1 `AGENTS.md` 模板（建议 ≤ 45 行）

```markdown
# AGENTS.md — 项目入口

> 只做指路与守则，细节与进度看对应文档。开工前先读本文件，再按需读 1 份专题文档。

## 项目是什么

`{{项目路径}}` = 面向 **{{目标用户}}** 的 {{一句话定位}}。
输入 **{{核心输入}}**，输出 **{{核心产物}}**。
- **外部唯一事实源（如有）**：{{例如：Obsidian 某目录 / 暂无}}

## 核心铁律

1. **与个人总控协同（按需启用自动轻量交接）**：
   - 本项目进度只写在本项目 `PROJECT.md` / `README.md`，**严禁直接修改 `<HUB_DIR>/FOCUS.md`**。
   - 当完成阶段里程碑、产出关键成品/工作流、做出方向拍板或出现阻塞时，配合 `hub-handover` 技能执行 `handover_tool.py --write` 写入 ≤10 行回执到 `<HUB_DIR>/handover/`（日常微调无需上报）。
2. **{{业务/验证优先原则}}**：{{例如：先跑通核心验证，暂不做复杂后台}}；付费 API、批渲染与对外发布前先报成本/影响并获确认。
3. **{{事实与非目标约束}}**：严格区分已实测事实与待确认假设；代码写了不等于验收通过。
4. **隐私、大媒体与凭据隔离**：密钥放 `.env`；本地运行数据（`data/`）、大体积音视频与中间渲染缓存必须入 `.gitignore`，严禁入库。
5. **根目录保持整洁（增量归位，存量先查后动）**：根目录仅保留必要入口与配置文件；新产出脚本、素材与文档一律按 `DIRECTORY_MAP.md` 归入对应子目录；历史遗留文件在未排查硬编码路径前禁止擅自搬移。
6. **不双写进度 & 同步留痕**：动态阶段与下一步只写在 L2（`PROJECT.md` / `FOCUS.md`）；目录变动更新地图，重大拍板写入 `docs/decisions.md`。

## 文档与任务路由

| 文档 | 用途 |
| :--- | :--- |
| [PROJECT.md](PROJECT.md) | **唯一进度源**：产品定位、非目标、验证指标与阶段进度 |
| [DIRECTORY_MAP.md](DIRECTORY_MAP.md) | 目录结构与文件归位规则 |
| [docs/architecture.md](docs/architecture.md) | 端到端技术架构与关键选型理由 |
| [docs/decisions.md](docs/decisions.md) | 重大拍板与错判推翻记录（按需启用） |
```

---

## 2. L2 `PROJECT.md` 模板（软件 / AI 产品型唯一动态总账）

````markdown
# PROJECT.md — {{项目名称}}

> **项目目录**：`{{项目路径}}` ｜ **交付入口**：{{入口形式}} ｜ **最后核对**：YYYY-MM-DD

---

## 一、定位与边界
* **目标用户**：{{谁在用}}
* **核心痛点**：{{不绕弯子的痛点}}
* **切口 / 差异化**：{{为什么是你而不是通用工具}}
* **非目标（本阶段明确不做）**：{{例如：暂不做多租户、暂不自研硬件，防范围膨胀}}

## 二、核心工作流

```text
[输入] ──▶ [入口层 adapters/] ──▶ [核心流水线 core/] ──▶ [最终交付]
```

## 三、核心产物与验证指标
* **核心产物**：{{产物 1}}、{{产物 2}}
* **验证指标**：{{可观察的行为、留存或付费指标；未测前标“待验证”}}

## 四、阶段路线图与当前进度（唯一进度源）
* **下一步唯一动作**：{{一句话写明现在立刻该做哪一步}}
* 🟡 **Phase 0（当前）**：立项建库、文档体系与方案对齐。
* ⬜ **Phase 1（待启动）**：本地核心流水线跑通 + 样板实测。
* ⬜ **Phase 2（待启动）**：小范围真实用户内测。
* ⬜ **Phase 3（待启动）**：依据实测反馈做商业化/扩展决策。
````

---

## 3. L3 `DIRECTORY_MAP.md` 与 `docs/` 模板

### A. `DIRECTORY_MAP.md`（软件型参考结构）
````markdown
# DIRECTORY_MAP.md — 项目目录地图

> 新增脚本、Prompt、配置或测试数据前先对照本图，保持根目录整洁。

```text
{{项目名}}/
├── AGENTS.md                   # L1 入口、铁律与路由（不写动态进度）
├── PROJECT.md                  # L2 定位、非目标与唯一阶段进度
├── DIRECTORY_MAP.md            # L3 目录结构与文件归位规则
├── .env.example                # 环境变量模板
├── .gitignore                  # 忽略 .env、data/、缓存与隐私配置
│
├── docs/
│   ├── architecture.md         # 端到端技术架构与选型理由
│   └── decisions.md            # 重大拍板与错判推翻记录（按需）
│
├── archive/                    # 历史参考资料（明确不参与运行）
├── prompts/                    # Prompt 模板（与代码解耦）
├── core/                       # 核心业务逻辑（与外部入口解耦）
├── adapters/                   # 外部交互入口适配器（IM / Web / CLI）
├── tests/                      # 测试脚本与脱敏夹具
└── data/                       # 本地运行与隐私数据（⚠️ 全部 gitignore）
```
````

### B. `docs/architecture.md`
````markdown
# ARCHITECTURE.md — 技术架构与选型

## 一、编排选型与原因
* {{写清楚“为什么选 A 不选 B”，不罗列纯名词栈}}

## 二、端到端数据流
```text
Step 0 → Step 1 → Step 2 → ...
```

## 三、关键模块与防错护栏
* {{外部 API / 存储接入边界与异常处理}}

## 四、刻意延后（MVP 暂不做）
* {{防止过度设计的延后清单}}
````

### C. `docs/decisions.md`（按需启用，重大转向或踩坑后记录）
```markdown
# DECISIONS.md — 重大拍板与推翻记录

> 不只记结论，重点写清楚“为什么这么定、推翻了什么错判”，防止再走回头路。

## YYYY-MM-DD｜{{决策主题}}
1. **{{拍板结论}}**
   - **推翻的错判 / 背景**：{{当时以为 X，后来实测发现 Y}}
   - **决定与边界**：{{新方案及替代成本}}
```

---

## 4. 非软件项目轻量变体骨架（按需选用，不强凑目录）

### 变体 B：实验收录 / 开源改造型（如实验场仓库）
- `AGENTS.md`：收录规则（先讲方案再动手、每个子项目独立 git、二进制不入库）。
- `README.md`：当前收录索引表 + 常用命令。
- `projects/<名>/` & `playground/<名>/`：各自独立 git（在根 `.gitignore` 忽略），自建子项目内部留 `README.md`（怎么用）+ `记录.md`（为什么改、走过什么弯路）。
- `notes/<名>.md`：单文件调研笔记；`scripts/`：跨项目通用脚本。

### 变体 C：个人总控枢纽 / 内容工作台型（如个人 Hub）
- `AGENTS.md`：边界声明 + 开工必读顺序 + 操作红线 + 路由表。
- `FOCUS.md`：唯一动态总账（当前主线排位、冻结池、硬截止日、跨项目待办；不与外部日记/日历双写）。
- `PROJECTS_MAP.md`：自身目录规范 + 跨盘全量项目清单（统一使用 `Active` / `Incubating` / `Ready` / `Frozen` / `Archived` 状态）。
- `AGENTS_COORDINATION.md`：信息流闭环与多 Agent 协同边界（明确何时用重型 `tasks/`，何时轻量记录）。
- `docs/`：`profile.md`（脱敏真实背景与约束）、`infra.md`（云/代理/本地基建基线）、`decisions.md`（方向拍板与错判留痕）。

---

## 5. `.gitignore` 最小安全基线

```gitignore
.env
.env.*
!.env.example
data/
ops/
.obsidian/
__pycache__/
*.py[cod]
.pytest_cache/
.venv/
venv/
*.log
```

---

## 6. `.agents/hooks.json` 进度同步守卫（按需复制到重点项目）

用于 Antigravity `Stop` 钩子：仅在代码/业务文件有改动而 L2 进度（`PROJECT.md` / `FOCUS.md`）未更新，或出现死链时提示模型自查（含 `continuationActive` 防死循环保护）。

```json
{
  "doc-sync-guard": {
    "Stop": [
      {
        "type": "command",
        "command": "python \"<SKILL_DIR>/scripts/check_docs_sync.py\" --hook",
        "timeout": 10
      }
    ]
  }
}
```
*(若想项目完全自包含，也可把 `check_docs_sync.py` 复制到项目 `scripts/` 下，命令改用 `python ../scripts/check_docs_sync.py --hook`。)*
