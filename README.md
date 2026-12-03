# 商机撮合 SOP · 需求核实与分诊

SOP 编号 **SOP-MT-001** · 版本 1.0.0 · Stage i 蓝图与命名 · 模块：首批 SOP 草案

本仓库交付「商机撮合」SOP 的**第一段**：需求进入（会员发布 / 员工代录 / 活动现场）后，
由商机经理在 **1 个工作日**内完成**真实性、预算分档、时间窗口、决策人**四要素核实，
并给出**可直接匹配 / 需补充信息 / 不适合撮合**三种分诊结论之一，写明每种结论的后续动作与告知话术。

## 一、交付物索引

| 需求交付物 | 本仓库对应文件 | 说明 |
| --- | --- | --- |
| 步骤 JSON | `sop/steps.json` | 12 个步骤，每步含 id / name / owner / sla / inputs / outputs / next；受 `schemas/steps.schema.json` 约束 |
| 核实问题清单 | `sop/verify-questions.md` + `sop/verify-questions.json` | 12 问（硬性要求 ≥ 10），每问带 purpose 与判定阈值；Markdown 与机读版逐条对应 |
| 分诊判定表 | `sop/triage-table.md` + `sop/triage-table.json` | 3 行结论 × 5 列（结论 / 判据 / 后续动作 / 告知话术原文 / SLA） |

配套工程件：

| 路径 | 作用 |
| --- | --- |
| `schemas/steps.schema.json` | JSON Schema（draft 2020-12），用于校验 `sop/steps.json` |
| `tools/check_sop.py` | 机检脚本：39 条断言，覆盖 AC1/AC2/AC3 与需求细节 |
| `tools/triage.py` | 分诊判定引擎：把核实回答映射成唯一结论 + 动作 + 话术 |
| `tools/selftest_negative.py` | 反向对照：故意改坏 5 种产物，必须逐个变红后还原 |
| `tools/ac_states.py` | 生成 AC × 检查项 × 期望值 × 实测值 × 证据文件的机读清单 |
| `tools/run_checks.py` | 证据日志生成器：真实跑全部命令并落盘 `docs/checks/` |
| `tests/test_sop.py` | pytest 用例（11 条），断言与 `check_sop.py` 同一批事实 |
| `samples/case-*.json` | 4 个虚构样例，分别命中三种结论与补件逾期分支 |
| `docs/checks/*.log` | 9 份真实运行日志（含命令、退出码、末行） |

## 二、运行环境与依赖

- Python 3.11（本次实测版本 3.11.9）
- 依赖：`jsonschema==4.23.0`（校验步骤 JSON）、`pytest==8.3.4`（跑用例）
- 无需数据库、缓存、中间件或外网；全部用例与样例均为本地虚构数据
- 安装：

```bash
python -m pip install -r requirements.txt
```

## 三、运行方式与预期输出

以下命令均在仓库根目录执行，`python` 指本机解释器。

| 命令 | 预期末行 | 用途 |
| --- | --- | --- |
| `python tools/check_sop.py` | `RESULT=PASS` | 机检全部断言（39 条），失败时逐条打印 FAIL 项与实测值 |
| `python -m pytest` | `============ 11 passed in ... ============` | 跑 pytest 用例集 |
| `python tools/selftest_negative.py` | `SELFTEST=PASS` | 反向对照：5 个破坏场景必须全部变红，还原后复跑必须为绿 |
| `python tools/triage.py --all` | `TRIAGE_CASES=OK` | 跑全部虚构样例，打印每例结论 |
| `python tools/triage.py samples/case-needs-info.json` | `VERDICT=需补充信息` | 单例演示，输出完整 JSON（结论 / 动作 / 话术 / 补件清单） |
| `python tools/ac_states.py` | `RESULT=PASS` | 生成 AC 状态清单 `docs/checks/ac-states.log` |
| `python tools/run_checks.py` | `RUN_CHECKS=PASS` | 一次性重跑以上全部命令并覆盖 `docs/checks/` 下的日志 |

日志格式固定为：

```
COMMAND=<python> tools/check_sop.py
CWD=<repo>
EXIT_CODE=0
EXPECTED_SUMMARY=RESULT=PASS
LAST_LINE=RESULT=PASS
------------------------------------------------------------------------
（下面是该命令的真实 stdout/stderr）
```

## 四、SOP 要点速览

### 4.1 需求进入与核实时限

三个进入渠道：**会员发布**（会员小程序需求发布单）、**员工代录**（招商业务员代录工单）、**活动现场**（活动执行专员现场登记表）。
需求登记后即开始计时，**核实时限 1 个工作日**（工作日 09:30–18:00，跨日顺延到下一个工作日）。

### 4.2 核实四要素与问项分布

