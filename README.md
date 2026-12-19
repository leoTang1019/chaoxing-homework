# Chaoxing Homework Skill

一个遵循 [Agent Skills](https://agentskills.io/) 开放规范的学习通/超星（Chaoxing）作业辅助 Skill：从已登录的 `mooc1.chaoxing.com` `work/dowork` 页面提取题库、校验答案、批量填入、回读验证，并导出 Excel / Word / Markdown 复习资料。

本仓库的重点是**多 Agent 适配**：`SKILL.md` 不绑定 Codex、Claude Code 或其他特定工具；Windows Edge 控制台脚本只是可选后端。

> 仅用于用户本人已获授权的课程学习与复习。不要绕过验证码、登录验证、权限控制或平台限制；提交前必须由用户明确确认。请遵守所在学校与平台的使用规则。

## 特性

- 标准 `SKILL.md` 目录，可直接安装到任意支持 Agent Skills 的客户端。
- 解析学习通随机重排选项：区分内部 `data` 与页面显示字母，避免答案错位。
- 支持单选题、判断题、填空题（含 UEditor 多空填空）。
- 填写前校验 `answers.json`，填写后生成 DOM 回读校验脚本。
- 导出带答案的 `.xlsx`、`.docx`、`.md` 三种复习资料。
- 浏览器后端可替换：Playwright/CDP、DevTools Console、另存完整 HTML 或 Windows Edge 辅助脚本。

## 支持哪些 Agent

原生支持 Agent Skills 的客户端可以直接使用本仓库目录，包括：

- ChatGPT & Codex
- Claude Code / Claude
- GitHub Copilot / VS Code
- Cursor
- Gemini CLI
- OpenCode
- Roo Code、Factory、Goose、Amp、Junie、Kiro、OpenHands、Hermes Agent、OpenClaw、TRAE、Mistral Vibe 等

推荐优先使用跨工具目录 `.agents/skills/`（适用于支持该约定的客户端），或使用内置安装器安装到各自目录：

```bash
python scripts/install_skill.py --target codex
python scripts/install_skill.py --target claude
python scripts/install_skill.py --target agents
python scripts/install_skill.py --target copilot
python scripts/install_skill.py --target gemini
python scripts/install_skill.py --target opencode
python scripts/install_skill.py --target cursor --scope project --project-dir .
```

完整路径与适配方式见 [references/agent-adapters.md](references/agent-adapters.md)。

## 安装依赖

需要 Python 3.10+：

```bash
python -m pip install -r requirements.txt
```

## 快速开始

在已登录并打开目标作业页的浏览器环境中：

```bash
# 1. 保存完整渲染后的页面为 homework.html（方式见浏览器参考文档）
# 2. 解析题目
python scripts/parse_chaoxing_html.py homework.html .

# 3. 由 Agent 按题干和选项内容求解，生成 answers.json，然后校验
python scripts/validate_answers.py questions.json answers.json

# 4. 生成页面填充脚本与回读校验脚本
python scripts/build_fill_script.py answers.json fill_homework.js
python scripts/build_verify_script.py answers.json verify_homework.js

# 5. 在目标页面上下文执行 fill_homework.js，再执行 verify_homework.js
# 6. 用户确认后才暂存或提交

# 7. 导出复习题库
python scripts/export_chaoxing_review.py questions.json answers.json 课程名_复习题库与答案
```

`answers.json` 格式示例：

```json
{
  "406235439": { "answer": "B", "type": "choice" },
  "406235629": { "answer": "true", "type": "judge" },
  "406235693": { "answer": ["UIAbility"], "type": "fill" }
}
```

说明：仓库自带脚本不包含自动“猜答案”逻辑，答案应由使用本 skill 的 Agent 或用户根据课程内容求解，再经过结构化校验。

## 仓库结构

```text
chaoxing-homework/
├── SKILL.md
├── README.md
├── LICENSE
├── requirements.txt
├── agents/openai.yaml              # Codex 可选 UI 元数据
├── references/
│   ├── agent-adapters.md           # Agent 兼容矩阵与安装路径
│   ├── browser-automation.md       # 浏览器后端选择
│   └── chaoxing-dom.md             # 学习通 DOM 细节与陷阱
├── scripts/
│   ├── parse_chaoxing_html.py
│   ├── validate_answers.py
│   ├── build_fill_script.py
│   ├── build_verify_script.py
│   ├── export_chaoxing_review.py
│   ├── run_edge_console.ps1
│   └── install_skill.py
└── tests/test_pipeline.py
```

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

测试使用合成 HTML，不包含真实课程或个人信息。

## 隐私与安全

- `homework.html`、`questions.json`、`answers.json`、`fill_homework.js` 和导出的复习资料可能包含课程内容，不要提交到公开仓库。
- 不要把 cookie、token、账号密码写进脚本或 issue。
- 不开发、不提供验证码绕过、未授权访问或自动重复提交功能。
- 提交属于不可逆操作，必须由用户明确确认，并检查是否已提交。

## License

[MIT](LICENSE)

