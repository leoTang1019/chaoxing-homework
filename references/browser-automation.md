# 通用浏览器操作与回退

本 Skill 不绑定某个 Agent 的浏览器工具。无论使用内置浏览器、MCP、CDP、Playwright、桌面自动化还是手工保存网页，只需要满足一个核心目标：读取已登录目标页面渲染后的完整 DOM，并在填写阶段把 JavaScript 执行在同一个目标页面上下文里。

## 先发现当前 Agent 的能力

开始前查看当前会话真实提供的工具与参数，不要只看 Agent 产品名称。常见能力包括：

- 浏览器页面工具：列出页面、读取当前 URL、读取 DOM 或 HTML、执行页面 JavaScript、点击和截图。
- 浏览器编程接口：Playwright、Puppeteer、Selenium、CDP 或其他驱动已登录浏览器的库。
- 浏览器 MCP 或桌面自动化工具：可以访问当前页面、控制鼠标键盘或打开 DevTools。
- 文件与终端能力：读写本地文件，运行 Python 和可选脚本。

工具名可能是 `browser`、`page`、`playwright`、`evaluate`、桌面控制或其他名称。按当前工具的参数说明适配，不要求存在示例中的固定名称。

## 后端优先级

1. **直接访问已登录页面的 DOM 并执行 JavaScript**：宿主浏览器工具、页面句柄或 CDP 最可靠。
2. **DevTools Console**：适合能控制桌面 UI 或有控制台的 Agent。若出现“不要粘贴代码”的自检提示，让用户手动确认，不尝试绕过。
3. **保存完整网页 HTML**：适合只做提取、校验或导出。填写仍需回到目标页面，可由有能力的 Agent 继续，或把生成脚本交给用户并明确说明尚未填写。
4. **纯桌面 GUI 自动化**：最后手段。截图和可访问性文本通常拿不到隐藏选项值、重复重排映射及未显示的 UEditor 内容。

## 失败预算与终止条件

浏览器控制必须能结束，不能因为一次成功填入就进入无限验证循环。开始操作前记住当前阶段的工具调用次数和错误类型：

| 观察到的错误或状态 | 最多动作 |
| --- | --- |
| `USER_ACTIVE`、用户最近输入、前台被用户占用 | 立即停止粘贴、键盘和鼠标路径，不重试。把控制权交还用户 |
| `FOREGROUND_DENIED`、无法将目标窗口切到前台 | 立即停止该窗口控制路径，不换另一套输入 API 绕过 |
| `MODEL_DOES_NOT_SUPPORT_IMAGES`、模型不支持图片输入、图片读取失败 | 不再调用截图或图片读取。已有结构化 DOM 能力时只用文本数据，否则停止该后端 |
| `NATIVE_TIMEOUT` 或其他超时 | 同一动作最多重试一次，并缩短等待。第二次仍失败即停止该动作 |
| 可访问性树未初始化或界面状态过期 | 最多重新读取一次；依然失败则停止，不继续循环截图/快照 |
| 剪贴板仍是脚本、Console 没有返回 JSON、输出无法解析 | 最多核对一次状态；仍无结果就按已有填入统计交接，不反复清空或粘贴 |

同一阶段满足任一条件就停止自动控制：同一个动作失败两次、浏览器控制累计失败三次、约 90 秒内没有实质进展、出现上表要求立即停止的状态。停止后保留已成功步骤的结果，明确标注后续未确认，并给出下节交接方式。不要声称仍有后台任务会自行完成。

## 直接操作页面

要求：

- 使用用户已登录的浏览器或用户明确授权的页面后端，不导出、不共享 cookie、token 或浏览器配置。
- 页面地址必须属于 `mooc1.chaoxing.com` 的目标 `work/dowork` 页面，并核对当前作业标题。
- 遇到验证码、登录失效、账号异常或二次验证时暂停，让用户处理后再继续。
- 不要只根据截图或可访问性文本猜测选项值。HTML 中的 `span.num_option[data]` 与页面显示字母可能顺序不同。

读取完整页面 DOM：

```js
document.documentElement.outerHTML
```

将内容保存为本次任务目录中的 `homework.html`。若浏览器工具直接返回字符串或对象，就使用其返回值。若工具只能通过页面脚本把结果放入剪贴板，可在 Console 使用 `copy(document.documentElement.outerHTML)`，再由 Agent 读取并保存。

执行填充和回读：

