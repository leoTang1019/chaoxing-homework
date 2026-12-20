# 通用 Agent 适配说明

本 Skill 用标准的 `SKILL.md` 目录格式分发，执行说明不依赖某个模型、Agent 品牌、工具名或专用插件。只要宿主能让模型读取 `SKILL.md` 及其引用文件，并按实际可用的工具执行命令、读写文件或操作页面，就能使用。

核心约定：

1. `SKILL.md` 是唯一流程入口。其他 Agent 专属文件都是可选的，缺失时不应影响执行。
2. `scripts/` 通过标准命令行参数工作，不依赖某个 Agent 专有工具。
3. `references/` 按需加载，不要求宿主支持特殊提示注入、动态上下文、Hook 或 MCP。
4. Agent 在运行时发现自己的能力，不能把示例里的工具名当成硬依赖。
5. 不在代码中写死模型供应商接口、密钥或账号配置。

## 客户端发现方式

不同客户端对 Skill 目录和调用符号的支持会随版本变化。下面列出常见入口，路径均为相对用户主目录或当前项目。无法确定版本时，以当前客户端文档为准；仍无法确认时使用通用 `--skills-dir` 安装方式。

| Agent | 用户级 skills 目录 | 项目级 skills 目录 | 显式调用或发现方式 |
| --- | --- | --- | --- |
| Codex / ChatGPT | `~/.codex/skills/` | `.codex/skills/` | `$chaoxing-homework`，或按描述自动发现 |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` | `/chaoxing-homework`，或按描述自动发现 |
| DeepSeek Harness（DSH） | `~/.dsh/skills/` 或 `~/.agents/skills/` | `.dsh/skills/` 或 `.agents/skills/` | 从技能列表选用，或按描述发现 |
| OpenCode | `~/.config/opencode/skills/` 或 `~/.agents/skills/` | `.opencode/skills/` 或 `.agents/skills/` | `@chaoxing-homework`，或按描述发现 |
| GitHub Copilot / VS Code | `~/.copilot/skills/` 或 `~/.agents/skills/` | `.github/skills/`、`.agents/skills/` | 按客户端的 Skill 选择方式 |
| Cursor | 可使用 `~/.agents/skills/` | `.cursor/skills/` 或 `.agents/skills/` | 按客户端的 Skill 选择方式 |
| Gemini CLI | `~/.gemini/skills/` 或 `~/.agents/skills/` | `.gemini/skills/` 或 `.agents/skills/` | 按客户端的 Skill 选择方式 |

说明：

- DSH 文档定义的项目路径是 `.dsh/skills` 与 `.agents/skills`，用户路径是 `<dshHome>/skills` 与 `<agentsHome>/skills`。`dshHome` 默认读取 `DSH_HOME` 或 `~/.dsh`，`agentsHome` 默认读取 `DSH_AGENTS_HOME` 或 `~/.agents`。
- DSH 桌面 preset 可能提供桌面 CUA 而没有直接页面 JavaScript 或图像输入。先检查当前 preset 与模型能力。CUA 只按 [浏览器操作](browser-automation.md) 的最后手段使用；出现用户活跃、前台拒绝、模型不支持图片或超时时遵守失败预算，不反复控制桌面。
- OpenCode 同时兼容 `.opencode/skills`、`.claude/skills`、`.agents/skills` 以及对应全局目录。
- `.agents/skills/` 是多个支持该约定的客户端共享位置，适合已经把个人 Skill 放在同一目录的用户。具体覆盖范围随客户端版本变化。
- `agents/openai.yaml` 仅向 Codex/ChatGPT 提供显示名称、简介和默认提示。其他客户端可以忽略整个 `agents/` 目录。
- 显式调用符号由客户端提供，不是 `SKILL.md` 规范的一部分。用户直接说“使用 `chaoxing-homework` 处理学习通作业”同样能够触发；Agent 不应要求用户必须输入某个符号。

官方参考入口：

- Agent Skills 规范：https://agentskills.io/specification
- Claude Code Skills：https://code.claude.com/docs/en/skills
- OpenCode Skills：https://opencode.ai/docs/skills/
- DSH Skills：https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md

## 安装

仓库安装器支持常见客户端，也支持任意 skills 根目录。脚本会把 `chaoxing-homework` 文件夹安装到目标根目录下。

```bash
python scripts/install_skill.py --target agents
python scripts/install_skill.py --target codex
python scripts/install_skill.py --target claude
python scripts/install_skill.py --target dsh
python scripts/install_skill.py --target opencode
python scripts/install_skill.py --target copilot
python scripts/install_skill.py --target gemini
python scripts/install_skill.py --target cursor --scope project --project-dir .
```

任意客户端或自定义 Agent：

```bash
python scripts/install_skill.py --skills-dir "<客户端读取的skills根目录>"
```

例如，把 `<客户端目录>` 替换为实际路径：

```bash
python scripts/install_skill.py --skills-dir "/opt/my-agent/skills"
python scripts/install_skill.py --skills-dir "D:/Tools/MyAgent/skills"
```

常用参数：

- `--target <名称>`：安装到已知客户端目录。
- `--skills-dir <目录>`：安装到任意客户端读取的 skills 根目录，不能与 `--target` 同用。
- `--scope user|project`：仅用于 `--target`，选择用户级或项目级路径。
- `--project-dir <目录>`：项目级安装时的项目根目录。
- `--force`：覆盖已安装的旧版本。
- `--link`：创建指向仓库的符号链接，便于源码更新；不支持链接的环境请使用默认复制。

安装器只复制 Skill 包，排除工作区网页、题目 JSON、答案、脚本产物和导出文件。也可直接把整个 `chaoxing-homework/` 目录复制到客户端约定的 skills 根目录。

## 没有原生 Skill 发现能力

### 只能读取规则文件

支持 `AGENTS.md`、`CLAUDE.md` 或自定义系统规则，但不能自动发现 Skill 的 Agent，可以用薄规则接入。规则只需指向入口，不要把 `SKILL.md` 和脚本复制进规则文件。

~~~text
当用户要求处理学习通或超星作业时，先读取 <Skill绝对路径>/SKILL.md，并按其内容读取所需参考资料和运行脚本。使用你当前真实可用的工具完成任务。不要依赖不存在的工具，不要绕过登录或验证码，不要自动提交作业。
~~~

一次性聊天可直接使用：

~~~text
先读取 <Skill绝对路径>/SKILL.md，严格按其中的流程处理当前学习通作业。遇到浏览器能力差异时按文档选择可行后端；没有明确授权时不要提交。
~~~

### 接入自定义 Agent 框架

框架若自行实现 Skill 支持，最低需要：

1. 读取每个 Skill 目录的 `SKILL.md`，解析 `name`、`description` 等元数据。
2. 在合适的任务出现时把摘要展示给模型，让模型决定是否加载完整正文。
3. 加载正文时提供 Skill 根目录，使 `scripts/`、`references/` 等相对路径可解析。
4. 将模型当前真实提供的工具正常暴露给模型，让模型按能力选择，不需要模拟某个供应商的专有工具名。

框架既可以预加载完整 `SKILL.md`，也可以按需加载。后者能节省上下文。支持目录型 Skill 时不要递归把每个 `SKILL.md` 当成独立入口；完整的 `chaoxing-homework` 是一个 Skill，内部参考资料按正文指引读取。

## 能力协商与回退

Agent 的品牌不能决定它有哪些工具。每次运行按当前会话实际可见的能力选择：

| 能力 | 用途 | 没有该能力时如何处理 |
| --- | --- | --- |
| 文件读写 | 保存 HTML、题目、答案和导出文件 | 无法完成需要落盘的文件交付，说明具体缺失能力 |
| Python 或等价执行环境 | 解析、校验、生成脚本、导出 | 不手工伪造结果；让具备执行能力的 Agent 接手脚本部分 |
| 浏览器 DOM 读取 | 读取完整题干、选项内部值、题型和空数 | 让用户另存“网页，全部”并把完整 HTML 交给本地 Agent |
| 页面内 JavaScript 执行 | 填入选项、同步 UEditor、逐题回读 | 仅生成脚本和导出资料，明确尚未填入 |
| 桌面鼠标与键盘 | 操作客户端或 DevTools | 仅在没有更好后端时使用，并由用户处理安全提示 |
| 剪贴板 | 在 DevTools 中辅助传递脚本或结果 | 改用页面工具直接返回值或让用户手工复制 |

查找能力的常见来源包括宿主内置浏览器工具、当前打开的页面句柄、Playwright、Puppeteer、CDP、浏览器 MCP、桌面自动化或终端命令。名称和参数不同，Agent 应阅读当前工具说明后选择。完整后端选择见 [browser-automation.md](browser-automation.md)。

## 保持跨 Agent 兼容

新增功能时遵守以下边界：

- 流程入口只修改 `SKILL.md`，不要要求某家客户端独有的 frontmatter、斜杠命令或动态上下文语法。
- 脚本使用标准参数与退出码，不依赖某个 Agent 的临时变量、私有函数或消息格式。
- 浏览器自动化接口以“读取当前页 DOM”和“在目标页执行 JavaScript”为核心，不让流程绑定 `page.evaluate`、CDP 或某个 MCP 工具名。
- 不把会话 cookie、token、账号密码、验证码或已登录浏览器配置复制到产物中。
- 客户端专属说明放到本文件，避免污染通用流程。客户端没有某个可选能力时，仍应能够使用可用的降级路径。
- 验证时同时覆盖本地文件入口和安装后从其他工作目录调用的场景。
