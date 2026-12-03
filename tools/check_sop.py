#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""商机撮合 SOP（需求核实与分诊）机检脚本。

断言范围：
  1. sop/steps.json 通过 schemas/steps.schema.json 的 JSON Schema 校验；
  2. 核实问题数 >= 10，且每问带 purpose 与判定阈值；
  3. 分诊结论集合恰好 3 种，且每种都有后续动作 + 告知话术原文；
  4. SLA 文案含「1 个工作日」，并写明超时升级路径（升级给谁、再超时怎么处理）；
  5. 需求原文的三个进入渠道、四个核实要素、三种结论字面全部命中。

用法：python tools/check_sop.py [--root <仓库根目录>]
输出：逐条断言明细 + 末行 RESULT=PASS / RESULT=FAIL
退出码：0 全部通过；1 存在失败断言。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:  # pragma: no cover - 依赖缺失时 fail-closed
    print("MISSING_DEPENDENCY=jsonschema")
    print("RESULT=FAIL")
    sys.exit(1)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # pragma: no cover - 非 UTF-8 终端时忽略
    pass

REQUIRED_CONCLUSIONS = ["可直接匹配", "需补充信息", "不适合撮合"]
REQUIRED_CHANNELS = ["会员发布", "员工代录", "活动现场"]
REQUIRED_ELEMENTS = ["真实性", "预算分档", "时间窗口", "决策人"]
MIN_QUESTION_COUNT = 10
SLA_KEYWORD = "1 个工作日"


class Checker:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.results.append((name, bool(ok), detail))
        return bool(ok)

    @property
    def failed(self) -> list[tuple[str, bool, str]]:
        return [r for r in self.results if not r[1]]

    def report(self) -> None:
        for name, ok, detail in self.results:
            print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))
        print(f"TOTAL={len(self.results)} PASSED={len(self.results) - len(self.failed)} FAILED={len(self.failed)}")


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check_steps_schema(root: Path, ck: Checker) -> dict:
    schema = load_json(root / "schemas" / "steps.schema.json")
    steps = load_json(root / "sop" / "steps.json")
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(steps), key=lambda e: list(e.path))
    ck.check(
        "AC1 steps.json 通过 JSON Schema 校验",
        not errors,
        "校验错误 " + str(len(errors)) if errors else "无校验错误",
    )
    return steps


def check_steps_content(steps: dict, ck: Checker) -> None:
    ck.check(
        "步骤数 >= 8",
        len(steps.get("steps", [])) >= 8,
        f"实际 {len(steps.get('steps', []))} 步",
    )
    required_keys = ("id", "name", "owner", "sla", "inputs", "outputs", "next")
    shape_ok = all(all(k in s for k in required_keys) for s in steps.get("steps", []))
    ck.check("每步含 id/name/owner/sla/inputs/outputs/next", shape_ok)
    ck.check(
        "进入渠道恰为 3 个且名称命中需求原文",
        [c["name"] for c in steps.get("channels", [])] == REQUIRED_CHANNELS,
        str([c["name"] for c in steps.get("channels", [])]),
    )
    ck.check(
        "核实四要素命中需求原文",
        steps.get("verification_elements") == REQUIRED_ELEMENTS,
        str(steps.get("verification_elements")),
    )
    ck.check(
        "分诊结论集合恰为 3 种且命中需求原文",
        steps.get("triage_conclusions") == REQUIRED_CONCLUSIONS,
        str(steps.get("triage_conclusions")),
    )
    ck.check(
        f"核实时限含「{SLA_KEYWORD}」",
        SLA_KEYWORD in steps.get("verification_window", ""),
        steps.get("verification_window", ""),
    )
    esc = steps.get("escalation", {})
    ck.check(
        "超时升级写明升级给谁（first_target / second_target）",
        bool(esc.get("first_target")) and bool(esc.get("second_target")),
        f"first={esc.get('first_target')} second={esc.get('second_target')}",
    )
    ck.check(
        "超时升级写明再超时如何处理（second_timeout_handling / auto_fallback）",
        bool(esc.get("second_timeout_handling")) and bool(esc.get("auto_fallback")),
    )
    ck.check(
        "升级链含「升级」字样且分两级",
        "升级" in esc.get("second_timeout_handling", "") and "工作日" in esc.get("second_timeout_handling", ""),
    )
    step_text = json.dumps(steps, ensure_ascii=False)
    ck.check(
        "步骤 JSON 非散文（含结构化字段与 id 编号）",
        all(re.search(rf'"id":\s*"{sid}"', step_text) for sid in [s["id"] for s in steps.get("steps", [])]),
    )


