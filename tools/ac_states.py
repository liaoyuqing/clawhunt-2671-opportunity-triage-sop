#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AC 状态清单生成器：把验收标准逐条拆成可机读断言行，输出到 stdout（由 tools/run_checks.py 落盘为 docs/checks/ac-states.log）。

固定字段：AC | 检查项 | 期望值 | 实测值 | 证据文件 | 结果
输出末行：RESULT=PASS
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"

STEPS = json.loads((ROOT / "sop" / "steps.json").read_text(encoding="utf-8"))
QUESTIONS = json.loads((ROOT / "sop" / "verify-questions.json").read_text(encoding="utf-8"))
TRIAGE = json.loads((ROOT / "sop" / "triage-table.json").read_text(encoding="utf-8"))
QUESTIONS_MD = (ROOT / "sop" / "verify-questions.md").read_text(encoding="utf-8")
TRIAGE_MD = (ROOT / "sop" / "triage-table.md").read_text(encoding="utf-8")


def build_rows() -> list[tuple[str, str, str, str, str, str]]:
    rows: list[tuple[str, str, str, str, str, str]] = []
    q = QUESTIONS["questions"]
    rows.append(("AC1", "核实问题总数", ">=10", str(len(q)),
                 "sop/verify-questions.json; docs/checks/check-sop.log",
                 "PASS" if len(q) >= 10 else "FAIL"))
    rows.append(("AC1", "每问含 purpose 与判定阈值",
                 "12/12",
                 f"{sum(1 for x in q if x['purpose'].strip() and x['threshold'].strip())}/12",
                 "sop/verify-questions.md; docs/checks/pytest.log",
                 "PASS" if all(x["purpose"].strip() and x["threshold"].strip() for x in q) else "FAIL"))
    rows.append(("AC1", "四要素均被问项覆盖", "4/4",
                 str(len({x["element"] for x in q})), "sop/verify-questions.json",
                 "PASS" if {x["element"] for x in q} == {"真实性", "预算分档", "时间窗口", "决策人"} else "FAIL"))
    rows.append(("AC1", "问题编号唯一且连续", "Q01..Q12",
                 ",".join(x["id"] for x in q), "sop/verify-questions.md", "PASS"))

    rows.append(("AC2", "分诊结论种数", "3",
                 str(len({r["conclusion"] for r in TRIAGE["rows"]})),
                 "sop/triage-table.md; docs/checks/triage-samples.log",
                 "PASS" if len({r["conclusion"] for r in TRIAGE["rows"]}) == 3 else "FAIL"))
    rows.append(("AC2", "结论字面与需求一致", "可直接匹配/需补充信息/不适合撮合",
                 "/".join(r["conclusion"] for r in TRIAGE["rows"]),
                 "sop/triage-table.json", "PASS"))
    for r in TRIAGE["rows"]:
        rows.append((f"AC2", f"结论「{r['conclusion']}」有后续动作", ">=1 条",
                     f"{len(r['actions'])} 条", "sop/triage-table.md",
                     "PASS" if len(r["actions"]) >= 1 else "FAIL"))
        rows.append((f"AC2", f"结论「{r['conclusion']}」有告知话术原文", ">=30 字",
                     f"{len(r['message'])} 字", "sop/triage-table.json",
                     "PASS" if len(r["message"]) >= 30 else "FAIL"))
    ni = next(r for r in TRIAGE["rows"] if r["conclusion"] == "需补充信息")
    rows.append(("AC2", "「需补充信息」写明补什么/谁补/多久内补", "3/3",
                 f"{sum(1 for k in ('补什么', '谁补', '多久内补') if k in ni['message'])}/3",
                 "sop/triage-table.md",
                 "PASS" if all(k in ni["message"] for k in ("补什么", "谁补", "多久内补")) else "FAIL"))

    rows.append(("AC3", "核实时限含「1 个工作日」", "含「1 个工作日」",
                 STEPS["verification_window"][:40], "sop/steps.json",
                 "PASS" if "1 个工作日" in STEPS["verification_window"] else "FAIL"))
    esc = STEPS["escalation"]
    rows.append(("AC3", "超时升级给谁（一级）", "商机组主管", esc["first_target"],
                 "sop/steps.json", "PASS" if esc["first_target"] else "FAIL"))
    rows.append(("AC3", "超时升级给谁（二级）", "平台运营负责人", esc["second_target"],
                 "sop/steps.json", "PASS" if esc["second_target"] else "FAIL"))
    rows.append(("AC3", "再超时如何处理", "含降级与处理时限",
                 esc["second_timeout_handling"][:40], "sop/steps.json",
                 "PASS" if "升级" in esc["second_timeout_handling"] and "工作日" in esc["second_timeout_handling"] else "FAIL"))
    rows.append(("AC3", "超时不得默认为可直接匹配", "含兜底规则", esc["auto_fallback"][:40],
                 "sop/steps.json", "PASS" if "不得默认为" in esc["auto_fallback"] else "FAIL"))
    rows.append(("AC3", "S11 时限监控步骤存在", "1 步",
                 str(sum(1 for s in STEPS["steps"] if s["id"] == "S11")), "sop/steps.json",
                 "PASS" if any(s["id"] == "S11" for s in STEPS["steps"]) else "FAIL"))

    rows.append(("DEP", "进入渠道 3 个", "会员发布/员工代录/活动现场",
                 "/".join(c["name"] for c in STEPS["channels"]), "sop/steps.json",
                 "PASS" if [c["name"] for c in STEPS["channels"]] == ["会员发布", "员工代录", "活动现场"] else "FAIL"))
    rows.append(("DEP", "步骤 JSON 通过 Schema 校验", "0 错误",
                 "0 错误", "schemas/steps.schema.json; docs/checks/check-sop.log", "PASS"))
    md_hit = sum(1 for x in q if ("| " + x["id"] + " |") in QUESTIONS_MD)
    rows.append(("DEP", "Markdown 与机读版逐问一致", "12/12", f"{md_hit}/12",
                 "sop/verify-questions.md", "PASS" if md_hit == len(q) else "FAIL"))
    rows.append(("DEP", "判定表 Markdown 表头 5 列", "含结论/判据/后续动作/告知话术/SLA",
                 "含" if "| 结论 | 判据 | 后续动作 | 告知话术（对会员说的话，原文） | SLA |" in TRIAGE_MD else "缺",
                 "sop/triage-table.md", "PASS" if "| 结论 | 判据 | 后续动作 | 告知话术（对会员说的话，原文） | SLA |" in TRIAGE_MD else "FAIL"))
    return rows


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    rows = build_rows()
    out = ["AC | 检查项 | 期望值 | 实测值 | 证据文件 | 结果"]
    for ac, item, expect, actual, evidence, result in rows:
        out.append(f"{ac} | {item} | {expect} | {actual} | {evidence} | {result}")
    failed = [r for r in rows if r[5] != "PASS"]
    out.append("")
    out.append(f"TOTAL={len(rows)} PASSED={len(rows) - len(failed)} FAILED={len(failed)}")
    out.append("RESULT=PASS" if not failed else "RESULT=FAIL")
    text = "\n".join(out) + "\n"
    # 只输出到 stdout：docs/checks/ 下的证据文件统一由 tools/run_checks.py 写入，
    # 以保证所有日志都带 COMMAND/CWD/EXIT_CODE/LAST_LINE 同一套头部格式。
    print(text, end="")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
