# 开源项目调研与采纳记录

调研时间：2026-12-19。Stars、许可证与维护状态来自 GitHub API 当日结果，会随时间变化。本文件记录设计参考，不表示复制了这些项目的代码或与之存在合作关系。

## 高星通用 Agent Skill 与浏览器项目

| 项目 | Stars | 许可证 | 值得借鉴的设计 | 本 Skill 的采纳 |
| --- | ---: | --- | --- | --- |
| [anthropics/skills](https://github.com/anthropics/skills) | 209.7k | 仓库级未标注，部分 Skill 自带 Apache-2.0 等许可证 | 标准 `SKILL.md`、渐进式披露、确定性脚本、以评测驱动改进 Skill | 保留短入口与按需参考资料；新增 `evals/` 和发布前结构质量门 |
| [obra/superpowers](https://github.com/obra/superpowers) | 340.6k | MIT | 用测试驱动和完成前验证约束 Agent，避免“看起来完成” | 继续用合成页面和离线浏览器测试校验填入、回读与安全边界，并增加失败场景测试 |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | 125.7k | MIT | 流程而非散文、反合理化表、非任意的验证证据、结构/触发/行为分层评测 | 在 `SKILL.md` 加入“防止跳过关键步骤”，在 `evals.json` 加入正负触发和行为场景 |
| [microsoft/playwright-mcp](https://github.com/microsoft/playwright-mcp) | 41.2k | Apache-2.0 | 结构化页面状态优于纯视觉猜测，明确浏览器会话与 URL 隐私策略 | 继续以完整 DOM、内部 `data` 和逐题回读为证据；浏览器说明禁止把截图当完整数据源，并要求保护 URL 与会话信息 |

`anthropics/skills` 的 `skill-creator` 建议把真实用户表达写入触发测试，区分结构校验和 Agent 行为评测。`addyosmani/agent-skills` 进一步展示结构、触发路由和行为三层的组合。本项目无法假设所有 Agent 都有统一的 headless 执行器，因此提供可手动或自动执行的 `evals/evals.json`，并把可自动运行的部分做成无第三方依赖的本地校验和单元测试。

## 学习通专项项目

| 项目 | Stars | 许可证 | 主要方向 | 是否适合直接采纳 |
| --- | ---: | --- | --- | --- |
| [chaolucky18/xuexitongScript](https://github.com/chaolucky18/xuexitongScript) | 4.7k | 未标注 | 自动刷课 | 不采纳。目标超出作业辅助边界，且许可证不明确 |
| [notnotype/xxt](https://github.com/notnotype/xxt) | 318 | GPL-3.0 | 从有权限的自测入口导出题库 | 不复制代码。仅借鉴“完整解析与待人工检查分开、部分结果使用明确状态”的报告设计 |
| [Han-maker-wp/xuexitong-cli-skill](https://github.com/Han-maker-wp/xuexitong-cli-skill) | 11 | MIT | 只读 CLI 与浏览器写入分离，提交权交给用户，带脱敏夹具测试 | 不复制代码。用于核对“只读提取和页面写入分离”“明确证据与人工提交”的方向 |
| [Yihe-ng/chaoxing-homework-review](https://github.com/Yihe-ng/chaoxing-homework-review) | 7 | MIT | 已完成作业的 AI 解析与 Word/Markdown 导出 | 证明复习资料是实际需求；仍保留离线完整 HTML 和授权填写，不自动登录采集 |
| [3462974075-jpg/chaoxing-homework-assistant](https://github.com/3462974075-jpg/chaoxing-homework-assistant) | 39 | NOASSERTION | Windows 绿色版、附件缺失暂停、可操作错误提示 | 不复制代码或引入桌面框架。借鉴“缺资料先暂停、错误给具体处理建议”的 fail-fast 原则 |

专项项目的高星集中在签到、刷课或绕过平台限制。它们与本项目授权的课程作业辅助、提交前确认和隐私边界不一致，因此不因 Stars 高而照搬功能。本仓库保持轻量 Agent Skill 形态，重点采用通用 Agent 工程项目的可验证性和渐进式披露实践。

## v1.3.0 的落地点

1. `extraction_report.json` 记录题量、题型、完整性、问题题号和错误码。仅解析模式发现缺题干、异常选项、重复 ID 或不支持题型时保留可用结果并返回退出码 2，避免把部分结果误报为完整导出。
2. `SKILL.md` 增加常见错误判断与对应动作，明确“校验通过”“生成脚本”“答题卡变蓝”和“用户说完成”分别能够证明什么。
3. 新增 `evals/evals.json`，覆盖触发边界、只读提取、部分结果、检查答案、导出、填写、明确提交、能力回退、预检失败、回读失败与验证码/页面注入。
4. 新增 `scripts/validate_skill_package.py`，离线检查 frontmatter、命名、版本、SKILL.md 行数、相对链接、评测结构和必需行为类别。
5. 所有专项功能继续遵守原边界：不绕过验证码、不刷课、不自动签到、不获取未授权账号数据，提交仍需明确授权。

## v1.4.0 的实测修正

DSH 桌面实测中，Agent 使用独立填入脚本成功写入 150 道选择题和 50 道填空题，统计为 `missing=0, bad=0`。之后为了再次粘贴 `verify_homework.js`，桌面工具遇到用户活跃、前台拒绝、图片输入不受支持和多次 60 秒超时。模型缺少明确的重试预算，持续更换按键与剪贴板方式，形成“作答完成但任务不结束”的体验。

v1.4.0 从流程和实现两处修复：

1. 向导新增 `run_homework.js`，同一页面执行内完成预检、填入和回读，一次返回 `fill` 与 `verify`，避免为了验证重复控制 Console。
2. `SKILL.md` 与 `browser-automation.md` 增加硬性失败预算。`USER_ACTIVE`、`FOREGROUND_DENIED`、模型不支持图片时立即停止；超时最多重试一次；累计失败三次或约 90 秒无推进就交接。
3. 交接必须保留已成功统计，说明未确认步骤，提供改用直接页面 JavaScript、手工运行验证脚本或由用户明确要求一次重试的具体选择。
4. 评测扩至 12 个行为场景，新增自动化失败预算和单次调用完成填入回读两项，并用离线 Chromium 验证合并脚本的真实 DOM 行为。
