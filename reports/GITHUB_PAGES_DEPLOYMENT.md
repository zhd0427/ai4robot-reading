# GitHub Pages 部署验收

日期：2026-12-08（北京时间）

## 本次范围

为公开论文阅读沙盒增加 `docs/` 静态网页，保留根目录 Streamlit 版本。GitHub Pages 源为 `main:/docs`。仅发布允许清单内的公开代码、测试和论文元数据。

网页包括：OpenAlex / Crossref 搜索；三篇 arXiv 示例；原文/PDF 链接；DeepSeek 手动触发分析与概念方法流程；复制提示词；Zotero RIS；本浏览器笔记与 Markdown 导出。

## 已完成验证

- `node --test tests/pages.test.mjs`：本地自动化测试，最终结果在部署记录中补充。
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

待 GitHub Pages 构建及公网 HTTP 验证完成后更新。
