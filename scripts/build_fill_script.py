#!/usr/bin/env python3
"""Build a one-line DevTools Console script that fills Chaoxing homework answers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def normalize_answer(value):
    if isinstance(value, dict):
        if "answer" in value:
            return value["answer"]
        if "answers" in value:
            return value["answers"]
        raise ValueError(f"Unsupported answer object: {value!r}")
    return value


def build_script(answers: dict) -> str:
    payload = {str(qid): normalize_answer(value) for qid, value in answers.items()}
    return (
        "(()=>{"
        f"const ans={json.dumps(payload, ensure_ascii=False)};"
        "let stats={choice:0,fill:0,skipped:0,missing:0,bad:0};"
        "for(const [qid,a] of Object.entries(ans)){"
        'const g=document.getElementById("question"+qid);'
        "if(!g){stats.missing++;continue;}"
        'const typeEl=document.getElementById("answertype"+qid);'
        "if(!typeEl){stats.missing++;continue;}"
        "const type=typeEl.value;"
        'if(type==="0"||type==="3"){'
        'const span=Array.from(g.querySelectorAll(".num_option")).find(s=>s.getAttribute("data")===a);'
        "if(!span){stats.bad++;continue;}"
        'if(!span.classList.contains("check_answer")){'
        'span.closest(".answerBg").click();stats.choice++;'
        "}else{stats.skipped++;}"
        '}else if(type==="2"){'
        "const values=Array.isArray(a)?a:[a];"
        "let ok=true;"
        "values.forEach((v,idx)=>{"
        'const e=UE.getEditor("answerEditor"+qid+(idx+1));'
        "if(!e){ok=false;return;}"
        "e.setContent(String(v));e.sync();stats.fill++;"
        "});"
        "if(ok){"
        'if(typeof loadEditorAnswerd==="function")loadEditorAnswerd(qid,2);'
        'if(typeof loadAnswerSheet==="function")loadAnswerSheet(qid,values.join(" "));'
        "}else{stats.bad++;}"
        "}}"
        'if(typeof answerContentChange==="function")answerContentChange();'
        'const out=JSON.stringify(stats);if(typeof copy==="function")copy(out);return out;'
        "})()"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers_json", type=Path)
    parser.add_argument("output_js", type=Path)
    args = parser.parse_args()

    data = json.loads(args.answers_json.read_text(encoding="utf-8"))
    script = build_script(data)
    args.output_js.write_text(script, encoding="utf-8")
    print(f"Wrote {args.output_js} ({len(script)} chars)")


if __name__ == "__main__":
    main()
