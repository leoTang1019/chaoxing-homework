# 浏览器自动化后端选择

这个 skill 不绑定某个 Agent 的浏览器工具。只要能从**已登录的目标页面**读取渲染后的 DOM，并在同一页面上下文执行 JavaScript，就能完成主要流程。

## 优先级

1. **宿主 Agent 原生浏览器自动化**：Playwright、Puppeteer、浏览器 MCP、CDP 或内置 `browser`/`page.evaluate` 工具。
2. **DevTools Console**：人工粘贴脚本，或用 PowerShell/UIA 在 Windows Edge 中辅助粘贴。
3. **另存完整网页 HTML**：用于解析题库、生成答案和导出，之后仍需回到页面完成填写与校验。
4. **纯桌面 UI 自动化**：只在没有 DOM/DevTools 能力时使用，可靠性最低。

## 方式 A：浏览器自动化（推荐）

要求：

- 使用用户已登录的浏览器配置或当前页签，不导出、不共享 cookie。
- 页面 URL 必须属于 `mooc1.chaoxing.com` 的目标 `work/dowork` 页面。
- 遇到验证码、登录失效或二次验证时暂停，让用户手动完成。

获取 DOM：

```js
const html = await page.evaluate(() => document.documentElement.outerHTML);
```

执行填充/校验脚本时，先由 Python 生成单行表达式，再在页面上下文求值：

```js
const fillResult = await page.evaluate(fillScriptText);
const verifyResult = await page.evaluate(verifyScriptText);
```

如果使用 CDP，调用 `Runtime.evaluate`，传入 `expression`，设置 `awaitPromise: true` 和 `returnByValue: true`，然后解析返回的 JSON 字符串。不要直接把脚本打印到日志中，尤其不要输出 cookie、token 或页面隐私数据。

## 方式 B：DevTools Console

适合宿主只有桌面操作能力、但浏览器允许打开 DevTools 的情况：

1. 切换到目标作业页，打开 DevTools Console。
2. 在页面 Console 执行 `copy(document.documentElement.outerHTML)`，读取剪贴板并保存为 `homework.html`。
3. 由 Agent 求解，用 Python 解析、校验并生成 `fill_homework.js` 与 `verify_homework.js`。
4. 把生成的一行脚本粘贴到 Console 执行，读取 `copy(...)` 返回的 JSON 统计。
5. 校验通过后再暂存或提交。

DevTools 弹出“不要粘贴代码到控制台”的自检提示时，让用户按页面提示手动确认；不要尝试绕过。

### Windows Edge 辅助脚本（可选）

`scripts/run_edge_console.ps1` 只处理“前台化 Edge、选择 Console、粘贴脚本、读取剪贴板结果”。它默认匹配中英文标签，也可以通过参数覆盖：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_edge_console.ps1 `
  -ScriptPath fill_homework.js `
  -ConsoleTabNames @('控制台', 'Console') `
  -PromptNames @('控制台提示', 'Console prompt')
```

关键点：

- 用 `SwitchToThisWindow` / `SetForegroundWindow` 把目标 Edge 窗口切到前台，并确认 `GetForegroundWindow()`。
- 通过 UIA 查找顶层 `TabItem`（`BoundingRectangle.Y < 400`）并选择 Console，避免选中底部抽屉里的同名 Console。
- 找到 Console 输入框后 `SetFocus()`，粘贴单行脚本并回车。
- 若尚未打开 DevTools，可加 `-OpenDevTools`；若已打开则省略此参数。
- 失败时让用户手动完成粘贴，不要盲目发送按键。

## 方式 C：保存“网页，全部”

这是只读解析的可靠回退方案，尤其适用于 `aria-hidden="true"` 导致 UIA 读不到题干、或 UEditor iframe 不在可访问性树中的页面：

1. 将目标浏览器窗口切到前台。
2. 发送 `Ctrl+S`，选择“网页，全部”，把完整 HTML 保存为工作区中的 `homework.html`。
3. 运行 `parse_chaoxing_html.py`。

注意：保存的 HTML 含课程内容和账号相关页面信息，只能本地处理，不要提交到 Git。

## 方式 D：纯桌面 UI 自动化

仅作为最后手段。UI 自动化通常无法读取完整题干、隐藏选项值和 UEditor 内容，所以必须配合完整 HTML 保存或 DevTools 才能做题。若页面操作需要验证码、账号确认或权限弹窗，停止并把控制权交还用户。

## 结果判定

- 不能只看右侧答题卡变色或统计数字。
- 必须执行 `build_verify_script.py` 生成的脚本，并确认 `mismatches` 为空、`objOk + fillOk == total`。
- 暂存后刷新一次页面，确认答案已持久化。
- 提交只在用户明确授权后执行，提交成功后不要重复提交。

