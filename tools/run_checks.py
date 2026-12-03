#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""证据日志生成器：真实执行各检查命令，把 stdout/stderr、命令、退出码、末行写入 docs/checks/*.log。

日志内容全部来自 subprocess 的真实运行输出，不做任何手工编辑；仅做三类保证可复现的中性化：
1) 绝对路径、用户名替换为 <repo> / <python> / <home>；
2) 工作目录名替换为 <repo>（否则在任意 clone 目录下重跑都会产生无意义的差异）；
3) pytest 的耗时数字替换为 <elapsed>（耗时不构成结论，且每次必然不同）。
这样同一份代码在任何目录、任何机器上重跑本脚本，docs/checks/*.log 的字节内容一致，
git status 保持干净，证据日志才能作为可复核的交付物。

用法：python tools/run_checks.py
输出末行：RUN_CHECKS=PASS
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"
PY = sys.executable


def neutralize(text: str) -> str:
    text = text.replace(str(ROOT), "<repo>")
    text = text.replace(ROOT.as_posix(), "<repo>")
    text = text.replace(PY, "<python>")
    text = re.sub(r"[A-Za-z]:\\Users\\[^\\\s]+", "<home>", text)
    text = re.sub(r"[A-Za-z]:/Users/[^/\s]+", "<home>", text)
    text = re.sub(r"/home/[A-Za-z0-9._-]+", "<home>", text)
    text = text.replace("\\", "/")
    # 工作目录名（clone 目录可以叫 repo / clean2 / 任意名）不是结论，统一成 <repo>
    text = re.sub(r"(?m)^(ROOT=).*$", r"\1<repo>", text)
    # pytest 的耗时每次必然不同，且不构成任何结论
    text = re.sub(r" in \d+\.\d+s(?=\s|=|$)", " in <elapsed>", text)
    # 兜底：任何仍残留的本机盘符绝对路径（如驱动/控制台编码差异导致漏网的）统一中性化
    text = re.sub(r"(?m)(^|[\s(=])([A-Za-z]:[/\\][^\s\"'<>]*)", r"\1<repo>", text)
    return text


def child_env() -> dict:
    """强制子进程用 UTF-8 输出。

    Windows 上 pytest 等工具会把路径按控制台代码页（如 cp936）写进 stdout，
    含中文的目录名会变成乱码，导致 neutralize 无法识别并替换掉本机绝对路径，
    证据日志里就会泄漏本机目录、且在不同 clone 目录下内容不一致。
    统一 PYTHONUTF8/PYTHONIOENCODING 后，子进程输出恒为 UTF-8，替换才可靠。
    """
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_case(name: str, argv: list[str], summary: str) -> tuple[str, bool]:
    proc = subprocess.run(argv, capture_output=True, cwd=str(ROOT), env=child_env())
    out = proc.stdout.decode("utf-8", errors="replace")
    err = proc.stderr.decode("utf-8", errors="replace")
    body = neutralize(out + err)
    lines = [ln for ln in body.splitlines() if ln.strip()]
    tail = lines[-1] if lines else "(empty)"
    header = [
        f"COMMAND={' '.join('<python>' if a == PY else a for a in argv)}",
        f"CWD=<repo>",
        f"EXIT_CODE={proc.returncode}",
        f"EXPECTED_SUMMARY={summary}",
        f"LAST_LINE={tail}",
        "-" * 72,
    ]
    text = "\n".join(header) + "\n" + body.rstrip() + "\n"
    path = CHECKS / name
    path.write_text(text, encoding="utf-8")
    ok = proc.returncode == 0 and summary in tail
    print(f"[{'PASS' if ok else 'FAIL'}] {name} exit={proc.returncode} last={tail}")
    return text, ok


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    results = []

    _, ok1 = run_case("check-sop.log", [PY, "tools/check_sop.py"], "RESULT=PASS")
    results.append(ok1)

    _, ok2 = run_case("pytest.log", [PY, "-m", "pytest"], "passed")
    results.append(ok2)

    _, ok3 = run_case("selftest-negative.log", [PY, "tools/selftest_negative.py"], "SELFTEST=PASS")
    results.append(ok3)

    _, ok4 = run_case("triage-samples.log", [PY, "tools/triage.py", "--all"], "TRIAGE_CASES=OK")
    results.append(ok4)

    _, ok5 = run_case("triage-matchable.log", [PY, "tools/triage.py", "samples/case-matchable.json"], "VERDICT=可直接匹配")
    results.append(ok5)

    _, ok6 = run_case("triage-needs-info.log", [PY, "tools/triage.py", "samples/case-needs-info.json"], "VERDICT=需补充信息")
    results.append(ok6)

    _, ok7 = run_case("triage-not-suitable.log", [PY, "tools/triage.py", "samples/case-not-suitable.json"], "VERDICT=不适合撮合")
    results.append(ok7)

    _, ok8 = run_case("triage-supplement-overdue.log", [PY, "tools/triage.py", "samples/case-supplement-overdue.json"], "VERDICT=不适合撮合")
    results.append(ok8)

    _, ok9 = run_case("ac-states.log", [PY, "tools/ac_states.py"], "RESULT=PASS")
    results.append(ok9)

    print(f"CHECKS={len(results)} FAILED={results.count(False)}")
    print("RUN_CHECKS=PASS" if all(results) else "RUN_CHECKS=FAIL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
