#!/usr/bin/env python3
"""Export parsed Chaoxing questions + answers to XLSX, DOCX, and Markdown."""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

FONT = "微软雅黑"
HEADER_BG = "1F4E78"
HEADER_FG = "FFFFFF"
BORDER_COLOR = "D9E2F3"
ANS_BG = "C6EFCE"
ANS_FG = "006100"
TYPE_COLORS = {
    "单选题": ("DDEBF7", "1F4E78"),
    "判断题": ("FFF2CC", "7F6000"),
    "填空题": ("E2EFDA", "375623"),
}
THIN = Side(style="thin", color=BORDER_COLOR)
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def clean_stem(text: str) -> str:
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text or "")
    text = text.replace("\u3000", " ")
    text = re.sub(r"（\s+）", "（ ）", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def get_answer(rec):
    if isinstance(rec, dict):
        if "answer" in rec:
            return rec["answer"]
        if "answers" in rec:
            return rec["answers"]
    return rec


def build_rows(questions: list[dict], answers: dict) -> list[dict]:
    rows = []
    for seq, q in enumerate(questions, 1):
        qid = str(q["qid"])
        if qid not in answers:
            raise KeyError(f"Missing answer for qid={qid} (question {q.get('number', seq)})")
        raw_answer = get_answer(answers[qid])
        typ = q["type"]
        option_map = {}
        for opt in q.get("options", []):
            shown = (opt.get("shown") or "").strip()
            if shown:
                option_map[shown] = (opt.get("text") or "").strip()
        row = {
            "index": q.get("number") or seq,
            "qid": qid,
            "type": typ,
            "stem": clean_stem(q.get("stem", "")),
            "A": option_map.get("A", ""),
            "B": option_map.get("B", ""),
            "C": option_map.get("C", ""),
            "D": option_map.get("D", ""),
            "answer_letter": "",
            "answer_text": "",
            "quick": "",
        }
        if typ == "单选题":
            by_data = {o.get("data"): o for o in q.get("options", [])}
            correct = by_data.get(raw_answer)
            if not correct:
                raise ValueError(f"Answer {raw_answer!r} not in options for qid={qid}")
            letter = (correct.get("shown") or "").strip()
            text = (correct.get("text") or "").strip()
            row.update(answer_letter=letter, answer_text=text, quick=f"{letter}. {text}")
        elif typ == "判断题":
            by_data = {o.get("data"): o for o in q.get("options", [])}
            correct = by_data.get(raw_answer)
            if not correct:
                raise ValueError(f"Answer {raw_answer!r} not in options for qid={qid}")
            letter = (correct.get("shown") or "").strip()
            text = (correct.get("text") or "").strip()
            row.update(answer_letter=letter, answer_text=text, quick=f"{letter}. {text}")
        elif typ == "填空题":
            if isinstance(raw_answer, list):
                text = "；".join(str(v) for v in raw_answer)
            else:
                text = str(raw_answer)
            row.update(answer_text=text, quick=text)
        else:
            raise ValueError(f"Unsupported question type for qid={qid}: {typ}")
        rows.append(row)
    return rows


def visual_len(value) -> float:
    return sum(1.65 if ord(ch) > 127 else 1.0 for ch in str(value))


def fit_height(values, widths) -> float:
    max_lines = 1
    for value, width in zip(values, widths):
        if value is None or str(value) == "":
            continue
        usable = max(4, width - 2)
        lines = sum(max(1, math.ceil(visual_len(part) / usable)) for part in str(value).split("\n"))
        max_lines = max(max_lines, lines)
    return min(150, max(24, max_lines * 15.5))


def style_sheet_header(ws, headers, widths, freeze="D2") -> None:
    for col, (header, width) in enumerate(zip(headers, widths), 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(name=FONT, size=10.5, bold=True, color=HEADER_FG)
        cell.fill = PatternFill("solid", fgColor=HEADER_BG)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = freeze
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"


def write_excel(rows: list[dict], out_path: Path) -> None:
    wb = Workbook()
    wb.remove(wb.active)

    # Info sheet
    ws_info = wb.create_sheet("说明", 0)
    ws_info.sheet_view.showGridLines = False
    ws_info.column_dimensions["A"].width = 20
    ws_info.column_dimensions["B"].width = 84
    ws_info.merge_cells("A1:B1")
    ws_info["A1"] = "复习题库与答案"
    ws_info["A1"].font = Font(name=FONT, size=18, bold=True, color=HEADER_FG)
    ws_info["A1"].fill = PatternFill("solid", fgColor=HEADER_BG)
    ws_info["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws_info.row_dimensions[1].height = 42
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["type"]] = counts.get(r["type"], 0) + 1
    info = [
        ("题量", f"{len(rows)} 题"),
        ("题型分布", "；".join(f"{k} {v} 题" for k, v in counts.items())),
        ("导出时间", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ("选项说明", "选项按页面显示顺序整理为 A/B/C/D；“答案选项”为页面显示字母，“正确答案”为对应内容。"),
        ("判断题说明", "A 为“对”，B 为“错”；答案同时给出字母与对/错。"),
        ("填空题说明", "填空题答案为对应知识点关键词；多空题以“；”分隔。"),
        ("使用方法", "可在“全部题目”筛选，或使用按题型拆分的工作表和“答案速查”。"),
    ]
    for ri, (k, v) in enumerate(info, 3):
        a = ws_info.cell(row=ri, column=1, value=k)
        b = ws_info.cell(row=ri, column=2, value=v)
        a.font = Font(name=FONT, size=10.5, bold=True, color="1F4E78")
        b.font = Font(name=FONT, size=10.5, color="1F1F1F")
        a.fill = PatternFill("solid", fgColor="DDEBF7")
        b.fill = PatternFill("solid", fgColor="F7F9FC")
        a.alignment = Alignment(vertical="center", wrap_text=True)
        b.alignment = Alignment(vertical="center", wrap_text=True)
        a.border = BORDER
        b.border = BORDER
        ws_info.row_dimensions[ri].height = fit_height([v], [84])

    # All questions
    ws_all = wb.create_sheet("全部题目")
    headers = ["序号", "题型", "题目", "选项A", "选项B", "选项C", "选项D", "答案选项", "正确答案"]
    widths = [7, 10, 46, 27, 27, 27, 27, 10, 32]
    for col, (header, width) in enumerate(zip(headers, widths), 1):
        ws_all.cell(row=1, column=col, value=header)
        ws_all.column_dimensions[get_column_letter(col)].width = width
    for ri, r in enumerate(rows, 2):
        vals = [r["index"], r["type"], r["stem"], r["A"], r["B"], r["C"], r["D"], r["answer_letter"], r["answer_text"]]
        for ci, value in enumerate(vals, 1):
            cell = ws_all.cell(row=ri, column=ci, value=value)
            cell.font = Font(name=FONT, size=10, color="1F1F1F")
            cell.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if ci in (1, 2, 8) else "left")
            cell.border = BORDER
            cell.fill = PatternFill("solid", fgColor="FFFFFF")
        bg, fg = TYPE_COLORS.get(r["type"], ("FFFFFF", "1F1F1F"))
        ws_all.cell(row=ri, column=2).fill = PatternFill("solid", fgColor=bg)
        ws_all.cell(row=ri, column=2).font = Font(name=FONT, size=10, bold=True, color=fg)
        for ci in (8, 9):
            ws_all.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor=ANS_BG)
            ws_all.cell(row=ri, column=ci).font = Font(name=FONT, size=10, bold=True, color=ANS_FG)
        ws_all.row_dimensions[ri].height = fit_height(vals, widths)
    style_sheet_header(ws_all, headers, widths)

    # Single choice
    ws_single = wb.create_sheet("单选题")
    headers_s = ["序号", "题目", "选项A", "选项B", "选项C", "选项D", "答案选项", "正确答案"]
    widths_s = [7, 46, 27, 27, 27, 27, 10, 32]
    for col, (header, width) in enumerate(zip(headers_s, widths_s), 1):
        ws_single.cell(row=1, column=col, value=header)
        ws_single.column_dimensions[get_column_letter(col)].width = width
    for ri, r in enumerate([x for x in rows if x["type"] == "单选题"], 2):
        vals = [r["index"], r["stem"], r["A"], r["B"], r["C"], r["D"], r["answer_letter"], r["answer_text"]]
        for ci, value in enumerate(vals, 1):
            cell = ws_single.cell(row=ri, column=ci, value=value)
            cell.font = Font(name=FONT, size=10, color="1F1F1F")
            cell.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if ci in (1, 7) else "left")
            cell.border = BORDER
            cell.fill = PatternFill("solid", fgColor="FFFFFF")
        for ci in (7, 8):
            ws_single.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor=ANS_BG)
            ws_single.cell(row=ri, column=ci).font = Font(name=FONT, size=10, bold=True, color=ANS_FG)
        ws_single.row_dimensions[ri].height = fit_height(vals, widths_s)
    style_sheet_header(ws_single, headers_s, widths_s)

    # Judgment
    ws_judge = wb.create_sheet("判断题")
    headers_j = ["序号", "题目", "选项A", "选项B", "答案选项", "正确答案"]
    widths_j = [7, 62, 14, 14, 10, 14]
    for col, (header, width) in enumerate(zip(headers_j, widths_j), 1):
        ws_judge.cell(row=1, column=col, value=header)
        ws_judge.column_dimensions[get_column_letter(col)].width = width
    for ri, r in enumerate([x for x in rows if x["type"] == "判断题"], 2):
        vals = [r["index"], r["stem"], r["A"], r["B"], r["answer_letter"], r["answer_text"]]
        for ci, value in enumerate(vals, 1):
            cell = ws_judge.cell(row=ri, column=ci, value=value)
            cell.font = Font(name=FONT, size=10, color="1F1F1F")
            cell.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if ci != 2 else "left")
            cell.border = BORDER
            cell.fill = PatternFill("solid", fgColor="FFFFFF")
        for ci in (5, 6):
            ws_judge.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor=ANS_BG)
            ws_judge.cell(row=ri, column=ci).font = Font(name=FONT, size=10, bold=True, color=ANS_FG)
        ws_judge.row_dimensions[ri].height = fit_height(vals, widths_j)
    style_sheet_header(ws_judge, headers_j, widths_j)

    # Fill-in
    ws_fill = wb.create_sheet("填空题")
    headers_f = ["序号", "题目", "正确答案"]
    widths_f = [7, 84, 34]
    for col, (header, width) in enumerate(zip(headers_f, widths_f), 1):
        ws_fill.cell(row=1, column=col, value=header)
        ws_fill.column_dimensions[get_column_letter(col)].width = width
    for ri, r in enumerate([x for x in rows if x["type"] == "填空题"], 2):
        vals = [r["index"], r["stem"], r["answer_text"]]
        for ci, value in enumerate(vals, 1):
            cell = ws_fill.cell(row=ri, column=ci, value=value)
            cell.font = Font(name=FONT, size=10, color="1F1F1F")
            cell.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if ci == 1 else "left")
            cell.border = BORDER
            cell.fill = PatternFill("solid", fgColor="FFFFFF")
        ws_fill.cell(row=ri, column=3).fill = PatternFill("solid", fgColor=ANS_BG)
        ws_fill.cell(row=ri, column=3).font = Font(name=FONT, size=10, bold=True, color=ANS_FG)
        ws_fill.row_dimensions[ri].height = fit_height(vals, widths_f)
    style_sheet_header(ws_fill, headers_f, widths_f, freeze="B2")

    # Quick answers
    ws_quick = wb.create_sheet("答案速查")
    headers_q = ["序号", "题型", "答案选项", "正确答案"]
    widths_q = [8, 12, 12, 70]
    for col, (header, width) in enumerate(zip(headers_q, widths_q), 1):
        ws_quick.cell(row=1, column=col, value=header)
        ws_quick.column_dimensions[get_column_letter(col)].width = width
    for ri, r in enumerate(rows, 2):
        vals = [r["index"], r["type"], r["answer_letter"], r["quick"]]
        for ci, value in enumerate(vals, 1):
            cell = ws_quick.cell(row=ri, column=ci, value=value)
            cell.font = Font(name=FONT, size=10.5, color="1F1F1F")
            cell.alignment = Alignment(vertical="center", wrap_text=True, horizontal="center" if ci in (1, 2, 3) else "left")
            cell.border = BORDER
            cell.fill = PatternFill("solid", fgColor="FFFFFF")
        bg, fg = TYPE_COLORS.get(r["type"], ("FFFFFF", "1F1F1F"))
        ws_quick.cell(row=ri, column=2).fill = PatternFill("solid", fgColor=bg)
        ws_quick.cell(row=ri, column=2).font = Font(name=FONT, size=10.5, bold=True, color=fg)
        if r["type"] == "单选题":
            for ci in (3, 4):
                ws_quick.cell(row=ri, column=ci).fill = PatternFill("solid", fgColor=ANS_BG)
                ws_quick.cell(row=ri, column=ci).font = Font(name=FONT, size=10.5, bold=True, color=ANS_FG)
    style_sheet_header(ws_quick, headers_q, widths_q, freeze="A2")

    wb.save(out_path)


