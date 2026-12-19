# 学习通作业助手

这是一个 Agent Skill。安装后，在浏览器里登录学习通并打开具体作业，回到 Agent 聊天框说出你的需求即可。无需自己准备答案文件、打开开发者工具或输入命令。

## 第一次使用

在 Codex 输入 `$chaoxing-homework`，选中“学习通作业助手”，接着说一句话。也可以直接复制下面任意一条。

- `$chaoxing-homework 帮我提取这份作业，只要题目。`
- `$chaoxing-homework 检查我做过的题，告诉我哪里可能有错，别修改页面。`
- `$chaoxing-homework 导出带参考答案的复习资料，不填写、不提交。`
- `$chaoxing-homework 帮我填好这份作业并核对，先别提交。`

支持单选、判断和多空填空。复习资料包含可筛选的 Excel、适合打印的 Word 和便于预览的 Markdown。答案由 Agent 根据题目整理，请核对不确定的题目。填写、暂存和提交是分开的操作，只有明确要求提交才会发起提交。

## 遇到问题

| 情况 | 怎么做 |
| --- | --- |
| 找不到作业 | 打开能看到题干和选项的作业详情页，告诉 Agent 作业标题。 |
| Agent 读不到浏览器 | 在作业页按 Ctrl+S，选择“网页，全部”，把保存的 HTML 交给可信的本地 Agent。离线可提取和导出，填写需要连接原页面。 |
| 登录失效或出现验证码 | 在学习通页面自己完成验证，再告诉 Agent“继续”。不要发送密码或验证码。 |
| 找不到这个 Skill | 确认安装目录里有 SKILL.md，重新打开客户端或新建对话。 |

## 安装与维护

如果已经能选到该 Skill，直接开始使用。首次安装可将完整的 `chaoxing-homework` 文件夹放到 `~/.codex/skills/`，或让 Agent 在仓库根目录运行 `python scripts/install_skill.py --target codex`。其他客户端见 [适配说明](references/agent-adapters.md)。

宿主需能处理本地文件并运行 Python 3.10+。只提取题目需要 beautifulsoup4，导出另需 openpyxl 和 python-docx。浏览器读取、填写取决于宿主提供的能力。详细执行步骤见 [SKILL.md](SKILL.md)，开发者可运行 `python -m unittest discover -s tests -v` 进行离线测试。

仅在本人获授权的课程中使用，遵守平台和学校规则。完整网页可能包含个人信息，请保存在私有目录，勿提交到公开仓库。

[MIT 许可证](LICENSE)
