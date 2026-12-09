# AI4Robot 科研工作台

本机与在线统一代码的机器人科研工作台。论文雷达支持 arXiv、OpenAlex、DOI 关联和摘要初筛，在「我的理解」中保存与论文关联的 Markdown 和理解图。其他页面提供 GitHub 资料核查、产业新闻、科研报告、复现计划、知识笔记、离线实验及计算节点状态。验收矩阵见 [ROADMAP.md](ROADMAP.md)。

在线入口为 `cloud_app.py`，它调用同一个 `app.py`，保留全部 11 个导航页面。GitHub 仅保存源码，旧静态阅读站退役。Python 托管配置、会话数据备份与 Zotero 环境差异见 [DEPLOYMENT.md](DEPLOYMENT.md)。在线访客工作区目前没有账号和持久云存储，请下载备份。本机启动和现有数据不变。

## 启动与停止

Windows 使用现有 `.venv`，运行 `.\start.bat`。新装环境选择 Python 3.13，并执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\start.bat
```

Ubuntu 克隆或复制源码后重建虚拟环境，使用 Python 3.13。Ubuntu 22.04 自带 Python 版本可能偏低，可使用独立安装的 Python，无须替换系统 Python 或 ROS2 Python。

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh start.sh
```

访问 http://127.0.0.1:8501 ，终端按 Ctrl+C 停止。端口被占用时，Streamlit 会报告冲突，可以先设置 `AI4ROBOT_PORT` 为其他端口。健康检查路径为 `/_stcore/health`。启动脚本默认只监听本机。

## 从首页选择使用入口

| 想做的事 | 从哪里开始 | 下一步 |
| --- | --- | --- |
| 看论文并写理解 | 论文雷达 | 搜索、展开论文、打开「原文与精读」。阅读全文后，在「我的理解」保存自己的读后结论 |
| 复现仓库 | GitHub 项目 | 搜索仓库、核查 README、保存候选，再打开复现任务。有关联论文时可选填 |
| 看行业进展 | 产业新闻 | 刷新公开订阅，按来源或日期筛选并收藏 |

### 论文的原文、精读与理解

