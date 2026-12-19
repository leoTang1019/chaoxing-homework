#!/usr/bin/env python3
"""Extract Chaoxing work/dowork questions from a saved rendered HTML page."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup


def parse_questions(html_path: Path) -> list[dict]:
    raw = html_path.read_bytes()
    try:
        html = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    except UnicodeDecodeError:
        html = raw.decode("gb18030")
    soup = BeautifulSoup(html, "html.parser")
    questions: list[dict] = []

    for q in soup.select("div.questionLi"):
        raw_id = q.get("id", "")
        qid = raw_id.removeprefix("question") if raw_id.startswith("question") else ""
        typ = (q.get("typename") or "").strip()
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
                    "checked": opt.get("aria-checked") == "true" or bool(span and "check_answer" in span.get("class", [])),
                }
            )

        answer_input = q.find("input", id=f"answer{qid}") or q.find("input", attrs={"name": f"answer{qid}"})
        answer_type_input = q.find("input", {"id": f"answertype{qid}"}) if qid else None
        code = answer_type_input.get("value") if answer_type_input else None
        typ = typ or {"0": "单选题", "3": "判断题", "2": "填空题"}.get(code, "")
        blanks_input = q.find("input", {"name": f"tiankongsize{qid}"}) if qid else None
        count = (blanks_input.get("value") or "0").strip() if blanks_input else "0"
        if not re.fullmatch(r"[0-9]{1,4}", count):
            raise ValueError(f"第 {number} 题填空数量异常，请重新获取作业页。")
        blank_count = int(count)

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
                "answer_type": code,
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