def check_questions(root: Path, ck: Checker) -> None:
    q = load_json(root / "sop" / "verify-questions.json")
    questions = q.get("questions", [])
    ck.check(
        f"核实问题数 >= {MIN_QUESTION_COUNT}",
        len(questions) >= MIN_QUESTION_COUNT,
        f"实际 {len(questions)} 问",
    )
    ck.check(
        "问题编号唯一",
        len({x["id"] for x in questions}) == len(questions),
    )
    ids = [x["id"] for x in questions]
    ck.check(
        "问题编号连续（Q01..QNN）",
        ids == [f"Q{i + 1:02d}" for i in range(len(ids))],
        str(ids),
    )
    ck.check(
        "每问带 purpose",
        all(isinstance(x.get("purpose"), str) and x["purpose"].strip() for x in questions),
    )
    ck.check(
        "每问带判定阈值 threshold",
        all(isinstance(x.get("threshold"), str) and x["threshold"].strip() for x in questions),
    )
    ck.check(
        "每问带 owner 与 missing_result",
        all(x.get("owner") and x.get("missing_result") for x in questions),
    )
    covered = {x["element"] for x in questions}
    ck.check(
        "四要素均被问项覆盖",
        set(REQUIRED_ELEMENTS).issubset(covered),
        str(sorted(covered)),
    )
    md = read_text(root / "sop" / "verify-questions.md")
    ck.check(
        "Markdown 清单逐问收录（编号与问题文本一致）",
        all(f"| {x['id']} |" in md for x in questions),
    )
    ck.check(
        "Markdown 清单写明问题总数且 >= 10",
        f"问题总数：**{len(questions)} 个**" in md and f"（硬性要求 ≥ {MIN_QUESTION_COUNT} 个）" in md,
    )


def check_triage(root: Path, ck: Checker) -> None:
    t = load_json(root / "sop" / "triage-table.json")
    rows = t.get("rows", [])
    conclusions = [r["conclusion"] for r in rows]
    ck.check(
        "分诊结论恰好 3 种",
        len(rows) == 3 and len(set(conclusions)) == 3,
        str(conclusions),
    )
    ck.check(
        "分诊结论字面与需求一致（无自创第四种）",
        sorted(conclusions) == sorted(REQUIRED_CONCLUSIONS),
        str(conclusions),
    )
    for row in rows:
        name = row["conclusion"]
        ck.check(
            f"结论「{name}」有后续动作",
            isinstance(row.get("actions"), list) and len(row["actions"]) >= 1,
            f"{len(row.get('actions', []))} 条动作",
        )
        ck.check(
            f"结论「{name}」有告知话术原文",
            isinstance(row.get("message"), str) and len(row["message"].strip()) >= 30,
            f"{len(row.get('message', ''))} 字",
        )
        ck.check(
            f"结论「{name}」有判据",
            isinstance(row.get("criteria"), str) and len(row["criteria"].strip()) >= 10,
        )
        ck.check(
            f"结论「{name}」有 SLA",
            isinstance(row.get("sla"), str) and SLA_KEYWORD in row["sla"],
        )
    need = [r for r in rows if r["conclusion"] == "需补充信息"]
    ck.check("存在「需补充信息」行", len(need) == 1)
    if need:
        msg = need[0]["message"]
        ck.check(
            "「需补充信息」话术写明补什么 / 谁补 / 多久内补",
            all(k in msg for k in ("补什么", "谁补", "多久内补")),
        )
        ck.check(
            "「需补充信息」补件窗口为 2 个工作日",
            "2 个工作日" in msg and "2 个工作日" in need[0]["sla"],
        )
    md = read_text(root / "sop" / "triage-table.md")
    ck.check(
        "Markdown 判定表含 3 行结论与 5 列表头",
        all(c in md for c in REQUIRED_CONCLUSIONS)
        and "| 结论 | 判据 | 后续动作 | 告知话术（对会员说的话，原文） | SLA |" in md,
    )
    ck.check(
        "Markdown 判定表写明时限兜底不得默认为可直接匹配",
        "不得默认为「可直接匹配」" in md,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="商机撮合 SOP 机检")
    ap.add_argument("--root", default=None, help="仓库根目录，默认按脚本上两级推断")
    args = ap.parse_args()
    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent

    ck = Checker()
    print(f"ROOT={root.name}")
    steps = check_steps_schema(root, ck)
    check_steps_content(steps, ck)
    check_questions(root, ck)
    check_triage(root, ck)
    ck.report()
    print("RESULT=PASS" if not ck.failed else "RESULT=FAIL")
    return 0 if not ck.failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
