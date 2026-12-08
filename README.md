# AI4Robot 论文阅读

面向机器人研究的公开论文阅读沙盒：找到论文、理解问题与方法、交给 Zotero 精读，再留下自己的理解。

**GitHub Pages 网页地址：https://zhd0427.github.io/ai4robot-reading/**

## 网页怎么用

1. 打开网页，体验三篇来自 arXiv 官方元数据的示例，或用 OpenAlex / Crossref 在线检索。
2. 点「打开原文」查看论文。需要中文概括、研究问题、方法和概念流程时，填写自己的 DeepSeek API Key，再点「AI 分析」；也可复制提示词到常用 AI 工具。
3. 点「导入 Zotero · RIS」下载条目信息，在 Zotero「文件 → 导入」中选择并确认分类。PDF 链接会写入 RIS，但这不保证 Zotero 自动下载 PDF；在原文页面使用 Zotero Connector 可选择分类并保存可用 PDF。
4. 在「留下自己的理解」写下问题、方法、判断和证据，保存到本浏览器，或导出 Markdown。

## GitHub Pages 部署

`docs/` 是无需安装依赖的静态网页，GitHub 仓库 Settings → Pages 使用 `main` 分支的 `/docs` 目录。后续更新这些文件后，GitHub 会重新部署。首次部署或更新可能需要数分钟。

本地预览：`python -m http.server 8080 --bind 127.0.0.1 --directory docs`，然后打开 `http://127.0.0.1:8080`。此地址仅用于本机测试；分享给他人请使用上方 `github.io` 地址。

OpenAlex 与 Crossref 检索由浏览器直接访问官方接口。arXiv 官方 API 缺少浏览器跨域许可，因此 Pages 版提供原文/外部检索入口及固定示例，不声称直接在线查询 arXiv API。示例采集时间在页面显示，不会自动刷新。网络、服务额度或跨域策略变化时会显示错误，保留已有阅读内容。

## 数据与模型

- API Key 仅保留在网页内存中，只发往 `https://api.deepseek.com/chat/completions`；不写入 GitHub、localStorage、Cookie 或公开配置。浏览器刷新后需重新填写。AI 调用使用访客自己的账户额度。
- 点击「AI 分析」才发送当前论文的公开标题、摘要与来源链接。笔记不会发送给模型。
- AI 结果仅基于标题和摘要，明确标记待核实。流程为概念示意，不是原文框图；不宣称全文/PDF 页码分析。
- 笔记保存在各自浏览器的 localStorage，不共享、不云同步。清理站点数据会删除笔记，请及时导出。GitHub Pages 无个人账号及服务器数据库。
- 此仓库仅包含公开阅读代码与公开论文元数据，没有个人数据库、私人笔记、PDF、模型权重或秘密。

## Python / Streamlit 版本

根目录 `app.py` 保留独立 Streamlit 版本。创建虚拟环境，执行 `python -m pip install -r requirements.txt`，再执行 `python -m streamlit run app.py`。

Streamlit 版本支持 arXiv / OpenAlex 检索，笔记保留在当前会话。Python 服务需要本地运行或单独的 Python 托管平台；GitHub Pages 运行的是 `docs/` 网页版本。

## 验证

无需第三方 Node 依赖：`node --test tests/pages.test.mjs`。

测试覆盖元数据解析、链接协议安全、提示结果校验、RIS、中文笔记导出、示例数据、限额与网络错误、超时。真实网络检查与未验证项见 `reports/GITHUB_PAGES_DEPLOYMENT.md`。
