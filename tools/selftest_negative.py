#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反向对照：故意把 SOP 产物改坏，证明 tools/check_sop.py 会变红；随后还原并确认恢复全绿。

每个用例在临时副本上做一次破坏性改写，再调用 check_sop.py --root <副本>，
断言退出码为 1 且末行含 RESULT=FAIL；4 个用例全部走完后校验原始产物仍然 PASS。

用法：python tools/selftest_negative.py
输出末行：SELFTEST=PASS
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "tools" / "check_sop.py"


def run_checker(root: Path) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True,
        env=env,
    )
    out = proc.stdout.decode("utf-8", errors="replace")
    err = proc.stderr.decode("utf-8", errors="replace")
    return proc.returncode, out + err


def make_copy(tmp: Path, index: int) -> Path:
    dst = tmp / f"case{index}" / "repo"
    shutil.copytree(
        ROOT,
        dst,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "docs", "tests"),
    )
    return dst


def case_drop_questions(root: Path) -> str:
    p = root / "sop" / "verify-questions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["questions"] = data["questions"][:9]
    data["question_count"] = 9
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "核实问题删到 9 条（低于 10 条硬性下限）"


def case_add_fourth_conclusion(root: Path) -> str:
    p = root / "sop" / "triage-table.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    extra = json.loads(json.dumps(data["rows"][0], ensure_ascii=False))
    extra["conclusion"] = "转人工判断"
    data["rows"].append(extra)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "分诊结论自创第四种「转人工判断」"


def case_blank_message(root: Path) -> str:
    p = root / "sop" / "triage-table.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    for row in data["rows"]:
        if row["conclusion"] == "需补充信息":
            row["message"] = "好的。"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "「需补充信息」告知话术被清空（且丢掉补什么/谁补/多久内补）"


def case_break_sla(root: Path) -> str:
    p = root / "sop" / "steps.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["verification_window"] = "尽快完成"
    data["escalation"]["second_timeout_handling"] = "再超时就再等等"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "核实时限去掉「1 个工作日」且升级路径写成模糊表述"


def case_break_schema(root: Path) -> str:
    p = root / "sop" / "steps.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    del data["steps"][0]["sla"]
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "步骤 S01 缺少必填字段 sla（Schema 校验应报错）"


CASES = [
    case_drop_questions,
    case_add_fourth_conclusion,
    case_blank_message,
    case_break_sla,
    case_break_schema,
]


def main() -> int:
    baseline_code, baseline_out = run_checker(ROOT)
    if baseline_code != 0:
        print("基线产物未通过机检，反向对照无意义")
        print(baseline_out)
        print("SELFTEST=FAIL")
        return 1
    print("[PASS] 基线产物机检通过（退出码 0，RESULT=PASS）")

    failures = 0
    with tempfile.TemporaryDirectory(prefix="sop-negative-") as tmpdir:
        tmp = Path(tmpdir)
        for index, case in enumerate(CASES):
            root = make_copy(tmp, index)
            desc = case(root)
            code, out = run_checker(root)
            tail = out.strip().splitlines()[-1] if out.strip() else ""
            ok = code == 1 and "RESULT=FAIL" in out
            print(f"[{'PASS' if ok else 'FAIL'}] 破坏场景：{desc} -> 退出码 {code}，末行 {tail}")
            if not ok:
                failures += 1

    code, out = run_checker(ROOT)
    restored = code == 0 and "RESULT=PASS" in out
    print(f"[{'PASS' if restored else 'FAIL'}] 还原后原始产物复跑机检 -> 退出码 {code}")
    if not restored:
        failures += 1

    print(f"NEGATIVE_CASES={len(CASES)} FAILED={failures}")
    print("SELFTEST=PASS" if failures == 0 else "SELFTEST=FAIL")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
