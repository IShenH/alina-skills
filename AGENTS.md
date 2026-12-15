# AGENTS.md — alina-skills 仓库维护规范

> 本仓库存放面向个人开发者与超级个体的轻量 Agent Skills 合集。

## 核心设计原则

1. **纯 Markdown + 零外部依赖脚本**：优先使用纯文本规则与 Python 标准库脚本，不引入重型运行框架或外部数据库。
2. **渐进式披露**：`SKILL.md` 保持精简，长篇细则、示范模板与参考案例尽量拆入 `references/` 或 `templates/` 按需读取。
3. **绝对脱敏**：禁止提交本机私人绝对路径（如 `C:\Users\<username>`）、真实 IP、API Key、私人业务数据或 `.bak` 备份文件。

## 新增或修改 Skill 必做清单

1. 确保每个 skill 目录下包含格式完整的 `SKILL.md`（顶部 YAML frontmatter 必须含 `name` 与 `description`）。
2. 若新增或删除 skill，同步更新：
   - `.claude-plugin/marketplace.json` 中的 `skills` 列表；
   - 根目录 `README.md` 中的技能一览表。
3. 提交前运行一次格式与脱敏校验：
   ```bash
   python tests/validate_skills.py
   ```
