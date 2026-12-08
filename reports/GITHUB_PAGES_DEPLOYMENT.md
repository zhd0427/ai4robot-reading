# GitHub Pages 部署验收

日期：2026-12-08（北京时间）

## 本次范围

为公开论文阅读沙盒增加 `docs/` 静态网页，保留根目录 Streamlit 版本。GitHub Pages 源为 `main:/docs`。仅发布允许清单内的公开代码、测试和论文元数据。

网页包括：OpenAlex / Crossref 搜索；三篇 arXiv 示例；原文/PDF 链接；DeepSeek 手动触发分析与概念方法流程；复制提示词；Zotero RIS；本浏览器笔记与 Markdown 导出。

## 已完成验证

- `node --test tests/pages.test.mjs`：12 项通过，0 失败，0 跳过；部署后再次运行结果相同。
- `node --check docs/app.mjs` 和 `node --check docs/core.mjs`：通过。
- 真实 HTTP GET：OpenAlex 检索、Crossref 检索均返回 HTTP 200，响应含 `Access-Control-Allow-Origin: *`。
- arXiv 官方 API 返回三篇真实元数据：2303.04137、2406.09246、2307.15818；采集日期记录在 `docs/papers.json`。
- DeepSeek 官方端点 OPTIONS 预检返回 HTTP 200，允许 `https://zhd0427.github.io` 来源及 `authorization,content-type`。没有发送 API Key 或执行实际模型调用。
- arXiv API 没有返回跨域许可，因此网页不直接调用；Python 版本保留该采集器。

## 验收边界

- 浏览器工具在本次会话中曾因无法验证 URL 允许访问而强制停止。页面交互不能据此声称已经真实浏览器验收；本地逻辑测试与公开站点 HTTP 检查分开记录。
- 未使用真实 API Key 验证 DeepSeek 生成；格式和错误处理使用模拟测试。
- RIS 文本导出已测试；没有向访客本机 Zotero 直接写入，也未实际验收 Zotero 自动下载 PDF。
- 本浏览器笔记没有云同步；用户清理站点存储后需从导出文件保留记录。
- 公开网页仅覆盖阅读沙盒，不包含完整 AI4Robot 工作台、机器人连接或用户原始数据库。

## 部署记录

- 公开仓库：https://github.com/zhd0427/ai4robot-reading
- 已上线地址：https://zhd0427.github.io/ai4robot-reading/
- 发布内容提交：`2c761aaee168b04f4b39cc2a93cd6b160bcb1a5c`。
- GitHub Pages 配置：`main` 分支的 `/docs`；官方 Pages API 与最新构建 API 均返回 `built`，构建对应上述提交，无构建错误。
- 构建更新时间：2026-12-08 23:04:24（北京时间；API 原始时间 `2026-12-08T15:04:24Z`）。
- 公网真实 HTTP 检查：首页、`style.css`、`core.mjs`、`app.mjs`、`papers.json` 全部返回 200。HTML/CSS/JSON 类型正确，两个 `.mjs` 返回 `text/javascript`。
- 本记录更新仅补充验收证据；真实浏览器交互、真实模型调用和 Zotero 导入仍受上述验收边界限制。
