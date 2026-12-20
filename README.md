# 学习通作业助手

一个可跨 Agent 使用的 Agent Skill。安装后，在浏览器里登录学习通并打开具体作业，直接对 Agent 说出需求即可。无需自己准备答案文件、打开开发者工具或输入命令。

Skill 只依赖标准的 `SKILL.md` 目录格式和 Agent 实际具备的能力，不绑定 Codex 专用工具。`agents/openai.yaml` 只是可选的 Codex/ChatGPT 展示元数据，其他 Agent 可以忽略。

## 支持的 Agent

| Agent | 支持方式 | 示例入口 |
| --- | --- | --- |
| Codex / ChatGPT | 原生 Skill | `$chaoxing-homework` 或直接描述任务 |
| Claude Code | 原生 Skill | `/chaoxing-homework` 或直接描述任务 |
| OpenCode | 原生 Skill | `@chaoxing-homework` 或直接描述任务 |
| DeepSeek Harness（DSH） | 原生 Skill | 在技能列表中选用 `chaoxing-homework`，或直接描述任务 |
| GitHub Copilot / VS Code | 支持 Agent Skills 的版本 | 按客户端方式选用 Skill，或直接描述任务 |
| Cursor | 项目 Skill 或共享 Agent Skills | 按客户端方式选用 Skill，或直接描述任务 |
| Gemini CLI | 支持 Agent Skills 的版本 | 按客户端方式选用 Skill，或直接描述任务 |
| 其他自定义 Agent | 标准 Skill 目录或通用接入规则 | 读取 `SKILL.md` 后执行，见下方说明 |

显式调用语法随客户端版本变化。无法确认时，直接用自然语言提到 `chaoxing-homework`，或告诉 Agent“读取指定目录里的 `SKILL.md` 并执行”。

## 直接说需求

下面的请求不依赖某个客户端的调用符号，任何能读取本 Skill 的 Agent 都可以处理。

- `使用 chaoxing-homework 帮我提取这份作业，只要题目。`
- `使用 chaoxing-homework 检查我做过的题，告诉我哪里可能有错，别修改页面。`
- `使用 chaoxing-homework 导出带参考答案的复习资料，不填写、不提交。`
- `使用 chaoxing-homework 帮我填好这份作业并核对，先别提交。`

支持单选、判断和多空填空。复习资料包含可筛选的 Excel、适合打印的 Word 和便于预览的 Markdown。答案由 Agent 根据题目整理，请核对不确定的题目。填写、暂存和提交是分开的操作，只有明确要求提交才会发起提交。

需要填入时，向导会生成一个优先使用的 `run_homework.js`。它在一次页面 JavaScript 调用里完成预检、填入和逐题回读，返回 `{fill, verify}`，不需要为验证再重复粘贴一次脚本。拆分脚本 `fill_homework.js` 和 `verify_homework.js` 仍保留，用于刷新后复核或故障诊断。

## 结果完整性

每次提取都会生成 `extraction_report.json`，记录总题数、题型分布、`complete` 状态和逐项 `issues`。命令行状态约定如下：

| 退出码 | 含义 | 使用者应做什么 |
| --- | --- | --- |
| `0` | 结构完整，文件已写出 | 按任务继续校验、填写或导出 |
| `2` | 已写出可用文件，但存在缺题干、异常选项或不支持题型 | 查看 `issues` 中的题号与错误码，只把已识别题目当作完整结果 |
| `1` | 没有生成可用结果 | 按错误提示修正文件、答案或运行环境后重试 |

只有格式和结构校验通过，不代表知识答案必然正确。真实页面是否填写成功，还要检查回读统计。

## 接入不同 Agent

### 支持 SKILL.md 自动发现

把完整的 `chaoxing-homework` 文件夹放入该 Agent 的 skills 根目录。常用路径：

| Agent | 用户目录 | 项目目录 |
| --- | --- | --- |
| Codex | `~/.codex/skills/` | `.codex/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| DSH | `~/.dsh/skills/`（可用 `DSH_HOME` 更改） | `.dsh/skills/` |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` |
| 多客户端共享 | `~/.agents/skills/` | `.agents/skills/` |

DSH、OpenCode 等客户端还会读取 `.agents/skills/`。完整目录、兼容路径和官方说明链接见 [Agent 适配说明](references/agent-adapters.md)。

仓库自带安装器，按目标 Agent 安装：

```bash
python scripts/install_skill.py --target agents
python scripts/install_skill.py --target dsh
python scripts/install_skill.py --target claude
python scripts/install_skill.py --target opencode
python scripts/install_skill.py --target codex
python scripts/install_skill.py --target cursor --scope project --project-dir .
```

不知道客户端目录，或客户端不在列表中时，指定它读取 `SKILL.md` 的任意 skills 根目录：

```bash
python scripts/install_skill.py --skills-dir "<你的Agent的skills目录>"
```

`--scope project` 会把 Skill 安装到当前项目。`--force` 覆盖旧版本。安装器只复制 Skill 包本身，排除本地网页、答案和导出文件。

### 不支持自动发现，但能读取指令文件

在该 Agent 的规则文件或系统提示中加入下面的规则，并把路径换成 Skill 的实际绝对路径。规则文件可以是 `AGENTS.md`、`CLAUDE.md` 或客户端自己的指令配置。

```text
当用户要求处理学习通或超星作业时，读取 <Skill根目录>/SKILL.md 及其引用的文档，使用你当前已有的工具严格按流程执行。不要假设不存在的工具，不要自动提交作业。
```

如果 Agent 只接受一次性提示，直接在请求前写“先读取 `<Skill根目录>/SKILL.md`，按其中步骤处理”。浏览器操作按 Agent 的实际能力回退，详见 [浏览器自动化](references/browser-automation.md)。

### 能力要求

宿主需能处理本地文件并运行 Python 3.10+。只提取题目需要 `beautifulsoup4`，导出另需 `openpyxl` 和 `python-docx`。读取页面需要浏览器 DOM 访问或本地 HTML，填写还需要在目标页面执行 JavaScript 的能力。只有聊天或截图的 Agent 仍可帮忙阅读，但无法可靠完成隐藏字段提取和页面填写。

开发者可运行以下离线检查：

```bash
python scripts/validate_skill_package.py
python -m unittest discover -s tests -v
```

触发样例和行为评测见 [评测说明](evals/README.md)。项目选型、高星参考与采纳边界见 [开源项目调研](references/ecosystem-review.md)。

## 遇到问题

| 情况 | 怎么做 |
| --- | --- |
| 找不到作业 | 打开能看到题干和选项的作业详情页，告诉 Agent 作业标题。 |
| Agent 读不到浏览器 | 在作业页按 Ctrl+S，选择“网页，全部”，把保存的 HTML 交给可信的本地 Agent。离线可提取和导出，填写需要连接原页面。 |
| 登录失效或出现验证码 | 在学习通页面自己完成验证，再告诉 Agent“继续”。不要发送密码或验证码。 |
| 找不到这个 Skill | 确认安装目录里有 `SKILL.md`，重新打开客户端或新建对话；或使用上方的通用规则读取入口。 |
| 已填入但 Agent 还在调用工具 | 这通常是回读阶段反复尝试桌面或 Console。告诉 Agent“停止重试，报告已填入统计和未确认项”。新版 Skill 对用户活跃、前台被拒绝、超时和不支持图片都设置了停止条件。 |

仅在本人获授权的课程中使用，遵守平台和学校规则。完整网页可能包含个人信息，请保存在私有目录，勿提交到公开仓库。

[MIT 许可证](LICENSE)
