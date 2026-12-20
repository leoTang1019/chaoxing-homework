from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.build_fill_script import build_script as build_fill
from scripts.build_verify_script import build_script as build_verify
from scripts.export_chaoxing_review import build_rows, write_docx, write_excel, write_markdown
from scripts.parse_chaoxing_html import parse_questions
from scripts.validate_answers import validate_answers
from scripts.chaoxing_wizard import run_pipeline


SAMPLE_HTML = """<!doctype html>
<html><body>
  <div class="questionLi" id="question100" typename="单选题">
    <h3 aria-hidden="true">1. <span class="colorShallow">(单选题)</span> 任务流转指的是?</h3>
    <input id="answertype100" type="hidden" value="0">
    <input id="answer100" type="hidden" value="">
    <div class="stem_answer qtDetail">
      <div class="answerBg" onclick="addChoice(this);">
        <span class="num_option fl" data="B">A</span>
        <div class="answer_p"><p>手机刷机</p></div>
      </div>
      <div class="answerBg" onclick="addChoice(this);">
        <span class="num_option fl" data="A">B</span>
        <div class="answer_p"><p>任务在角色间流转</p></div>
      </div>
    </div>
  </div>
  <div class="questionLi" id="question101" typename="判断题">
    <h3 aria-hidden="true">2. <span class="colorShallow">(判断题)</span> 判断题示例</h3>
    <input id="answertype101" type="hidden" value="3">
    <input id="answer101" type="hidden" value="">
    <div class="stem_answer qtDetail">
      <div class="answerBg" onclick="addChoice(this);">
        <span class="num_option" data="true">A</span>
        <div class="answer_p"><p>对</p></div>
      </div>
      <div class="answerBg" onclick="addChoice(this);">
        <span class="num_option" data="false">B</span>
        <div class="answer_p"><p>错</p></div>
      </div>
    </div>
  </div>
  <div class="questionLi" id="question102" typename="填空题">
    <h3 aria-hidden="true">3. <span class="colorShallow">(填空题)</span> 填空示例</h3>
    <input id="answertype102" type="hidden" value="2">
    <input name="tiankongsize102" type="hidden" value="2">
    <textarea id="answerEditor1021" name="answerEditor1021"></textarea>
    <textarea id="answerEditor1022" name="answerEditor1022"></textarea>
  </div>
</body></html>
"""

GOOD_ANSWERS = {
    "100": {"answer": "A", "type": "choice"},
    "101": {"answer": "true", "type": "judge"},
    "102": {"answer": ["UIAbility", "HarmonyOS"], "type": "fill"},
}


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.temp_path = Path(self.temp_dir.name)
        self.html_path = self.temp_path / "homework.html"
        self.html_path.write_text(SAMPLE_HTML, encoding="utf-8")
        self.questions = parse_questions(self.html_path)

    def test_parse_questions_preserves_option_mapping(self) -> None:
        self.assertEqual(len(self.questions), 3)
        self.assertEqual(self.questions[0]["qid"], "100")
        self.assertEqual(self.questions[0]["options"][1]["data"], "A")
        self.assertEqual(self.questions[0]["options"][1]["shown"], "B")
        self.assertEqual(self.questions[2]["blanks"], 2)

    def test_validate_answers_accepts_complete_answers(self) -> None:
        self.assertEqual(validate_answers(self.questions, GOOD_ANSWERS), [])

    def test_validate_answers_reports_bad_choice_and_fill_count(self) -> None:
        bad_answers = {
            "100": {"answer": "Z", "type": "choice"},
            "101": {"answer": "true", "type": "judge"},
            "102": {"answer": ["only-one"], "type": "fill"},
        }
        errors = validate_answers(self.questions, bad_answers)
        self.assertEqual(len(errors), 2)
        self.assertTrue(any("qid=100" in error for error in errors))
        self.assertTrue(any("qid=102" in error for error in errors))

    def test_generated_scripts_are_self_contained(self) -> None:
        fill = build_fill(GOOD_ANSWERS)
        verify = build_verify(GOOD_ANSWERS)
        self.assertIn("answerEditor", fill)
        self.assertIn('typeof copy==="function"', fill)
        self.assertIn("UIAbility", verify)
        self.assertIn('typeof copy==="function"', verify)

    def test_export_creates_all_three_formats(self) -> None:
        rows = build_rows(self.questions, GOOD_ANSWERS)
        prefix = self.temp_path / "复习题库"
        xlsx_path = prefix.with_suffix(".xlsx")
        docx_path = prefix.with_suffix(".docx")
        md_path = prefix.with_suffix(".md")
        write_excel(rows, xlsx_path)
        write_docx(rows, docx_path)
        write_markdown(rows, md_path)

        self.assertGreater(xlsx_path.stat().st_size, 0)
        self.assertGreater(docx_path.stat().st_size, 0)
        markdown = md_path.read_text(encoding="utf-8")
        self.assertIn("任务在角色间流转", markdown)
        json.dumps(rows, ensure_ascii=False)

    def test_beginner_wizard_generates_safe_local_artifacts(self) -> None:
        answers_path = self.temp_path / "answers.json"
        answers_path.write_text(json.dumps(GOOD_ANSWERS, ensure_ascii=False), encoding="utf-8")
        output = self.temp_path / "output"
        result = run_pipeline(self.html_path, output, answers_path, "演示")
        for key in ("questions_json", "questions_txt", "fill_script", "verify_script", "run_script",
                    "xlsx", "docx", "markdown"):
            self.assertTrue(Path(result[key]).is_file())
        self.assertEqual(result["count"], 3)


if __name__ == "__main__":
    unittest.main()
