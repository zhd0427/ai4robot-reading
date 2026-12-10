# AI4Robot 验收记录

Windows · 2026-12-08。测试及采集均使用临时数据根。

| 检查 | 实际结果 |
|---|---|
| Python 环境 | 既有项目虚拟环境。新增固定版本 pypdf 7.3.0。pip check 无冲突 |
| 自动测试 | `.venv\Scripts\python.exe -m unittest discover -s tests -v`：34 通过，0 失败 |
| Windows 服务 | 本机 127.0.0.1:8501 临时启动，`/_stcore/health` 返回 HTTP 200 ok |
| 浏览器 | 隔离库、独立端口。首页统计、新闻详情与收藏反馈、理解图正文、日报切换周报通过 |
| 应用测试 | 10 个页面加载。新闻及仓库收藏、保存复现候选、新建笔记通过 |
| 真实批次 | query=lerobot。arXiv 20、OpenAlex 20、GitHub 15、The Robot Report 15、IEEE 30、NVIDIA 100。新闻 145 唯一记录、6 条日志。生成 Markdown 周报 |
| GitHub 文档 | 从公开 API 读取 huggingface/lerobot README，提取安装、数据、权重、评测四类线索 |
| 备份恢复 | 对真实用户库的只读备份副本完成 v1 → v4 迁移，原有记录数保留，原文件 SHA-256 不变。独立恢复副本可读写，未覆盖原库 |
| 隔离场景 | 模拟 RSS 坏源可继续，重复采集保留收藏，采集防重，日报不同日期与七日区间通过 |
| 外部设备 | SSH 固定命令和 ROS2 JSON 解析使用夹具。未对 Ubuntu/GPU 或 R1 Pro 执行外部探测 |
| 文献与模型 | PDF 双页测试只提取选中页，Zotero GET/笔记/批注和模型成功/失败用替身。当前 Windows 未发现 Zotero 运行；真实文献库与模型端点待验收 |

Windows 运行 `.\start.bat`，Ctrl+C 停止。Ubuntu 运行 `sh start.sh`，需独立 Python 3.13，实际 Ubuntu 启动待验收。调度入口默认关闭，备份与切换数据目录步骤见 README。每份模块报告保留了相关结果和限制。源码与旧数据库均留在原项目，Git 无初始提交，未推送。
