# Skill 评测

本目录参考 Anthropic `skill-creator` 的 `evals.json` 结构，并吸收 `addyosmani/agent-skills` 的结构、触发与行为分层思路。通用 Agent 没有统一的模型执行器，所以这里提供可移植的评测用例和离线质量门，不绑定某一家 CLI 或付费模型。

## 三层验证

| 层级 | 验证内容 | 是否离线 | 运行方式 |
| --- | --- | --- | --- |
| 结构质量门 | frontmatter、描述长度、相对链接、领域约束、评测 schema | 是 | `python scripts/validate_skill_package.py` |
| 代码行为 | 解析、答案校验、原子输出、安装目录、浏览器 DOM 填入与回读 | 是 | `python -m unittest discover -s tests -v` |
| Agent 行为 | 是否按用户意图只读、填写、暂存或提交，是否在异常时停止 | 随宿主 | 按下节在目标 Agent 中人工或自动评测 |

## 触发样例

`evals.json` 的 `trigger.positive` 覆盖学习通、超星、Chaoxing、提取、导出、检查、填写、暂存和明确提交。`trigger.negative` 覆盖签到、刷课、考试代答和无关任务，用来检查描述词是否过宽。

在不同 Agent 中测试时，分别用自然语言请求和不带调用符号的请求，确认 Skill 能按描述触发。不要只测试某个客户端专有的 `$`、`/` 或 `@` 语法。

## 行为用例

`evals.json` 包含 10 个行为场景。每个场景列出用户请求、期望结果和可观察的检查点。执行真实 Agent 评测时：

1. 为每次运行创建独立工作目录，只放入合成或脱敏网页，不使用真实账号数据。
2. 在相同模型、工具和权限条件下，比较加载本 Skill 与不加载本 Skill 的行为。
3. 按 `expectations` 检查最终回复、工具调用和生成文件。不能只凭回复声称完成。
4. 记录通过数、失败检查点、宿主 Agent 与版本。涉及真实页面写入的用例只在测试账号或明确授权的环境运行。

离线测试不调用任何在线学习通账号。浏览器 DOM 测试使用本仓库的合成 HTML 页面和本机可选 Chromium。
