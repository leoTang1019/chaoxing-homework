#!/usr/bin/env python3
"""Validate Chaoxing answers against parsed questions before filling the page."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def unwrap_answer(value):
    if isinstance(value, dict):
        if "answer" in value:
            return value["answer"]
        if "answers" in value:
            return value["answers"]
        raise ValueError("answer object must contain 'answer' or 'answers'")
    return value


def answer_kind(question: dict) -> str:
    answer_type = str(question.get("answer_type") or "")
    if answer_type == "0":
        return "choice"
    if answer_type == "3":
        return "judge"
    if answer_type == "2":
        return "fill"

    typename = question.get("type") or ""
    if typename == "单选题":
        return "choice"
    if typename == "判断题":
        return "judge"
    if typename == "填空题":
        return "fill"
    return "unknown"


def validate_answers(questions: list[dict], answers: dict) -> list[str]:
    if not questions:
        return ["未识别到题目，无法校验。"]
    errors: list[str] = []
    qids = [str(q.get("qid") or "") for q in questions]
    duplicate_qids = sorted({qid for qid in qids if qid and qids.count(qid) > 1})
    if duplicate_qids:
        errors.append(f"duplicate question ids: {', '.join(duplicate_qids)}")
    if "" in qids:
        errors.append("found question with an empty qid")

    question_ids = {qid for qid in qids if qid}
    answer_ids = {str(qid) for qid in answers}
    for qid in sorted(question_ids - answer_ids):
        errors.append(f"missing answer for qid={qid}")
    for qid in sorted(answer_ids - question_ids):
        errors.append(f"unknown qid in answers: {qid}")

    for question in questions:
        qid = str(question.get("qid") or "")
        if not qid or qid not in answers:
            continue

        raw_record = answers[qid]
        try:
            value = unwrap_answer(raw_record)
        except ValueError as exc:
            errors.append(f"qid={qid}: {exc}")
            continue

        if isinstance(raw_record, dict) and raw_record.get("type") is not None:
            declared = str(raw_record["type"]).strip().lower()
            declared_kind = {
                "choice": "choice",
                "single": "choice",
                "single_choice": "choice",
                "judge": "judge",
                "judgment": "judge",
                "true_false": "judge",
                "fill": "fill",
            }.get(declared)
            if declared_kind is None:
                errors.append(f"qid={qid}: unsupported answer type {declared!r}")

        kind = answer_kind(question)
        if isinstance(raw_record, dict) and raw_record.get("type") is not None:
            if declared_kind is not None and declared_kind != kind:
                errors.append(
                    f"qid={qid}: declared type {declared!r} does not match question kind {kind!r}"
                )
        if kind == "choice":
            option_values = {opt.get("data") for opt in question.get("options", [])}
            if not isinstance(value, str) or value not in option_values:
                errors.append(
                    f"qid={qid}: choice answer {value!r} is not in option data {sorted(str(v) for v in option_values)}"
                )
        elif kind == "judge":
            option_values = {opt.get("data") for opt in question.get("options", [])}
            normalized = str(value).lower() if isinstance(value, bool) else value
            if not isinstance(normalized, str) or normalized not in {"true", "false"} or normalized not in option_values:
                errors.append(
                    f"qid={qid}: judge answer {value!r} must be 'true' or 'false' and exist in option data"
                )
        elif kind == "fill":
            values = value if isinstance(value, list) else [value]
            blank_count = int(question.get("blanks") or 0)
            if blank_count <= 0:
                errors.append(f"qid={qid}: 缺少有效的填空数量")
                continue
            if len(values) != blank_count:
                errors.append(
                    f"qid={qid}: fill answer has {len(values)} value(s), expected {blank_count}"
                )
            for index, item in enumerate(values, 1):
                if not isinstance(item, str) or not item.strip():
                    errors.append(f"qid={qid}: blank {index} is empty or not a string")
        else:
            errors.append(f"qid={qid}: unsupported question type {question.get('type')!r}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions_json", type=Path)
    parser.add_argument("answers_json", type=Path)
    args = parser.parse_args()

    questions = json.loads(args.questions_json.read_text(encoding="utf-8"))
    answers = json.loads(args.answers_json.read_text(encoding="utf-8"))
    errors = validate_answers(questions, answers)

    if errors:
        print(f"Validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    counts: dict[str, int] = {}
    for question in questions:
        kind = answer_kind(question)
        counts[kind] = counts.get(kind, 0) + 1
    print(f"Validated {len(questions)} questions: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
