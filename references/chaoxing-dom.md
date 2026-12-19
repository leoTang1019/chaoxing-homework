# 学习通作业页 DOM 与自动化参考

## 1. 页面结构

### 题目卡片

```html
<div class="padBom50 questionLi fontLabel singleQuesId"
     id="question406235439" data="406235439" typename="单选题"
     aria-label="题目 1. ">
  <h3 aria-hidden="true" class="mark_name colorDeep fontLabel workTextWrap">
    1.
    <span class="colorShallow">(单选题)</span>
    任务流转指的是?（        ）
  </h3>
  <input id="answertype406235439" type="hidden" value="0">
  <input id="answer406235439" type="hidden" value="A">
  <div class="stem_answer qtDetail">
    <div class="clearfix answerBg workTextWrap"
         onclick="addChoice(this);"
         qid="406235439" qtype="0" role="radio">
      <span class="num_option fl" data="B">A</span>
      <div class="answer_p"><p>手机刷机</p></div>
    </div>
    ...
  </div>
</div>
```

要点：

- `id` / `data` 为 `qid`；`typename` 是题型（`单选题`、`判断题`、`填空题`）。
- `h3.mark_name` 是题干，但带 `aria-hidden="true"`，UIA 的 TextPattern 看不到；必须从保存后的 HTML 或 DOM 读取。
- `answertype<qid>`：
  - `0`：单选题
  - `3`：判断题
  - `2`：填空题
- 选项 `span.num_option`：
  - `data`：题目内部/原始选项值（A/B/C/D，判断题为 `true`/`false`）。
  - 文本：页面上显示的字母。学习通会随机重排展示顺序，所以 `data="B"` 的元素可能显示成 `A`。
- 隐藏 `#answer<qid>` 保存的是内部 `data` 字母，不是显示字母。右侧答题卡和提交逻辑都读这个值。
- 判断选项示例：

```html
<div class="answerBg" qtype="3" qid="406235629" onclick="addChoice(this);">
  <span class="num_option" data="true">A</span>
  <div class="answer_p"><p>对</p></div>
</div>
<div class="answerBg" qtype="3" qid="406235629" onclick="addChoice(this);">
  <span class="num_option" data="false">B</span>
  <div class="answer_p"><p>错</p></div>
</div>
```

### 填空题

```html
<input id="answertype406235693" type="hidden" value="2">
<input name="tiankongsize406235693" type="hidden" value="1">
...
<textarea id="answerEditor4062356931" name="answerEditor4062356931"
          style="height: 30px; display: none;"></textarea>
<script>
  var editor1 = UE.getEditor("answerEditor4062356931", {...});
  editor1.addListener('contentChange', function() {
    loadEditorAnswerd(406235693, 2);
    answerContentChange();
  });
</script>
```

- UEditor 实际编辑器在 iframe 中，UIA 往往只暴露外层 `第1空`，看不到可编辑控件。
- 必须使用 UEditor API：`UE.getEditor(id).setContent(text)`，然后 `.sync()` 将内容写回隐藏 textarea。
- `syncAnswer(qid, type)` 会在保存/提交前对所有填空题调用 `editor.sync()`；主动同步更稳妥。

## 2. 页面自带函数与行为

- `addChoice(obj)`：
  - 若选项的 `.num_option` 已有 `check_answer`，再次点击会取消勾选。
  - 否则先清除同题其他 `.choice<qid>` 的 `check_answer`，再给当前选项加类、更新 `#answer<qid>`。
  - 结论：脚本里仅当目标选项尚未选中时才调用 `.click()`，避免把已答对的题取消。
- `answerContentChange()`：设置 `isContentChanged = true`。
- `loadAnswerSheet(qid, content)`：右侧答题卡编号添加/移除 `active`。
- `loadEditorAnswerd(qid, 2)`：检查填空题各空是否非空。
- `saveWork({silentSuccess:true})`：同步所有 UEditor 后 AJAX 保存，使用 `submitForm.serialize()`。
- `submitValidate()`：先 GET `/work/validate` 检查状态：
  - `status == 1`：账号异常。
  - `status == 2`：验证码（人工处理）。
  - `status == 3`：进入 `ready2Submit()`，检查所有题目并弹出 `workPop(...)` 确认提交。
- `confirmSubmitWork()`：序列化表单并 POST 提交；成功后调用 `submitStep()` / 关闭页面或跳转。

## 3. 控制台填充脚本关键代码

`build_fill_script.py` 生成的核心逻辑：

```js
(() => {
  const ans = { /* qid -> internal data / true|false / fill text */ };
  const stats = { choice: 0, fill: 0, skipped: 0, missing: 0, bad: 0 };

  for (const [qid, a] of Object.entries(ans)) {
    const g = document.getElementById('question' + qid);
    if (!g) { stats.missing++; continue; }
    const type = document.getElementById('answertype' + qid).value;

    if (type === '0' || type === '3') {
      const span = Array.from(g.querySelectorAll('.num_option'))
        .find(s => s.getAttribute('data') === a);
      if (!span) { stats.bad++; continue; }
      if (!span.classList.contains('check_answer')) {
        span.closest('.answerBg').click();
        stats.choice++;
      } else {
        stats.skipped++;
      }
    } else if (type === '2') {
      const values = Array.isArray(a) ? a : [a];
      let ok = true;
      values.forEach((v, idx) => {
        const editor = UE.getEditor('answerEditor' + qid + (idx + 1));
        if (!editor) { ok = false; return; }
        editor.setContent(v);
        editor.sync();
        stats.fill++;
      });
      if (ok) {
        loadEditorAnswerd(qid, 2);
        loadAnswerSheet(qid, values.join(' '));
      } else {
        stats.bad++;
      }
    }
  }

  answerContentChange();
  copy(JSON.stringify(stats));
  return JSON.stringify(stats);
})()
```