1. 「论文雷达」按来源搜索，在卡片上看一句中文速览。打开「AI 分析 → 配置模型 API」，填写 OpenAI 兼容的完整 Chat Completions 地址、模型 ID 和 API Key，保存后可测试连接。网页配置仅用于当前会话的论文分析，测试只发一条固定消息。生成前会显示目标，确认后才会发送标题、摘要和可选公开 PDF 前 8 页的文字。需要核对原文时，可展开条目或导入 Zotero。
2. 卡片上点「导入 Zotero」，先选择要存放的 Zotero 分类。会显示完整分类路径，可在提交前点「在 Zotero 中查看所选分类」。确认后点「导入文献并保存 PDF」。同机 Zotero 10+ 必须正在运行，并在「设置 → 高级」启用本机 API。PDF 会从可直接访问的 HTTPS 来源下载，或使用你选的本机文件（上限 25 MiB）。Zotero 的一次性授权在多个附件写入步骤中可能多次提示。已匹配的文献会加入所选分类，保留此前的分类及已有 PDF；公开 PDF 无法访问时仍可保存书目并在同一张卡片补存。Windows 导入结束会尝试打开所选分类查看。RIS 保留在「论文详情、理解与复现 → 原文与精读 → 更多 Zotero 导入选项」。
3. 点击「我的理解 → 写这篇论文的理解」。新记录预先关联论文，可填写问题、方法、结果、自己的想法及证据页码。保存后，可以从论文详情再打开这条记录，或从记录返回原论文。
4. 同机 Zotero 启用本机 API 后，论文雷达里的「Zotero 文献库」可以按需查看笔记和批注。已有 Zotero 条目可以先手动关联到已保存论文，也能直接起草一条带 Zotero 链接的理解。参考 [Zotero Local API](https://www.zotero.org/support/dev/web_api/v3/local_api)。

### 论文与仓库如何衔接

- 论文详情的「复现路径」显示由摘要 GitHub 链接、或已核查的仓库 README 引用发现的线索。README 关联依据是明确 arXiv ID 或 DOI。点击「用此仓库建复现任务」会预填当前论文和仓库 URL。
- 还没有代码线索时，也可先为论文新建复现任务，之后填写找到的仓库。README 提到论文只是一条线索，仍需确认项目与论文的实际关系。
- 也可以从 GitHub 仓库开始，独立保存复现候选，或选一篇已保存论文关联。任务可记录仓库版本、环境、数据、阶段与评测，并导出 Markdown。任务详情可以返回关联论文。
- 「PDF 精读」处理本机 PDF，单次支持 1 至 10 页。文件上限为 20 MiB、300 页。扫描件需要先 OCR。模型端点需明确配置和逐次授权，默认使用手动提示词。

## 中文内容概览

论文、GitHub 项目和产业新闻在列表卡片上显示中文概览及来源。中文摘要按内容版本保存。原始标题、摘要或公开简介更新后，会先显示当前内容的关键词速览，避免呈现旧摘要。只有题目时会标明依据，不提供文章未给出的结果。配置并开启模型后，可从列表手动给本页最多八条生成详细中文摘要，发送前会显示目标服务并要求勾选。该流程仅使用公开收录字段，不发送 Zotero 笔记或本地 PDF。

## 采集与报告

新闻源在 `config/news_sources.json` 中启用或停用。默认启用 [The Robot Report](https://www.therobotreport.com/feed/)、[IEEE Spectrum Robotics](https://spectrum.ieee.org/feeds/topic/robotics.rss) 和 [NVIDIA Robotics Blog](https://developer.nvidia.com/blog/category/robotics/feed/)。工作台采集订阅元数据和短摘要。看「科研日报周报」可一键刷新、查看逐源结果和导出 Markdown。

默认没有定时任务。需要调度时，在 Windows 任务计划程序或 Ubuntu 的 cron 中，以当前用户、工作目录为工程目录、项目虚拟环境的 Python 为解释器，运行 `python -m services.workflow --refresh --days 1`。在任务环境中明确设置 `AI4ROBOT_SCHEDULE_ENABLED=1` 和正确的 `AI4ROBOT_DATA_ROOT`。标准输出为 Markdown，采集摘要写入标准错误和 SQLite，可按需重定向到私有文件。禁用对应任务或移除启用变量即可停止。采集租约拒绝重叠批次，异常中断的租约最多保留 30 分钟。

## 数据、备份与迁移

默认数据库为 `database/research.db`。以环境变量 `AI4ROBOT_DATA_ROOT` 指定独立的数据根目录。SQLite 只由一个工作台服务端持有。其他终端通过浏览器使用同一服务，避免共享写入或实时同步活跃数据库。首次升级会在数据库同目录写入 `.before-vN-*.bak`。原始数据库的迁移在启动后的第一次页面读取触发。

使用项目 Python 创建一致性备份：

```powershell
.\.venv\Scripts\python.exe -m services.backup 'D:\AI4RobotBackup\research-2026-12-08.db'
```

恢复先停止服务，用同一命令的 `--source` 指向备份，目标选择未使用的数据根下的 `database/research.db`。工具会校验完整性且拒绝覆盖。将 `AI4ROBOT_DATA_ROOT` 指向新目录启动并检查内容。迁移到 Ubuntu 时同样迁移备份和用户有意复制的附件，虚拟环境和凭据在目标机单独配置。

## 计算与机器人节点

远端浏览器访问建议在客户端使用 `ssh -N -L 8501:127.0.0.1:8501 user@workstation` 后访问本机地址。先独立核验目标 SSH 主机指纹。可使用可信 VPN 到达 SSH 服务。配置模板见 `.env.example`。

计算工作站探测使用固定命令读取主机名、根磁盘和 NVIDIA GPU 信息，保留严格主机公钥校验，沿用密钥或 SSH agent。仅在明确配置并点击探测时运行。实验页面支持导入历史 topic JSON。现场授权后，可在带 ROS2 Humble 的节点环境执行 `python -m nodes.ros2_snapshot --authorized-read-only` 导出图元信息，复制 JSON 回工作台。确认设备身份、DDS domain 与现场授权，使用只读图查询。实验页面区分离线、模拟、只读、影子和实机记录。Windows 工作台无需安装 ROS2。

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

[开发验收记录](reports/development/ACCEPTANCE.md) 列出真实端点、模拟测试与外部环境待验收项。
