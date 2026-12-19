#!/usr/bin/env python3
"""学习通作业 Skill 的本地处理入口。浏览器操作由宿主 Agent 负责。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory


def helper(name: str):
    return import_module(f"{__package__}.{name}" if __package__ else name)


def check_dependencies(export: bool) -> list[str]:
    modules = {"bs4": "beautifulsoup4"}
    if export:
        modules.update(openpyxl="openpyxl", docx="python-docx")
    missing = []
    for module, package in modules.items():
        try:
            import_module(module)
        except ImportError:
            missing.append(package)
    return missing


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"答案文件中有重复的题目或字段 {key}，请核对后只保留一份。")
        result[key] = value
    return result


def read_answers(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    except json.JSONDecodeError as exc:
        raise ValueError(f"答案文件第 {exc.lineno} 行第 {exc.colno} 列格式有误，请检查引号和逗号。") from exc
    if not isinstance(data, dict):
        raise ValueError("答案文件应按题目 ID 保存为 JSON 对象。")
    return data


def check_questions(questions: list[dict], require_supported: bool) -> None:
    if not questions:
        raise ValueError("没有识别到题目。请打开具体作业，等题目加载完成后再保存完整网页。")
    seen = set()
    for q in questions:
        qid = q['qid']
        label = f"第 {q['index']} 题"
        if not re.fullmatch(r'[0-9]+', qid) or qid in seen:
            raise ValueError(f"{label}的题目 ID 缺失、无效或重复，请重新获取完整作业页。")
        seen.add(qid)
        if not require_supported:
            continue
        expected = {'单选题': '0', '判断题': '3', '填空题': '2'}.get(q['type'])
        if expected is None or q['answer_type'] != expected:
            raise ValueError(f"{label}的题型不支持或标记不完整，请先只提取题目并核对原页。")
        if not q['stem']:
            raise ValueError(f"{label}缺少文字题干，请核对原页或图片。")
        if expected == '2':
            if q['blanks'] < 1:
                raise ValueError(f"{label}未识别到填空数量，请重新获取完整网页。")
            continue
        options = q['options']
        values = {o['data'] for o in options}
        shown = {o['shown'] for o in options}
        if (len(options) < 2 or len(values) != len(options) or len(shown) != len(options)
                or not all(values) or not all(shown) or not all(o['text'] for o in options)
                or (expected == '3' and (values != {'true', 'false'} or shown != {'A', 'B'}))):
            raise ValueError(f"{label}的选项缺失或重复，请核对原页后再继续。")


def run_pipeline(html_path: Path, out_dir: Path, answers_path: Path | None = None,
                 title: str = "学习通作业", export_review: bool = True,
                 *, review_only: bool = False) -> dict:
    if review_only and (not answers_path or not export_review):
        raise ValueError("仅导出带答案资料时需要提供答案文件并启用导出。")
    parser = helper('parse_chaoxing_html')
    questions = parser.parse_questions(html_path)
    check_questions(questions, answers_path is not None)
    if answers_path is not None:
        answers = read_answers(answers_path)
        errors = helper('validate_answers').validate_answers(questions, answers)
        if errors:
            raise ValueError(f"答案校验失败，共 {len(errors)} 项。\n" + '\n'.join(errors[:10])
                             + ('\n仅列出前 10 项，请先确认答案属于这份作业。' if len(errors) > 10 else ''))

    files = {'questions_json': 'questions.json', 'questions_txt': 'questions.txt'}
    if answers_path and not review_only:
        files.update(fill_script='fill_homework.js', verify_script='verify_homework.js')
    if answers_path and export_review:
        title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title).strip(' .')[:80] or '学习通作业'
        prefix = f'{title}_复习题库与答案'
        files.update(xlsx=prefix+'.xlsx', docx=prefix+'.docx', markdown=prefix+'.md')
    targets = {key: out_dir / name for key, name in files.items()}
    sources = {p.resolve() for p in (html_path, answers_path) if p is not None}
    if any(p.resolve() in sources for p in targets.values()):
        raise ValueError('输出文件与输入文件重名，请选择其他输出目录。')
    out_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out_dir) as stage:
        paths = {key: Path(stage) / name for key, name in files.items()}
        paths['questions_json'].write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding='utf-8')
        lines = []
        for q in questions:
            lines.append(f"{q['index']}. 【{q['type'] or '未知题型'}】{q['stem'] or '（请查看原页）'}")
            lines.extend(f"   {o['shown']}. {o['text']}" for o in q['options'])
            if q['blanks']:
                lines.append('   ' + '    '.join(f'第{i+1}空 ______' for i in range(q['blanks'])))
            lines.append('')
        paths['questions_txt'].write_text('\n'.join(lines), encoding='utf-8')
        if 'xlsx' in paths:
            review = helper('export_chaoxing_review')
            rows = review.build_rows(questions, answers)
            review.write_excel(rows, paths['xlsx'])
            review.write_docx(rows, paths['docx'])
            review.write_markdown(rows, paths['markdown'])
        if 'fill_script' in paths:
            for key, name in [('verify_script', 'build_verify_script'), ('fill_script', 'build_fill_script')]:
                paths[key].write_text(helper(name).build_script(answers), encoding='utf-8')
        for key, path in paths.items():
            path.replace(targets[key])
    return dict(targets, count=len(questions), counts=dict(Counter(q['type'] or '未知题型' for q in questions)))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure') and not stream.isatty():
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--html', type=Path, required=True, help='保存的完整作业网页')
    parser.add_argument('--answers', type=Path, help='答案文件，省略时只提取题目')
    parser.add_argument('--output', type=Path, default=Path('chaoxing_output'), help='本次作业专用目录')
    parser.add_argument('--title', default='学习通作业', help='复习资料名称')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--no-export', action='store_true', help='跳过复习资料导出')
    modes.add_argument('--review-only', action='store_true', help='仅导出复习资料，不生成填入脚本')
    args = parser.parse_args()
    if args.review_only and not args.answers:
        parser.error('仅导出带答案资料需要 --answers')
    missing = check_dependencies(bool(args.answers) and not args.no_export)
    if missing:
        print('缺少依赖，请由 Agent 在当前 Python 环境运行 python -m pip install ' + ' '.join(missing), file=sys.stderr)
        return 2
    try:
        result = run_pipeline(args.html.expanduser(), args.output.expanduser().resolve(),
                              args.answers.expanduser() if args.answers else None, args.title,
                              not args.no_export, review_only=args.review_only)
    except (OSError, ValueError) as exc:
        print(f'本次处理未完成。{exc}', file=sys.stderr)
        return 1
    print(f"已提取 {result['count']} 题。" + '，'.join(f'{k} {v} 题' for k, v in result['counts'].items()))
    for path in result.values():
        if isinstance(path, Path):
            print(path)
    if 'fill_script' in result:
        print('答案格式校验通过，已生成填入和回读脚本。尚未操作网页。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
