#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pytest 用例：覆盖 check_sop.py 的核心断言（问题数、结论集合、动作与话术、SLA 与升级路径、Schema）。

这些用例与 tools/check_sop.py 断言同一批事实，用例本身即为反向对照：
当 SOP 产物被改坏（例如问题删到 9 条、结论自创第四种、删掉话术）时，本文件必然变红。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from check_sop import (  # noqa: E402
    MIN_QUESTION_COUNT,
    REQUIRED_CHANNELS,
    REQUIRED_CONCLUSIONS,
    REQUIRED_ELEMENTS,
    SLA_KEYWORD,
)

STEPS = json.loads((ROOT / "sop" / "steps.json").read_text(encoding="utf-8"))
QUESTIONS = json.loads((ROOT / "sop" / "verify-questions.json").read_text(encoding="utf-8"))
TRIAGE = json.loads((ROOT / "sop" / "triage-table.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((ROOT / "schemas" / "steps.schema.json").read_text(encoding="utf-8"))
TRIAGE_MD = (ROOT / "sop" / "triage-table.md").read_text(encoding="utf-8")
QUESTIONS_MD = (ROOT / "sop" / "verify-questions.md").read_text(encoding="utf-8")


def test_steps_json_matches_schema():
    jsonschema.Draft202012Validator(SCHEMA).validate(STEPS)


def test_steps_cover_three_channels_and_four_elements():
    assert [c["name"] for c in STEPS["channels"]] == REQUIRED_CHANNELS
    assert STEPS["verification_elements"] == REQUIRED_ELEMENTS


def test_question_count_at_least_ten():
    assert len(QUESTIONS["questions"]) >= MIN_QUESTION_COUNT


def test_every_question_has_purpose_and_threshold():
    for q in QUESTIONS["questions"]:
        assert q["purpose"].strip(), q["id"]
        assert q["threshold"].strip(), q["id"]


def test_triage_has_exactly_three_conclusions():
    conclusions = [r["conclusion"] for r in TRIAGE["rows"]]
    assert len(conclusions) == 3
    assert sorted(conclusions) == sorted(REQUIRED_CONCLUSIONS)


@pytest.mark.parametrize("conclusion", REQUIRED_CONCLUSIONS)
def test_each_conclusion_has_actions_and_message(conclusion):
    row = next(r for r in TRIAGE["rows"] if r["conclusion"] == conclusion)
    assert len(row["actions"]) >= 1
    assert len(row["message"].strip()) >= 30


def test_pending_info_message_states_what_who_and_when():
    row = next(r for r in TRIAGE["rows"] if r["conclusion"] == "需补充信息")
    for keyword in ("补什么", "谁补", "多久内补"):
        assert keyword in row["message"]
    assert "2 个工作日" in row["sla"]


def test_sla_states_one_working_day_and_escalation_path():
    assert SLA_KEYWORD in STEPS["verification_window"]
    escalation = STEPS["escalation"]
    assert escalation["first_target"] and escalation["second_target"]
    assert "升级" in escalation["second_timeout_handling"]
    assert "工作日" in escalation["second_timeout_handling"]
    assert "不得默认为" in escalation["auto_fallback"]


def test_markdown_views_agree_with_machine_readable_views():
    for q in QUESTIONS["questions"]:
        assert f"| {q['id']} |" in QUESTIONS_MD
    assert "| 结论 | 判据 | 后续动作 | 告知话术（对会员说的话，原文） | SLA |" in TRIAGE_MD
    for conclusion in REQUIRED_CONCLUSIONS:
        assert conclusion in TRIAGE_MD
