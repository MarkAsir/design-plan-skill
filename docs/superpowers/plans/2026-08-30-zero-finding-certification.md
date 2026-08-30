# 零发现盲审后的闭环认证实施计划

> **供智能体执行：** 按任务顺序修改并在每个任务后验证。不得扩大到认证语义之外的重构。

**目标：** 为最终盲审零新增门禁问题且快照未变化的场景增加证据复用型快速闭环认证，同时保留必要的升级深审与 `READY` 门禁。

**架构：** 认证仍是必经阶段。认证首先判断已冻结的盲审综合能否复用；能复用时只核对闭集台账与证据，不能复用时执行原有全工件深度认证。

**技术栈：** Markdown、Codex skill 指令、Git 差异校验。

**设计说明：** `docs/plans/2026-08-30-zero-finding-certification-design.md`

## 全局约束

- 不新增配置文件、运行状态文件或认证结果类型。
- 不允许整改者认证自己的修改。
- 不削弱最终盲审、快照绑定、validator 证据或 `READY` 条件。
- 所有落盘文档使用中文；现有英文 skill 指令和英文 README 保持英文。

---

### 任务 1：修改闭环认证主契约

**文件：**

- 修改：`design-plan-convergence-loop/SKILL.md`

- [x] 将认证定义改为必经的 closed-world certification。
- [x] 增加同快照、零新增门禁问题、完整盲审综合的证据复用条件。
- [x] 明确快速认证的必查闭集和全工件深审升级条件。
- [x] 保留三个结果类型和 `COVERAGE_ESCAPE` 处理。
- [x] 更新 `READY` 条件，使两种认证证据基础都可签发门禁。

### 任务 2：同步编排、状态和预算

**文件：**

- 修改：`design-plan-convergence-loop/references/orchestration-and-state.md`
- 修改：`design-plan-convergence-loop/references/runtime-budget-and-cleanup.md`

- [x] 明确独立性针对整改者，盲审结论冻结后只读审计者可切换为 certifier。
- [x] 更新审计节奏和认证生命周期。
- [x] 在现有 ledger 中记录认证证据基础和盲审检查点摘要。
- [x] 区分快速认证和全工件深度认证的预算依据。

### 任务 3：同步调用方和公开说明

**文件：**

- 修改：`design-plan-convergence/SKILL.md`
- 修改：`design-plan-convergence/references/evidence-isolation-snapshots.md`
- 修改：`README_CN.md`
- 修改：`README.md`

- [x] 将无条件全工件认证表述改为必经闭环认证加条件升级。
- [x] 保留一次最终盲审代次规则和根保持整改不重启盲审规则。
- [x] 同步中英文流程摘要。

### 任务 4：验证

**文件：**

- 验证：全部已修改文件

- [x] 对三个 skill 目录运行 `quick_validate.py`。
- [x] 扫描与 unconditional whole-artifact certification 冲突的残留表述。
- [x] 运行 `git diff --check`。
- [x] 检查 `git diff` 和 `git status --short`，确认只有授权文件发生变化。