def write_markdown(rows: list[dict], out_path: Path) -> None:
    md = ["# 复习题库与答案", ""]
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["type"]] = counts.get(r["type"], 0) + 1
    md.append("- 题量：" + str(len(rows)))
    md.append("- 题型分布：" + "；".join(f"{k} {v} 题" for k, v in counts.items()))
    md.append("- 说明：选项按页面显示顺序整理；`【答案】` 后为正确选项或填空答案。")
    md.append("")
    for typ in ("单选题", "判断题", "填空题"):
        subset = [r for r in rows if r["type"] == typ]
        if not subset:
            continue
        md.append(f"## {typ}（{len(subset)} 题）")
        md.append("")
        for r in subset:
            md.append(f"### {r['index']}. {r['stem']}")
            if typ == "单选题":
                for letter in "ABCD":
                    if r.get(letter):
                        md.append(f"- {letter}. {r[letter]}")
            elif typ == "判断题":
                md.append("- A. 对")
                md.append("- B. 错")
            md.append("")
            md.append(f"**【答案】{r['quick']}**")
            md.append("")
    out_path.write_text("\n".join(md), encoding="utf-8")


def set_run_font(run, size=10.5, bold=False, color=None, name=FONT) -> None:
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def insert_pbdr_before_spacing(pPr, pbdr) -> None:
    for child in list(pPr):
        if child.tag in (qn("w:shd"), qn("w:tabs"), qn("w:spacing"), qn("w:ind"), qn("w:jc"), qn("w:rPr")):
            child.addprevious(pbdr)
            return
    pPr.append(pbdr)


