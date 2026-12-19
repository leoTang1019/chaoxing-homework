# 多 Agent 适配说明

本 skill 以 Agent Skills 开放规范（`SKILL.md` 目录格式）为唯一规范源。Agent 的差异主要落在两处：

1. **Skill 发现路径**：把 `chaoxing-homework/` 放到对应 Agent 的 skills 目录。
2. **执行能力**：浏览器自动化、DevTools、剪贴板、桌面 UI 和 shell 能力不同，因此浏览器后端按需选择，见 [browser-automation.md](browser-automation.md)。

`agents/openai.yaml` 只是 Codex/ChatGPT 的可选展示元数据，其他 Agent 会忽略它，不影响 `SKILL.md`。

## 原生兼容的 Agent

截至 2026-12，Agent Skills 官方 Client Showcase 已列出的客户端包括下列工具。它们可以直接读取标准 `SKILL.md` 目录，无需改脚本。

| Agent | 个人/全局目录 | 项目目录 | 备注 |
| --- | --- | --- | --- |
| ChatGPT & Codex | `~/.codex/skills/` | `.codex/skills/` | 本项目原始目标 |
| Claude Code / Claude | `~/.claude/skills/` | `.claude/skills/` | 支持标准 Skill；Claude 专有 frontmatter 不使用 |
| GitHub Copilot / VS Code | `~/.copilot/skills/` 或 `~/.agents/skills/` | `.github/skills/`、`.claude/skills/`、`.agents/skills/` | `.agents/skills/` 是跨工具共享位置 |
| Cursor | 可用 `~/.agents/skills/` | `.cursor/skills/` 或 `.agents/skills/` | 目录可嵌套分组 |
| Gemini CLI | `~/.gemini/skills/` 或 `~/.agents/skills/` | `.gemini/skills/` 或 `.agents/skills/` | `.agents/skills/` 为兼容别名 |
| OpenCode | `~/.config/opencode/skills/` 或 `~/.agents/skills/` | `.opencode/skills/` 或 `.agents/skills/` | 同时兼容多种 Skill 路径 |
| Roo Code | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Factory | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Goose | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Amp | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Junie | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Kiro | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| OpenHands | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Hermes Agent | 以客户端设置为准 | 以客户端设置为准 | 可在 WSL/CLI 中调用本 skill |
| OpenClaw | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| TRAE | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |
| Mistral Vibe | 以客户端设置为准 | 以客户端设置为准 | 官方支持标准 Skill |

其他出现在 Agent Skills Client Showcase 中的客户端（如 Databricks Genie Code、Spring AI、Letta、Agno、pi、Qodo 等）同样可以读取标准 `SKILL.md`；只需按该客户端的 skills 目录或挂载方式放入本目录。

> 路径可能随客户端版本变化，安装前以对应官方文档为准。优先使用项目级 `.agents/skills/` 可以一次覆盖 Cursor、Copilot、Gemini CLI、OpenCode 等支持该共享目录的客户端。

## 需要适配层的 Agent

没有原生 Agent Skills 支持、或当前版本支持情况不确定的 Agent，可以通过薄适配层使用：

- **仅支持 `AGENTS.md` / 自定义规则 / workflow**：在规则文件中写明“当用户要求处理学习通作业时，读取 `<skill 路径>/SKILL.md` 并严格按其流程执行”，并确保该 Agent 能执行 Python 与浏览器操作。
- **支持 slash command / prompt 模板**：将 `SKILL.md` 作为命令内容或引用，不要复制脚本逻辑。
- **只有聊天窗口、没有文件或浏览器工具**：不适合直接执行完整流程；只能把本 skill 当作人工操作清单，或由外部脚本完成解析/导出。

适配时不要修改 `SKILL.md` 的核心流程；Agent 专属的浏览器调用方式放在宿主规则或 `references/browser-automation.md` 对应章节。

## 一键安装

仓库自带安装器，默认复制文件，避免 Windows 符号链接权限问题：

```bash
python scripts/install_skill.py --target codex
python scripts/install_skill.py --target claude
python scripts/install_skill.py --target agents
python scripts/install_skill.py --target copilot
python scripts/install_skill.py --target gemini
python scripts/install_skill.py --target opencode
python scripts/install_skill.py --target cursor --scope project --project-dir .
```

可用参数：

- `--scope user|project`：安装到个人目录或项目目录。
- `--force`：覆盖已有安装。
- `--link`：创建符号链接，便于从本仓库直接更新；失败时回退为复制。

手动安装时，只需把整个 `chaoxing-homework` 目录复制到上表对应位置，并保证目录名与 `name: chaoxing-homework` 一致。

## 能力要求速查

| 能力 | 是否必需 | 用途 |
| --- | --- | --- |
| 读写工作区文件 | 必需 | 保存 HTML、`questions.json`、`answers.json` 和导出文件 |
| 执行 Python | 必需 | 解析、校验、生成脚本、导出文档 |
| 页面 DOM 读取 | 必需 | 获取完整题干、选项 `data` 和填空元数据 |
| 页面脚本执行 | 填充时必需 | 调用 `addChoice`、UEditor API、页面保存函数 |
| 桌面鼠标/键盘或剪贴板 | 可选 | 在没有浏览器工具时操作 DevTools 或另存网页 |
| Windows + Edge | 可选 | 仅 `run_edge_console.ps1` 需要，可用其他后端替代 |

