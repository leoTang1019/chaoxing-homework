#!/usr/bin/env python3
"""Build a browser-console script that verifies answers against the live page DOM."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .build_fill_script import normalize_answer
except ImportError:
    from build_fill_script import normalize_answer


def build_script(answers: dict) -> str:
    payload = {str(qid): normalize_answer(value) for qid, value in answers.items()}
    return (
        "(()=>{"
        f"const ans={json.dumps(payload, ensure_ascii=False)};"
        "const result={total:Object.keys(ans).length,objOk:0,fillOk:0,mismatches:[]};"
        "for(const [qid,a] of Object.entries(ans)){"
        'const g=document.getElementById("question"+qid);'
        'const typeEl=document.getElementById("answertype"+qid);'
        "if(!g||!typeEl){result.mismatches.push({qid,reason:'missing question or type'});continue;}"
        "const type=typeEl.value;"
        'if(type==="0"||type==="3"){'
        "const selected=Array.from(g.querySelectorAll('.num_option.check_answer')).map(s=>s.getAttribute('data'));"
        "if(selected.length===1&&selected[0]===String(a)){result.objOk++;}"
        "else{result.mismatches.push({qid,kind:'choice',expected:a,actual:selected});}"
        '}else if(type==="2"){'
        "const values=Array.isArray(a)?a:[a];"
        "const size=g.querySelector('[name=\"tiankongsize'+qid+'\"]');"
        "let ok=Number(size?.value)===values.length;const actual=[];"
        "values.forEach((v,idx)=>{"
        "try{"
        'const editor=window.UE?.getEditor("answerEditor"+qid+(idx+1));'
        "if(!editor||editor.isReady===false){ok=false;actual.push(null);return;}"
        "const holder=document.createElement('template');"
        "holder.innerHTML=editor.getContent()||'';"
        "const text=(holder.content.textContent||'').replace(/\\u00a0/g,' ').trim();"
        "actual.push(text);"
        "if(text!==String(v).trim())ok=false;"
        "}catch{ok=false;actual.push(null);}});"
        "if(ok){result.fillOk++;}"
        "else{result.mismatches.push({qid,kind:'fill',expected:values,actual});}"
        "}else{result.mismatches.push({qid,reason:'unsupported type '+type});}"
        "}"
        'const out=JSON.stringify(result);if(typeof copy==="function")copy(out);return out;'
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
