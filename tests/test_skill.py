import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_pipeline import GOOD_ANSWERS, SAMPLE_HTML, build_fill, build_verify
from scripts.chaoxing_wizard import run_pipeline
from scripts.install_skill import TARGETS, install, install_at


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
        self.assertEqual(len(list(self.output.iterdir())), 2)
        text = result['questions_txt'].read_text(encoding='utf-8')
        self.assertIn('B. 任务在角色间流转', text)
        self.assertNotIn('data=', text)
        self.assertNotIn('current=', text)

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
                         {'LICENSE', 'SKILL.md', 'README.md', 'requirements.txt', 'scripts', 'references', 'agents'})
        result = subprocess.run([sys.executable, str(skill/'scripts/chaoxing_wizard.py'),
                                 '--html', self.html.name, '--answers', self.answers.name,
                                 '--output', self.output.name, '--no-export'],
                                cwd=self.root, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('已提取 3 题', result.stdout)
        self.assertEqual(len(list(self.output.glob('*.js'))), 2)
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