def write_docx(rows: list[dict], out_path: Path) -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    normal.font.size = Pt(10.5)

    footer_p = section.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = footer_p.add_run("第 ")
    set_run_font(r1, 9, color="7F7F7F")
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_page = footer_p.add_run()
    set_run_font(run_page, 9, color="7F7F7F")
    run_page._r.append(fld_begin)
    run_page._r.append(instr)
    run_page._r.append(fld_end)
    r2 = footer_p.add_run(" 页")
    set_run_font(r2, 9, color="7F7F7F")

    # Cover
    for text, size, bold, color, before, after in [
        ("复习题库与答案", 26, True, "1F4E78", 100, 16),
        ("", 1, False, None, 0, 0),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(before)
        p.paragraph_format.space_after = Pt(after)
        if text:
            set_run_font(p.add_run(text), size, bold, color)
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["type"]] = counts.get(r["type"], 0) + 1
    meta = "共 " + str(len(rows)) + " 题  |  " + "  |  ".join(f"{k} {v} 题" for k, v in counts.items())
    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta.paragraph_format.space_after = Pt(30)
    set_run_font(p_meta.add_run(meta), 11, False, "595959")
    doc.add_page_break()

    for typ in ("单选题", "判断题", "填空题"):
        subset = [r for r in rows if r["type"] == typ]
        if not subset:
            continue
        p_title = doc.add_paragraph()
        p_title.paragraph_format.space_before = Pt(10)
        p_title.paragraph_format.space_after = Pt(8)
        p_title.paragraph_format.keep_with_next = True
        set_run_font(p_title.add_run(f"{typ}（{len(subset)} 题）"), 16, True, "1F4E78")

        for r in subset:
            p_q = doc.add_paragraph()
            p_q.paragraph_format.space_before = Pt(5)
            p_q.paragraph_format.space_after = Pt(1)
            p_q.paragraph_format.keep_with_next = True
            set_run_font(p_q.add_run(f"{r['index']}. {r['stem']}"), 10.5, True, "1F1F1F")
            if typ == "单选题":
                for letter in "ABCD":
                    if r.get(letter):
                        op = doc.add_paragraph()
                        op.paragraph_format.left_indent = Cm(0.6)
                        op.paragraph_format.space_after = Pt(0)
                        op.paragraph_format.keep_with_next = True
                        set_run_font(op.add_run(f"{letter}. {r[letter]}"), 10, False, "333333")
            elif typ == "判断题":
                for letter, text in (("A", "对"), ("B", "错")):
                    op = doc.add_paragraph()
                    op.paragraph_format.left_indent = Cm(0.6)
                    op.paragraph_format.space_after = Pt(0)
                    op.paragraph_format.keep_with_next = True
                    set_run_font(op.add_run(f"{letter}. {text}"), 10, False, "333333")
            ans_p = doc.add_paragraph()
            ans_p.paragraph_format.left_indent = Cm(0.6)
            ans_p.paragraph_format.space_before = Pt(1)
            ans_p.paragraph_format.space_after = Pt(5)
            set_run_font(ans_p.add_run("【答案】"), 10, True, "006100")
            set_run_font(ans_p.add_run(r["quick"]), 10.5, True, "006100")
            pPr = ans_p._p.get_or_add_pPr()
            pbdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "4")
            bottom.set(qn("w:space"), "3")
            bottom.set(qn("w:color"), "D9E2F3")
            pbdr.append(bottom)
            insert_pbdr_before_spacing(pPr, pbdr)

    doc.save(out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions_json", type=Path)
    parser.add_argument("answers_json", type=Path)
    parser.add_argument("output_prefix", help="Output path prefix, e.g. review_bank")
    args = parser.parse_args()

    questions = json.loads(args.questions_json.read_text(encoding="utf-8"))
    answers = json.loads(args.answers_json.read_text(encoding="utf-8"))
    rows = build_rows(questions, answers)

    prefix = Path(args.output_prefix)
    if prefix.suffix.lower() in {".xlsx", ".docx", ".md"}:
        prefix = prefix.with_suffix("")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    xlsx_path = prefix.with_suffix(".xlsx")
    docx_path = prefix.with_suffix(".docx")
    md_path = prefix.with_suffix(".md")
    write_excel(rows, xlsx_path)
    write_markdown(rows, md_path)
    write_docx(rows, docx_path)
    print(f"Exported {len(rows)} questions -> {xlsx_path}, {docx_path}, {md_path}")


if __name__ == "__main__":
    main()
