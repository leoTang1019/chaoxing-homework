---
name: chaoxing-homework
description: 处理学习通/超星（Chaoxing）作业页面，包括保存完整页面、提取题库、求解并填写单选题/判断题/填空题、逐题校验、保存或提交，以及导出带答案的复习题库。适用于 mooc1.chaoxing.com 的 work/dowork 页面；不用于绕过验证码、账号验证或未授权访问。
license: MIT
compatibility: 需要 Python 3.10+、beautifulsoup4、openpyxl、python-docx。浏览器操作依赖宿主 Agent 的浏览器或桌面自动化能力；Windows Edge 控制台脚本是可选回退方案。
metadata:
  author: Leo Tang
  version: "1.0.0"
---

# 学习通作业（Chaoxing Homework）

本 skill 只描述与 Agent 无关的作业处理流程。不同 Agent 的浏览器工具、命令执行和 Skill 发现路径，见 [references/agent-adapters.md](references/agent-adapters.md) 与 [references/browser-automation.md](references/browser-automation.md)。

## 适用前提

- 用户已登录浏览器，目标作业页 `https://mooc1.chaoxing.com/mooc-ans/mooc2/work/dowork?...` 已打开。
- 用户明确要求“完成作业”时才填写答案；只有用户明确要求提交或确认提交后，才触发提交。
- 若只要求提取题库、预览或导出，不填写、不保存、不提交。
- 遇到验证码、账号异常、二次确认或权限提示时停止，让用户处理，不尝试绕过。
- 不根据选项位置猜测答案；每一题都要按题干和选项内容求解，并核对选项文本。

## 执行约定

- 下文脚本路径均相对本 skill 根目录。先确认 skill 根目录并记录为 `SKILL_DIR`，不要假设当前工作目录就是 skill 目录。
- 先检查宿主 Agent 可用能力：浏览器自动化/CDP、PowerShell 或其他 shell、文件读写、Python 依赖。
- 优先使用当前 Agent 原生的浏览器工具；没有浏览器工具时，再使用已登录浏览器的 DevTools、手工保存 HTML 或可选桌面自动化。
- 所有脚本只使用标准参数接口，不依赖某个 Agent 的专有工具名。

## 核心工作流

### 1. 获取完整渲染后的页面 HTML

按 [references/browser-automation.md](references/browser-automation.md) 选择最合适的后端。核心要求是拿到渲染后的完整 DOM，而不是 UIA 文本或截图：

1. 若宿主提供 CDP/Playwright/浏览器自动化，直接读取当前页面的 `document.documentElement.outerHTML`。
2. 若浏览器支持 DevTools Console，可在页面运行 `copy(document.documentElement.outerHTML)`，再从剪贴板保存为工作区的 `homework.html`。
3. 若只能操作桌面 UI，可将页面另存为“网页，全部”到工作区的 `homework.html`。Windows Edge 的 UI 自动化回退步骤见 [references/browser-automation.md](references/browser-automation.md)。

不要用 UIA `TextPattern` 或截图文字替代完整 DOM：题干带有 `aria-hidden="true"`，未显示的填空题 UEditor iframe 也不在 UIA 树中。完整 DOM 才包含全部题目、选项映射和隐藏字段。

### 2. 解析题目

在 skill 根目录运行：

```bash
python scripts/parse_chaoxing_html.py homework.html .
```

生成 `questions.json`（结构化题目）和 `questions.txt`（人工检查用）。检查题目数量、题型分布、qid 是否唯一、是否存在缺失。

页面结构要点（完整示例见 [references/chaoxing-dom.md](references/chaoxing-dom.md)）：

- 题目卡片：`div.questionLi`，`id="question<qid>"`，`typename` 为题型。
- 题型隐藏值：`#answertype<qid>`，`0` 单选、`3` 判断、`2` 填空。
- 选择题选项：`.stem_answer .answerBg`。内部 `span.num_option` 显示的是页面重排后的字母（A/B/C/D），但它的 `data` 属性才是题目原始选项值；隐藏输入 `#answer<qid>` 保存的是 `data` 值。
  - 必须用“选项文本”判断正确答案，再把答案存为该选项的 `data`。
  - 导出时要用 `shown` 把内部 `data` 映射回页面显示字母，否则会出现答案字母错位。
- 判断题：选项 `data` 为 `true`/`false`，页面显示 A=对、B=错，隐藏输入保存 `true`/`false`。
- 填空题：`input[name="tiankongsize<qid>"]` 给出空数；每个空的 UEditor 实例 id 为 `answerEditor<qid><1-based index>`，同步用的隐藏 textarea 同名。

### 3. 求解并构建答案文件

生成 `answers.json`，结构为 `{ "<qid>": { "answer": "...", "type": "choice|judge|fill" } }`，也接受 `{ "<qid>": "..." }` 或数组简写。