1. 先用本 Skill 的 Python 入口生成 `fill_homework.js` 和 `verify_homework.js`。
2. 在目标页面上下文执行填充脚本，取得 `stats`。不同宿主可能把返回值作为字符串、JSON 对象或 Console 输出返回。
3. 填充脚本会做整批预检。出现 `bad` 或 `missing` 时不要继续操作，按 `issues` 的题目 ID 检查页面与编辑器状态。
4. 在同一个页面上下文执行校验脚本，取得 `result`。只有 `mismatches` 为空且 `objOk + fillOk == total == 提取题数` 才算回读通过。

如使用 Playwright 一类页面对象，常见做法是 `page.evaluate(scriptText)`。如使用 CDP，可调用 `Runtime.evaluate`，传入脚本表达式，设置 `awaitPromise: true` 和 `returnByValue: true`，再解析返回的 JSON 字符串。如使用浏览器 MCP，则按该工具的页面脚本接口执行。以上只是实现示例，不是对宿主的硬依赖。

注意：生成的脚本会返回 JSON 字符串；在浏览器 Console 中若存在 `copy`，还会把结果放进剪贴板便于人工读取。日志中避免输出整页 HTML、Cookie 或含账号信息的 URL 参数。

## DevTools Console 回退

适用于 Agent 只有桌面操作能力、没有页面工具的情况：

1. 切换到已登录目标作业页，打开 DevTools 和 Console。
2. 保存完整渲染页面。可直接在 Console 运行 `copy(document.documentElement.outerHTML)`，再把剪贴板保存为 `homework.html`。
3. 由 Agent 求解、校验并生成脚本。
4. 优先在目标页面 Console 执行一次单行 `run_homework.js`，它会返回 `{fill, verify}`。仅在脚本生成策略明确要求拆分操作或首次执行失败后需要独立复核时，才分别执行 `fill_homework.js` 与 `verify_homework.js`。
5. 通过脚本返回值或 Console 输出核对统计。出现安全提示时让用户确认。无法取得完整回读结果时按失败预算停止，不继续反复粘贴。

Windows Edge 提供可选辅助脚本 `scripts/run_edge_console.ps1`，只负责把 Edge 切到前台、选择 Console、粘贴单行脚本并尝试读取剪贴板结果：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_edge_console.ps1 `
  -ScriptPath fill_homework.js `
  -ConsoleTabNames @('控制台', 'Console') `
  -PromptNames @('控制台提示', 'Console prompt')
```

它依赖 Windows、PowerShell、UIA 与 Edge，不是跨平台必需组件。没有这些能力时直接跳过或手工执行脚本，不要让整个流程因此失败。

### 控制权交接

桌面输入失败后，保留已经取得的 `fill` 统计。给用户的最小交接包含四部分：

1. 已知事实，例如“已填入选择题 150、填空 50，`missing=0`、`bad=0`”。
2. 未完成步骤，例如“逐题回读未确认，因此尚未暂存或提交”。
3. 一个可执行后备方案：改用具备页面 JavaScript 执行的 Agent，或在目标 Console 手工执行 `verify_homework.js` 并返回 JSON。
4. 若用户仍希望当前 Agent 重试，请其先停止操作电脑并明确说“重试一次”。这只授权一次新的尝试，不恢复连续自动重试。

不得将交接变成长篇日志。不要连续尝试多种剪贴板、原始键盘、鼠标和截图办法。若用户没有回应，任务应停在明确等待状态，而不是在后台继续调用工具。

## 保存完整网页

当 Agent 没有浏览器页面访问能力时，最简单可靠的手工回退是：

1. 用户在目标作业页按 Ctrl+S。
2. 保存类型选择“网页，全部”，保存为独立目录中的 `homework.html`。
3. 把文件交给可信的本地 Agent，只做提取、校验和复习资料导出时可以离线完成。

不要用截图或 UIA TextPattern 作为完整 DOM 的替代。题干可能带 `aria-hidden="true"`，隐藏 UEditor iframe 与选项 `data` 也常常不在可访问性文本中。

## 不同运行时的结果

- **有页面 DOM 与 JavaScript 执行能力**：可以完成提取、填写、回读，之后按授权暂存。
- **只有本地文件和终端**：可以完成解析、答案校验、脚本生成与资料导出，不能声称已填写页面。
- **只有截图或可访问性文本**：可以人工核对部分内容，但不得猜测隐藏字段，也不得标记为已完成填写。
- **没有文件或命令执行能力**：让用户把任务交给具备这些能力的 Agent，不要伪造生成文件。

不要只看右侧答题卡是否变蓝。必须逐题比较选中项的内部 `data`、填空题编辑器纯文本与 `answers.json`。暂存后先确认保存成功再刷新复核。提交仅在用户明确授权后进行，成功后不要重复提交。
