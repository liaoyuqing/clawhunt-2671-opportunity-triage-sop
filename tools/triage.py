#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分诊判定引擎：把核实回答喂进来，按 sop/triage-table.json 的判据算出唯一结论 + 后续动作 + 告知话术。

用法：
    python tools/triage.py samples/case-matchable.json
    python tools/triage.py --all
输入 JSON 结构见 samples/*.json（全部为虚构数据）。
输出末行：VERDICT=<可直接匹配|需补充信息|不适合撮合>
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
TRIAGE = json.loads((ROOT / "sop" / "triage-table.json").read_text(encoding="utf-8"))
QUESTIONS = json.loads((ROOT / "sop" / "verify-questions.json").read_text(encoding="utf-8"))

QMAP = {q["id"]: q for q in QUESTIONS["questions"]}
BANDS = {b["band"]: b for b in TRIAGE["budget_bands"]}


def evaluate(case: dict) -> dict:
    answers = case.get("answers", {})
    channel = case.get("channel", "会员发布")
    hits = []
    misses = []
    for qid, ok in answers.items():
        if qid not in QMAP:
            raise ValueError(f"未知问题编号：{qid}")
        (hits if ok else misses).append(qid)

    missing_elements = sorted({QMAP[qid]["element"] for qid in misses})
    missing_detail = [
        {"question": qid, "element": QMAP[qid]["element"], "threshold": QMAP[qid]["threshold"]}
        for qid in misses
    ]

    # D6 禁入判定：真实性不成立 / 标的超范围 / 违规交付条件 / 补件逾期 / 已取消
    ban_reason = case.get("ban_reason")
    ban_code = case.get("ban_code")
    banned = False
    if ban_reason:
        banned = True
    if case.get("requesting_member_registered") is False:
        banned, ban_code, ban_reason = True, "a", "提出主体非在册会员（真实性不成立）"

    # D2 预算分档
    band = case.get("budget_band")
    band_rule = BANDS.get(band, {}).get("rule", "未落档")

    # D5 补件判定
    needs_info = bool(missing_elements) and not banned
    overdue = bool(case.get("supplement_overdue")) and not banned
    if overdue:
        banned, ban_code, ban_reason = True, "d", "距首次补件通知已满 2 个工作日仍无补件回执"

    if banned:
        conclusion = "不适合撮合"
    elif needs_info:
        conclusion = "需补充信息"
    else:
        conclusion = "可直接匹配"

    row = next(r for r in TRIAGE["rows"] if r["conclusion"] == conclusion)
    actions = list(row["actions"])
    message = row["message"]
    supplement = []
    if conclusion == "需补充信息":
        supplement = [
            {
                "what": f"补 {item['element']} 要素：问题 {item['question']}",
                "threshold": item["threshold"],
                "who": case.get("supplement_owner", "会员侧对接联系人"),
                "within": "2 个工作日内",
            }
            for item in missing_detail
        ]
        message = message.replace("补什么——请补充缺失要素对应的说明材料（清单已随本消息附上，逐条标注了缺失的核实问题编号）",
                                  "补什么——请补充：" + "；".join(s["what"] for s in supplement))
    if conclusion == "不适合撮合":
        message = message.replace("原因如下：本次需求在真实性、标的范围、交付条件、补件时效等方面未能满足平台的撮合准入要求。",
                                  f"原因如下：禁入情形 {ban_code} —— {ban_reason}。")

    return {
        "conclusion": conclusion,
        "criteria_id": row["criteria_id"],
        "channel": channel,
        "budget_band": band,
        "budget_rule": band_rule,
        "missing_elements": missing_elements,
        "supplement": supplement,
        "actions": actions,
        "message": message,
        "sla": row["sla"],
        "ban_code": ban_code,
        "ban_reason": ban_reason,
    }


def main() -> int:
    args = [a for a in sys.argv[1:]]
    if args and args[0] == "--all":
        sample_dir = ROOT / "samples"
        for path in sorted(sample_dir.glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            result = evaluate(case)
            print(f"--- {path.name} ---")
            print(f"CHANNEL={result['channel']} BAND={result['budget_band']} MISSING={','.join(result['missing_elements']) or '-'}")
            print(f"ACTIONS={len(result['actions'])} MESSAGE_LEN={len(result['message'])}")
            print(f"VERDICT={result['conclusion']}")
        print("TRIAGE_CASES=OK")
        return 0
    if not args:
        print("用法：python tools/triage.py <samples/case-*.json> 或 python tools/triage.py --all")
        return 2
    case = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    result = evaluate(case)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"VERDICT={result['conclusion']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