- 单选：值为内部 `data` 字母（通常是 A/B/C/D 中的某一个，不要假设总是 A）。
- 判断：值为 `true` 或 `false`。
- 填空：单个空可为字符串，多个空使用数组；值为简短、规范的关键词或短语，注意 `.hap`、`m4a`、`HarmonyOS`、`UIAbility` 等大小写和标点。
- 同一份作业内可交叉核对题目：例如单选题与填空题使用同一术语时，用它们确认填空措辞。

写完后必须执行结构化校验：

```bash
python scripts/validate_answers.py questions.json answers.json
```

要求：每道题都有答案；选择题答案属于该题的 `data` 集合；判断题答案只能为 `true`/`false`；填空题非空且数量与空数一致；没有未知 qid。

### 4. 批量填入页面

生成可直接粘贴到 Chrome/Edge DevTools Console 的单行脚本：

```bash
python scripts/build_fill_script.py answers.json fill_homework.js
```

执行方式取决于宿主 Agent：

- 浏览器自动化：在当前页面上下文执行 `fill_homework.js` 的脚本正文。
- 桌面 DevTools：将脚本粘贴到当前页面的 Console 并执行。
- Windows Edge：可选辅助脚本 `scripts/run_edge_console.ps1` 会自动前台化 Edge、选择 Console、粘贴并执行。

脚本使用页面自带逻辑，不要只修改隐藏 input：

- 选择题：定位目标 `data` 的 `.num_option`，只有目标项未选中时再点击父级 `.answerBg`。`addChoice()` 是切换语义，点击已选选项会取消选择。
- 判断题：同上，目标 `data` 为 `true`/`false`。
- 填空题：对每个空调用 `UE.getEditor("answerEditor"+qid+i).setContent(val)`、`editor.sync()`，随后调用页面提供的 `loadEditorAnswerd(qid,2)` 和 `loadAnswerSheet(qid,val)`。
- 脚本完成后调用 `answerContentChange()`；在 DevTools 中会通过 `copy(JSON.stringify(stats))` 返回统计，在自动化环境中直接返回 JSON 字符串。

填入后必须执行 DOM 校验，不要只看右侧答题卡是否变蓝：

```bash
python scripts/build_verify_script.py answers.json verify_homework.js
```

在当前页面上下文执行 `verify_homework.js`，预期 `mismatches` 为空，且所有答案题数等于 `questions.json` 中的题目数。校验时必须比较当前选中选项的 `data`、填空题 UEditor 的纯文本与 `answers.json`。

### 5. 保存与提交

- **暂存**：调用 `saveWork({silentSuccess:true})` 或点击“暂时保存”，等待成功；需要时刷新页面确认答案已持久化。
- **提交**：仅在用户明确要求提交或确认后执行。页面“提交”按钮调用 `submitValidate()`，随后请求 `/work/validate`：
  - `status=1`：账号异常，停止并让用户重新登录。
  - `status=2`：需要验证码，停止并让用户处理。
  - `status=3`：进入确认框 `确认提交？`；由用户确认后再点击确认框的“提交”。
- 提交有重复提交风险：请求前确认未提交；提交后等待并检查“已提交”状态或跳转结果，不要盲目重试。

### 6. 导出复习题库与答案

运行：

```bash
python scripts/export_chaoxing_review.py questions.json answers.json 课程名_复习题库与答案
```

生成同名 `.xlsx`、`.docx`、`.md` 三个文件：

- Excel 含说明、全部题目、单选题、判断题、填空题、答案速查。
- Word 适合打印/复习，附答案高亮与页码。
- Markdown 便于快速预览或导入其他工具。

导出规则：选项按页面显示顺序 A/B/C/D 排列；选择题答案字母使用正确选项的 `shown`，不是内部 `data`，同时给出正确选项文本；判断题显示对/错；填空题给出答案关键词。

## 依赖与脚本

- Python 包：`beautifulsoup4`、`openpyxl`、`python-docx`，见 `requirements.txt`。
- `scripts/parse_chaoxing_html.py`：从保存的 HTML 提取全部题目。
- `scripts/validate_answers.py`：校验题目与答案的完整性、格式和空数。
- `scripts/build_fill_script.py`：由 `answers.json` 生成 DevTools/自动化填充脚本。
- `scripts/build_verify_script.py`：由 `answers.json` 生成填入后的 DOM 校验脚本。
- `scripts/export_chaoxing_review.py`：导出 Excel / Word / Markdown。
- `scripts/run_edge_console.ps1`：Windows Edge 的可选 DevTools Console 辅助脚本。
- `scripts/install_skill.py`：按宿主 Agent 安装本 skill（可选）。
- DOM 选择器与边界情况：见 [references/chaoxing-dom.md](references/chaoxing-dom.md)。
- Agent 兼容与安装路径：见 [references/agent-adapters.md](references/agent-adapters.md)。
- 浏览器自动化后端选择：见 [references/browser-automation.md](references/browser-automation.md)。
