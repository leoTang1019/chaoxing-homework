import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_pipeline import GOOD_ANSWERS, SAMPLE_HTML, build_fill, build_verify
from scripts.chaoxing_wizard import run_pipeline
from scripts.install_skill import TARGETS, ignore_local_files, install, install_at
from scripts.validate_skill_package import validate_package


class SkillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.html = self.root / '作业 页面.html'
        self.html.write_text(SAMPLE_HTML, encoding='utf-8')
        self.answers = self.root / '答案.json'
        self.answers.write_text(json.dumps({**GOOD_ANSWERS, '101': False}), encoding='utf-8-sig')
        self.output = self.root / '学习资料'

    def test_plain_questions_and_alternate_encoding(self):
        self.html.write_bytes(SAMPLE_HTML.encode('gb18030'))
        result = run_pipeline(self.html, self.output)
        self.assertEqual(len(list(self.output.iterdir())), 3)
        self.assertTrue(result['complete'])
        report = json.loads(result['extraction_report'].read_text(encoding='utf-8'))
        self.assertEqual(report, {'total': 3, 'counts': {'单选题': 1, '判断题': 1, '填空题': 1},
                                  'complete': True, 'issues': []})
        text = result['questions_txt'].read_text(encoding='utf-8')
        self.assertIn('B. 任务在角色间流转', text)
        self.assertNotIn('data=', text)
        self.assertNotIn('current=', text)

    def test_partial_extraction_writes_report_and_returns_exit_code_two(self):
        self.html.write_text(SAMPLE_HTML.replace('任务流转指的是?', ''), encoding='utf-8')
        installer = Path(__file__).resolve().parents[1] / 'scripts' / 'chaoxing_wizard.py'
        result = subprocess.run([sys.executable, str(installer), '--html', str(self.html),
                                 '--output', str(self.output)],
                                capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        report = json.loads((self.output / 'extraction_report.json').read_text(encoding='utf-8'))
        self.assertFalse(report['complete'])
        self.assertEqual(report['total'], 3)
        self.assertIn('missing_stem', {item['code'] for item in report['issues']})
        self.assertTrue((self.output / 'questions.txt').is_file())

    def test_export_only_boolean_and_title(self):
        result = run_pipeline(self.html, self.output, self.answers, '../课:程 2.0', review_only=True)
        self.assertFalse(list(self.output.glob('*.js')))
        self.assertIn('2.0_复习题库与答案', result['xlsx'].name)
        self.assertEqual(result['markdown'].parent, self.output)
        self.assertIn('【答案】B. 错', result['markdown'].read_text(encoding='utf-8'))

    def test_fifth_option_roundtrip(self):
        from openpyxl import load_workbook
        from docx import Document
        self.html.write_text(SAMPLE_HTML.replace('data="A">B', 'data="A">E'), encoding='utf-8')
        result = run_pipeline(self.html, self.output, self.answers, review_only=True)
        book = load_workbook(result['xlsx'])
        self.assertEqual(book['全部题目']['H2'].value, '任务在角色间流转')
        self.assertEqual(book['全部题目']['I2'].value, 'E')
        book.close()
        self.assertIn('E. 任务在角色间流转', result['markdown'].read_text(encoding='utf-8'))
        self.assertIn('E. 任务在角色间流转', [p.text for p in Document(result['docx']).paragraphs])

    def test_failed_validation_publishes_nothing(self):
        for raw in ['{}', '[]', '{', '{"100":"A","100":"B"}',
                    json.dumps({**GOOD_ANSWERS, '101': []})]:
            with self.subTest(raw=raw):
                self.answers.write_text(raw, encoding='utf-8')
                with self.assertRaises(ValueError):
                    run_pipeline(self.html, self.output, self.answers)
                self.assertFalse(self.output.exists())

    def test_bad_page(self):
        for page in ['<html>请登录</html>', SAMPLE_HTML * 2,
                     SAMPLE_HTML.replace('data="A"', 'data="B"'),
                     SAMPLE_HTML.replace('tiankongsize102', 'other')]:
            with self.subTest(page=page[:15]):
                self.html.write_text(page, encoding='utf-8')
                with self.assertRaises(ValueError):
                    run_pipeline(self.html, self.output, self.answers)
                self.assertFalse(self.output.exists())

    def test_installed_agent_entry_from_another_directory(self):
        skill = install('codex', 'project', self.root, False, False)
        self.assertEqual({p.name for p in skill.iterdir()},
                         {'LICENSE', 'SKILL.md', 'README.md', 'requirements.txt', 'scripts', 'references', 'agents', 'evals'})
        result = subprocess.run([sys.executable, str(skill/'scripts/chaoxing_wizard.py'),
                                 '--html', self.html.name, '--answers', self.answers.name,
                                 '--output', self.output.name, '--no-export'],
                                cwd=self.root, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('已提取 3 题', result.stdout)
        self.assertEqual(len(list(self.output.glob('*.js'))), 3)
        self.assertFalse(list(self.output.glob('*.xlsx')))

    def test_common_agent_targets_and_custom_skills_directory(self):
        self.assertTrue({'codex', 'claude', 'dsh', 'opencode', 'agents'} <= set(TARGETS))
        dsh_skill = install('dsh', 'project', self.root, False, False)
        self.assertEqual(dsh_skill, self.root / '.dsh' / 'skills' / 'chaoxing-homework')
        opencode_skill = install('opencode', 'project', self.root, False, False)
        self.assertEqual(opencode_skill, self.root / '.opencode' / 'skills' / 'chaoxing-homework')
        custom_root = self.root / 'arbitrary-agent' / 'skills'
        custom_skill = install_at(custom_root, False, False)
        self.assertEqual(custom_skill, custom_root / 'chaoxing-homework')
        for skill in (dsh_skill, opencode_skill, custom_skill):
            self.assertTrue((skill / 'SKILL.md').is_file())
            self.assertFalse(list(skill.rglob('*.html')))

    def test_installer_rejects_destination_inside_source(self):
        with self.assertRaises(ValueError):
            install_at(Path(__file__).resolve().parents[1], False, False)

    def test_installer_cli_supports_dsh_home_and_custom_root(self):
        dsh_home = self.root / 'custom-dsh-home'
        env = {**os.environ, 'DSH_HOME': str(dsh_home)}
        installer = Path(__file__).resolve().parents[1] / 'scripts' / 'install_skill.py'
        result = subprocess.run([sys.executable, str(installer), '--target', 'dsh'],
                                cwd=self.root, env=env, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((dsh_home / 'skills' / 'chaoxing-homework' / 'SKILL.md').is_file())

        custom_root = self.root / 'some-agent' / 'skills-root'
        result = subprocess.run([sys.executable, str(installer), '--skills-dir', str(custom_root)],
                                cwd=self.root, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((custom_root / 'chaoxing-homework' / 'SKILL.md').is_file())

    def test_skill_package_quality_gate(self):
        repo = Path(__file__).resolve().parents[1]
        self.assertEqual(validate_package(repo), [])

        package = self.root / 'chaoxing-homework'
        from shutil import copytree
        copytree(repo, package, ignore=ignore_local_files)
        eval_path = package / 'evals' / 'evals.json'
        evals = json.loads(eval_path.read_text(encoding='utf-8'))
        evals['evals'][1]['id'] = evals['evals'][0]['id']
        eval_path.write_text(json.dumps(evals), encoding='utf-8')
        skill_path = package / 'SKILL.md'
        skill_path.write_text(skill_path.read_text(encoding='utf-8') + '\n[broken](missing.md)\n', encoding='utf-8')
        errors = validate_package(package)
        self.assertTrue(any('duplicate id' in error for error in errors))
        self.assertTrue(any('broken relative link' in error for error in errors))

    @unittest.skipUnless(os.environ.get('CHAOXING_TEST_BROWSER'), 'optional offline Chromium test')
    def test_offline_dom(self):
        from playwright.sync_api import sync_playwright
        answers = {**GOOD_ANSWERS, '101': False, '102': ['a<b & c', '中文']}
        fill, verify = build_fill(answers), build_verify(answers)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ['CHAOXING_TEST_BROWSER'])
            page = browser.new_page()
            page.route('**/*', lambda route: route.fulfill(content_type='text/html; charset=utf-8', body=SAMPLE_HTML))
            page.goto('https://mooc1.chaoxing.com/mooc-ans/mooc2/work/dowork')
            page.evaluate('''() => {
                window.addChoice = el => el.querySelector('.num_option').classList.toggle('check_answer');
                window.editors = {};
                window.UE = {getEditor: id => editors[id] ||= {
                    isReady: false, setContent(v) {this.value=v}, sync(){}, getContent(){return this.value}
                }};
            }''')
            self.assertEqual(json.loads(page.evaluate(fill))['bad'], 1)
            self.assertEqual(page.locator('.check_answer').count(), 0)
            page.evaluate('Object.values(editors).forEach(e=>e.isReady=true)')
            self.assertEqual(json.loads(page.evaluate(fill))['choice'], 2)
            self.assertEqual(json.loads(page.evaluate(fill))['skipped'], 2)
            self.assertEqual(json.loads(page.evaluate(verify)),
                             {'total': 3, 'objOk': 2, 'fillOk': 1, 'mismatches': []})
            page.evaluate('window.UE = undefined')
            self.assertEqual(json.loads(page.evaluate(verify))['mismatches'][0]['qid'], '102')
            page.goto('https://example.org/')
            self.assertEqual(json.loads(page.evaluate(fill))['bad'], 1)
            browser.close()

    @unittest.skipUnless(os.environ.get('CHAOXING_TEST_BROWSER'), 'optional offline Chromium test')
    def test_combined_script_fills_and_verifies_in_one_page_execution(self):
        from playwright.sync_api import sync_playwright
        from scripts.build_combined_script import build_script as build_combined
        answers = {**GOOD_ANSWERS, '101': False, '102': ['a<b & c', '中文']}
        combined = build_combined(answers)
        self.assertNotIn('\n', combined)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ['CHAOXING_TEST_BROWSER'])
            page = browser.new_page()
            page.route('**/*', lambda route: route.fulfill(content_type='text/html; charset=utf-8', body=SAMPLE_HTML))
            page.goto('https://mooc1.chaoxing.com/mooc-ans/mooc2/work/dowork')
            page.evaluate('''() => {
                window.addChoice = el => {
                    const g = el.closest('.questionLi');
                    g.querySelectorAll('.num_option').forEach(s => s.classList.remove('check_answer'));
                    el.querySelector('.num_option').classList.add('check_answer');
                    g.querySelector('#answer' + g.id.slice('question'.length)).value =
                        el.querySelector('.num_option').getAttribute('data');
                };
                window.editors = {};
                window.UE = {getEditor: id => editors[id] ||= {
                    isReady: true, value: '', setContent(v){this.value=v}, sync(){}, getContent(){return this.value}
                }};
            }''')
            result = json.loads(page.evaluate(combined))
            self.assertEqual(result['fill']['choice'], 2)
            self.assertEqual(result['fill']['fill'], 2)
            self.assertEqual(result['fill']['missing'], 0)
            self.assertEqual(result['fill']['bad'], 0)
            self.assertEqual(result['verify'],
                             {'total': 3, 'objOk': 2, 'fillOk': 1, 'mismatches': []})
            browser.close()
