# Module 05 开发状态：部分实现

摘要生成手动提示词、Zotero 本机只读搜索入口和个人理解图已部分实现。Zotero 未运行，真实连接未验收；PDF 解析、页码、批注同步和 AI provider 未实现。

验证：` .\.venv\Scripts\python.exe -m unittest discover -s tests -v`，24 项通过。隔离数据库；页面 AppTest 覆盖理解、GitHub、知识库、复现及实验入口。真实浏览器流程尚未验收。

## 2026-12-08 本次交付

双页 PDF 夹具验证指定页和提示词引用。模型成功/失败与明确同意用模拟接口验证。Zotero 本机查询、关联及笔记/批注读取使用替身；真实 Zotero 未运行。本机浏览器验证理解图渲染。

验证命令：` .\.venv\Scripts\python.exe -m unittest discover -s tests -v`。完整环境和测试结果见 [总验收](ACCEPTANCE.md)。

## 论文卡片 AI 分析

论文雷达保留一句中文速览，在卡片上新增「AI 分析」，展示研究问题、解决方法及基于文字绘制的方法示意图。可选择加入公开 PDF 前 8 页提取到的文字，未取得正文时回到摘要分析。Zotero 分类与 PDF 附件导入继续用于后续精读。

测试：`.\.venv\Scripts\python.exe -m unittest discover -s tests -q`，49 项通过。新增测试验证显式发送、未启用模型时的手动提示词及 PDF 失败后的摘要分析。Streamlit 本机健康检查返回 `ok`。分析结果使用模拟模型验收，本次未发起真实模型请求或 Zotero 写入。示意图依据所选文字，原图需要打开论文核对。