| 要素 | 问项 | 完成条件 |
| --- | --- | --- |
| 真实性 | Q01–Q04 | 授权主体与标的可识别；员工代录 / 活动现场渠道另需原始凭证；排除重复需求 |
| 预算分档 | Q05–Q07 | 金额区间、税口径、支付节点齐全，落 A/B/C 之一档 |
| 时间窗口 | Q08–Q09 | 期望起始日 + 最晚硬性截止日 + 逾期处理策略 |
| 决策人 | Q10–Q12 | 唯一决策人、可授权角色、授权凭证形式 |

每问都带**判定阈值**，阈值未达成的要素直接推进「需补充信息」并写入补件清单。

### 4.3 分诊结论（恰好 3 种）

- **可直接匹配**（D1∧D2∧D3∧D4）：进入撮合，4 条后续动作 + 告知话术原文。
- **需补充信息**（D5）：补件清单必须写明**补什么 / 谁补 / 多久内补**（2 个工作日），4 条后续动作 + 告知话术原文。
- **不适合撮合**（D6 a–e）：禁入情形落库、释放资源、提供替代方向，4 条后续动作 + 告知话术原文。

判定优先级：**不适合撮合 > 需补充信息 > 可直接匹配**。

### 4.4 超时升级规则

1. 超时 1 个工作日未产出结论 → 升级**商机组主管**。
2. 再超 1 个工作日 → 升级**平台运营负责人**，自动降级为「需补充信息」并向会员发补件通知，工作台置为「运营负责人挂起」，由运营负责人在 1 个工作日内给出处理意见。
3. 兜底：核实超时的工单一律**不得默认为「可直接匹配」**，系统自动写入临时结论「需补充信息」，等待人工确认后改写。

## 五、测试与证据

| 证据文件 | 内容 | 末行 |
| --- | --- | --- |
| `docs/checks/check-sop.log` | 39 条机检断言逐条结果 | `RESULT=PASS` |
| `docs/checks/pytest.log` | pytest 用例集输出 | `11 passed` |
| `docs/checks/selftest-negative.log` | 5 个破坏场景 + 还原复跑 | `SELFTEST=PASS` |
| `docs/checks/triage-samples.log` | 4 个样例的结论 | `TRIAGE_CASES=OK` |
| `docs/checks/triage-matchable.log` | 可直接匹配样例 | `VERDICT=可直接匹配` |
| `docs/checks/triage-needs-info.log` | 需补充信息样例（含补件清单） | `VERDICT=需补充信息` |
| `docs/checks/triage-not-suitable.log` | 不适合撮合样例 | `VERDICT=不适合撮合` |
| `docs/checks/triage-supplement-overdue.log` | 补件逾期样例 | `VERDICT=不适合撮合` |
| `docs/checks/ac-states.log` | AC × 检查项 × 期望值 × 实测值 × 证据文件 × 结果（23 行） | `RESULT=PASS` |

反向对照说明：`tools/selftest_negative.py` 在临时副本上分别做 5 种破坏——问题删到 9 条、结论自创第四种、
「需补充信息」话术被清空、时限与升级路径改成模糊表述、步骤缺少必填字段——每次都必须让 `check_sop.py` 退出码变 1
且末行变为 `RESULT=FAIL`，5 个场景全过后再复跑原始产物确认恢复 `RESULT=PASS`。这证明检查不是空跑。

## 六、对接点与实现说明（接真实系统时的替换点）

本单需求声明**无依赖**，交付物为文档 + 机读 JSON + 机检，因此：

1. **商机流转工作台**：`sop/steps.json` 中 S01/S03/S09/S11 提到的「工作台置为某状态」，本仓库以接口桩（mock）表达，
   对接点为「商机登记单」与「分诊结论回写」两个写接口；工单号与字段映射见 `sop/steps.json` 的 `scope` 与各步 `inputs`/`outputs`。
2. **会员数据中台 / CRM**：真实性核实用到的「在册会员主体」「历史需求台账」「历史额度区间」为只读查询，
   对接点是 3 个只读查询接口；字段口径已在 `sop/verify-questions.md` 的判定阈值中写死，接真实系统时按该口径映射即可。
3. **知识库与 SOP 工作台**：本 SOP 自身作为知识条目入库，条目标识 = `sop_id`（SOP-MT-001）+ `version`。
4. **金额单位**：全链路金额以「分」存整数；分档阈值为年化预算 50000 分 / 10000 分（对应 5 万元 / 1 万元）。
5. **配置与密钥**：本仓库不含任何配置项与密钥，运行参数全部为命令行参数，无 .env 实体文件（只有 `.gitignore` 兜底）。

## 七、数据与合规

- 全部样例数据均为**虚构**：会员编号、需求内容、角色名称、金额区间均为示例值，不含任何真实企业名、客户名称或个人信息。
- 告知话术只使用角色称谓（「会员侧对接联系人」「决策人」），不写具体人名与联系方式格式。
- 不含向境外发送数据的第三方 SDK；脚本不发起任何网络请求。

## 八、许可证

内部交付物，供客户方验收与集成使用。
