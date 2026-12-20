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


SUPPORTED_TYPES = {'单选题': '0', '判断题': '3', '填空题': '2'}


def inspect_questions(questions: list[dict]) -> list[dict]:
    """Return structured extraction issues without discarding usable questions."""
    if not questions:
        return [{'index': 0, 'qid': '', 'code': 'no_questions',
                 'message': '没有识别到题目，请打开具体作业并保存完整网页。'}]
    issues = []
    seen = set()

    def add(question: dict, code: str, message: str) -> None:
        issues.append({'index': question.get('index'), 'qid': question.get('qid') or '',
                       'code': code, 'message': message})

    for q in questions:
        qid = str(q.get('qid') or '')
        if not re.fullmatch(r'[0-9]+', qid):
            add(q, 'invalid_id', '题目 ID 缺失或无效。')
        elif qid in seen:
            add(q, 'duplicate_id', f'题目 ID {qid} 重复。')
        else:
            seen.add(qid)

        typ = q.get('type') or ''
        expected = SUPPORTED_TYPES.get(typ)
        if expected is None:
            add(q, 'unsupported_type', f'题型 {typ or "未知"} 不在当前处理范围内。')
        elif q.get('answer_type') != expected:
            add(q, 'answer_type_mismatch', '题型名称与隐藏类型值不一致。')
        if not str(q.get('stem') or '').strip():
            add(q, 'missing_stem', '缺少文字题干。')

        if typ == '填空题' or expected == '2':
            if int(q.get('blanks') or 0) < 1:
                add(q, 'bad_blank_count', '未识别到有效的填空数量。')
            continue

        if typ == '单选题' or expected == '0' or typ == '判断题' or expected == '3':
            options = q.get('options') or []
            values = {o.get('data') for o in options}
            shown = {o.get('shown') for o in options}
            if (len(options) < 2 or None in values or None in shown
                    or len(values) != len(options) or len(shown) != len(options)
                    or not all(str(o.get('text') or '').strip() for o in options)):
                add(q, 'bad_options', '选项缺失、文本为空或映射重复。')
            elif expected == '3' and (values != {'true', 'false'} or shown != {'A', 'B'}):
                add(q, 'bad_judge_options', '判断题选项值或显示字母异常。')
    return issues


def check_questions(questions: list[dict]) -> None:
    issues = inspect_questions(questions)
    if not issues:
        return
    details = '；'.join(
        f"{'第 ' + str(item['index']) + ' 题' if item['index'] else '整页'} {item['message']}"
        for item in issues[:5]
    )
    suffix = f'；另有 {len(issues) - 5} 项' if len(issues) > 5 else ''
    raise ValueError(f'题目结构不完整，共 {len(issues)} 项：{details}{suffix}。')


def run_pipeline(html_path: Path, out_dir: Path, answers_path: Path | None = None,
                 title: str = "学习通作业", export_review: bool = True,
                 *, review_only: bool = False) -> dict:
    if review_only and (not answers_path or not export_review):
        raise ValueError("仅导出带答案资料时需要提供答案文件并启用导出。")
    parser = helper('parse_chaoxing_html')
    questions = parser.parse_questions(html_path)
    issues = inspect_questions(questions)
    if answers_path is not None:
        check_questions(questions)
    if answers_path is not None:
        answers = read_answers(answers_path)
        errors = helper('validate_answers').validate_answers(questions, answers)
        if errors:
            raise ValueError(f"答案校验失败，共 {len(errors)} 项。\n" + '\n'.join(errors[:10])
                             + ('\n仅列出前 10 项，请先确认答案属于这份作业。' if len(errors) > 10 else ''))

    counts = dict(Counter(q['type'] or '未知题型' for q in questions))
    files = {'questions_json': 'questions.json', 'questions_txt': 'questions.txt',
             'extraction_report': 'extraction_report.json'}
    if answers_path and not review_only:
        files.update(run_script='run_homework.js', fill_script='fill_homework.js',
                     verify_script='verify_homework.js')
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
        paths['extraction_report'].write_text(json.dumps({
            'total': len(questions), 'counts': counts, 'complete': not issues, 'issues': issues,
        }, ensure_ascii=False, indent=2), encoding='utf-8')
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
            for key, name in [('verify_script', 'build_verify_script'),
                              ('fill_script', 'build_fill_script'),
                              ('run_script', 'build_combined_script')]:
                paths[key].write_text(helper(name).build_script(answers), encoding='utf-8')
        for key, path in paths.items():
            path.replace(targets[key])
    return dict(targets, count=len(questions), counts=counts, complete=not issues,
                issue_count=len(issues))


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
    status = '完整' if result['complete'] else f"部分，发现 {result['issue_count']} 项问题"
    print(f"已提取 {result['count']} 题（{status}）。" + '，'.join(f'{k} {v} 题' for k, v in result['counts'].items()))
    for path in result.values():
        if isinstance(path, Path):
            print(path)
    if 'fill_script' in result:
        print('答案格式校验通过，已生成填入和回读脚本。尚未操作网页。')
    if not result['complete']:
        print('请查看 extraction_report.json 中的 issues，补齐或人工核对其余题目。', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