## 4. 填入后的 DOM 校验

在 DevTools Console 运行类似脚本，比只看答题卡更可靠：

```js
(() => {
  const ans = window.__expectedAnswers || {};
  const result = { objOk: 0, fillOk: 0, mismatches: [] };
  for (const [qid, a] of Object.entries(ans)) {
    const g = document.getElementById('question' + qid);
    const type = document.getElementById('answertype' + qid).value;
    if (type === '0' || type === '3') {
      const selected = Array.from(g.querySelectorAll('.num_option'))
        .filter(s => s.classList.contains('check_answer'))
        .map(s => s.getAttribute('data'));
      if (selected.length === 1 && selected[0] === a) result.objOk++;
      else result.mismatches.push({ qid, type, expected: a, actual: selected });
    } else if (type === '2') {
      const editor = UE.getEditor('answerEditor' + qid + '1');
      const raw = editor ? editor.getContent() : null;
      const text = raw == null ? null : raw.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim();
      if (text === a) result.fillOk++;
      else result.mismatches.push({ qid, type: 'fill', expected: a, actual: text, raw });
    }
  }
  copy(JSON.stringify(result));
  return JSON.stringify(result);
})()
```

把答案对象同时存到 `window.__expectedAnswers`，或在生成校验脚本时内联相同 `ans` 对象。预期 `objOk + fillOk == 290`，`mismatches` 为空。

## 5. Windows Edge 控制台自动化

### 窗口前台

仅 `SetForegroundWindow` 在 Windows 上可能失败（前台锁）。可用：

```powershell
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WinFocus {
  [DllImport("user32.dll")] public static extern void SwitchToThisWindow(IntPtr hWnd, bool fAltTab);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
"@
[WinFocus]::SwitchToThisWindow([IntPtr]$hwnd, $true)
[WinFocus]::SetForegroundWindow([IntPtr]$hwnd) | Out-Null
```

若前台窗口仍不对，查明占用前台的窗口并最小化后重试，不要对用户文档窗口执行关闭或删除。

### DevTools 打开与 Console 定位

- 先将 Edge 切前台，再用 `SendKeys '{F12}'` 打开 DevTools。
- 通过 UIA 查找 `TabItem` 名称 `控制台`，且 `BoundingRectangle.Y < 400`（顶层 Console 标签在 DevTools 顶部；底部抽屉里的 Console 也可能同名但高度很小）。
- 对 TabItem 使用 `SelectionItemPattern.Select()` 切到 Console。
- 查找 `Edit` 名称 `控制台提示`（`ClassName=cm-content cm-lineWrapping`），调用 `SetFocus()`。
- `Set-Clipboard` 写入单行 JS，`SendKeys '^v'`，等待粘贴完成，再 `SendKeys '{ENTER}'`。
- 脚本里使用 `copy(JSON.stringify(result))`，执行完成后用 PowerShell `Get-Clipboard -Raw` 读取结果。
- DevTools 若弹出“不要粘贴代码到控制台”的自检提示，应让用户手动输入提示语确认；不要试图绕过。

## 6. 导出时的映射陷阱

学习通随机重排选项，因此：

- 解析阶段保留每个选项的 `{data, shown, text}`。
- 答案归属用 `data` 表示。
- 导出给用户时：
  - 展示选项按 `shown` 排序为 A/B/C/D。
  - 正确选项 = `options.find(o => o.data === answer)`。
  - 答案字母 = `correct.shown`（不是 `answer`）。
  - 答案内容 = `correct.text`。
- 判断题：`true` 映射 A/对，`false` 映射 B/错。
- 填空题：直接取答案文本。

## 7. 常见坑

1. **用 UIA TextPattern 读题**：题干 `aria-hidden="true"`，经常丢失。应保存完整页面 HTML 或读取 DOM。
2. **只看右侧答题卡**：填完后右侧数字变蓝只说明有非空答案，不代表答案正确；必须逐题验证。
3. **点击已选选项**：`addChoice` 会取消选中，批量脚本必须检查 `check_answer`。
4. **只改隐藏 input**：不会更新 UI/答题卡，也可能漏掉填空编辑器同步；优先调用页面函数或真实 DOM click。
5. **忽略选项重排**：导出答案字母错位，必须经 `data -> shown` 映射。
6. **重复提交**：提交请求成功后不要再次触发；先确认页面“未提交/已提交”状态。
7. **验证码/账号异常**：`/work/validate` 返回状态 1 或 2 时停止，交给人处理。
8. **自动保存与提交混淆**：`saveWork` 只暂存，不等于提交；用户未明确要求提交时不要点击提交。
