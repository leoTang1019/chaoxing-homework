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
    body = r"""
    const stats={choice:0,fill:0,skipped:0,missing:0,bad:0,issues:[]};
    const tasks=[];
    const fail=(qid,reason)=>{stats.bad++;stats.issues.push({qid,reason});};
    const cards=document.querySelectorAll("div.questionLi");
    if(location.origin!=="https://mooc1.chaoxing.com"||!location.pathname.endsWith("/work/dowork")){
        fail(null,"请切换到学习通作业详情页");
    }else if(!cards.length||cards.length!==Object.keys(ans).length){
        fail(null,"页面题数与答案不一致");
    }else for(const [qid,a] of Object.entries(ans)){
        const g=document.getElementById("question"+qid);
        const type=g?.querySelector("#answertype"+qid)?.value;
        if(!g||!type){stats.missing++;stats.issues.push({qid,reason:"未找到题目或题型"});continue;}
        if(type==="0"||type==="3"){
            const matches=Array.from(g.querySelectorAll(".num_option")).filter(s=>s.getAttribute("data")===String(a));
            const span=matches[0],button=span?.closest(".answerBg");
            if(matches.length!==1||!button){fail(qid,"选项无法匹配");continue;}
            tasks.push([qid,()=>{
                if(span.classList.contains("check_answer")){stats.skipped++;return;}
                button.click();stats.choice++;
            }]);
        }else if(type==="2"){
            const values=Array.isArray(a)?a:[a];
            const size=g.querySelector('[name="tiankongsize'+qid+'"]');
            if(Number(size?.value)!==values.length){fail(qid,"空数与页面不一致");continue;}
            try{
                const editors=values.map((_,i)=>window.UE?.getEditor("answerEditor"+qid+(i+1)));
                if(editors.some(e=>!e||e.isReady===false||!e.setContent||!e.sync)){
                    fail(qid,"填空编辑器尚未就绪");continue;
                }
                tasks.push([qid,()=>{
                    editors.forEach((editor,i)=>{
                        const holder=document.createElement("div");
                        holder.textContent=String(values[i]);
                        editor.setContent(holder.innerHTML);editor.sync();stats.fill++;
                    });
                    if(typeof loadEditorAnswerd==="function")loadEditorAnswerd(qid,2);
                    if(typeof loadAnswerSheet==="function")loadAnswerSheet(qid,values.join(" "));
                }]);
            }catch{fail(qid,"无法读取填空编辑器");}
        }else{fail(qid,"不支持的题型");}
    }
    if(!stats.bad&&!stats.missing){
        for(const [qid,apply] of tasks){
            try{apply();}catch{fail(qid,"写入失败，请逐题核对");break;}
        }
        if((stats.choice||stats.fill)&&typeof answerContentChange==="function")answerContentChange();
    }
    const out=JSON.stringify(stats);if(typeof copy==="function")copy(out);return out;
    """
    return "(()=>{const ans=" + json.dumps(payload) + ";" + " ".join(body.splitlines()) + "})()"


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
