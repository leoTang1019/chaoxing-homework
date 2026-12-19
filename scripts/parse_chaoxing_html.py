#!/usr/bin/env python3
"""Extract Chaoxing work/dowork questions from a saved rendered HTML page."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup


def parse_questions(html_path: Path) -> list[dict]:
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    questions: list[dict] = []

    for q in soup.select("div.questionLi"):
        raw_id = q.get("id", "")
        qid = raw_id.removeprefix("question")
        typ = q.get("typename") or ""
        h3 = q.find("h3")
        raw_stem = h3.get_text(" ", strip=True) if h3 else ""

        number_match = re.match(r"^(\d+)\.", raw_stem)
        number = int(number_match.group(1)) if number_match else len(questions) + 1

        stem = re.sub(r"^\d+\.\s*", "", raw_stem)
        stem = re.sub(r"^\((?:单选题|判断题|填空题)\)\s*", "", stem).strip()

        options = []
        for opt in q.select(".stem_answer .answerBg"):
            span = opt.find("span", class_="num_option")
            answer_p = opt.find("div", class_="answer_p")
            options.append(
                {
                    "data": span.get("data") if span else None,
                    "shown": span.get_text(strip=True) if span else None,
                    "text": answer_p.get_text(" ", strip=True)
                    if answer_p
                    else opt.get_text(" ", strip=True),
                    "checked": opt.get("aria-checked") == "true",
                }
            )

        answer_input = q.find("input", {"name": f"answer{qid}"}) if qid else None
        answer_type_input = q.find("input", {"id": f"answertype{qid}"}) if qid else None
        blanks_input = q.find("input", {"name": f"tiankongsize{qid}"}) if qid else None
        blank_count = int(blanks_input.get("value", "0") or "0") if blanks_input else 0

        current_blanks = []
        for idx in range(1, blank_count + 1):
            textarea = q.find("textarea", {"id": f"answerEditor{qid}{idx}"})
            current_blanks.append(textarea.get_text() if textarea else "")

        questions.append(
            {
                "index": len(questions) + 1,
                "number": number,
                "qid": qid,
                "type": typ,
                "answer_type": answer_type_input.get("value") if answer_type_input else None,
                "stem": stem,
                "options": options,
                "current": answer_input.get("value") if answer_input else None,
                "blanks": blank_count,
                "current_blanks": current_blanks,
            }
        )

    return questions


def write_text_dump(questions: list[dict], out_path: Path) -> None:
    lines: list[str] = []
    for q in questions:
        lines.append(f"[{q['index']}] ID {q['qid']} ({q['type']}) {q['stem']}")
        if q["options"]:
            for opt in q["options"]:
                mark = "*" if opt["checked"] else " "
                lines.append(
                    f"   {mark} data={opt['data']} shown={opt['shown']}: {opt['text']}"
                )
            lines.append(f"   current={q['current']}")
        if q["type"] == "填空题":
            lines.append(f"   blanks={q['blanks']} current={q['current_blanks']}")
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html_path", type=Path, help="Saved Chaoxing work/dowork HTML file")
    parser.add_argument("out_dir", type=Path, nargs="?", default=Path("."), help="Output directory")
    parser.add_argument("--prefix", default="questions", help="Output file prefix")
    args = parser.parse_args()

    questions = parse_questions(args.html_path)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.out_dir / f"{args.prefix}.json"
    txt_path = args.out_dir / f"{args.prefix}.txt"
    json_path.write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding="utf-8")
    write_text_dump(questions, txt_path)

    counts: dict[str, int] = {}
    for q in questions:
        counts[q["type"]] = counts.get(q["type"], 0) + 1
    print(f"Extracted {len(questions)} questions: {counts}")
    print(f"Wrote {json_path} and {txt_path}")


if __name__ == "__main__":
    main()
