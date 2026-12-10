# AI4Robot 科研工作台

本机与在线统一代码的机器人科研工作台。论文雷达支持 arXiv、OpenAlex、DOI 关联和摘要初筛，在「我的理解」中保存与论文关联的 Markdown 和理解图。其他页面提供 GitHub 资料核查、产业新闻、科研报告、复现计划、知识笔记、离线实验及计算节点状态。验收矩阵见 [ROADMAP.md](ROADMAP.md)。

在线入口为 `cloud_app.py`，它调用同一个 `app.py`。当前源码的本机和在线模式共用 10 个侧栏入口，覆盖论文阅读、GitHub 项目、复现计划、科研知识库、产业新闻、日报周报、实验管理和计算节点状态。论文精读从论文卡片进入 Zotero，复现任务可关联论文和仓库并记录版本、环境、命令、评测与结果。GitHub 仅保存源码，旧静态阅读站退役。Python 托管配置、会话数据备份与 Zotero 环境差异见 [DEPLOYMENT.md](DEPLOYMENT.md)。在线访客工作区目前没有账号和持久云存储，请下载备份。本机启动和现有数据不变。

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
| 看论文并写理解 | 论文雷达 | 搜索、导入 Zotero 精读，再在「我的理解」保存读后结论 |
| 复现仓库 | GitHub 项目 | 搜索仓库、核查 README、保存候选，再打开复现任务。有关联论文时可选填 |
| 看机器人动态 | 机器人资讯 | 刷新公开栏目，按国内／海外、政府／科研／行业筛选并收藏 |

### 论文的原文、精读与理解

论文雷达默认按机器人技术方向和关键词找论文。关键词留空时用所选方向的默认检索词，关键词检索同时查 arXiv 和 OpenAlex。方向按标题和摘要做多标签匹配，机械臂、人形等平台另列，匹配规则可能漏掉未在题摘出现的方向。「更多检索选项」可选择来源、期刊筛选或通过 Crossref 浏览 RA-L、T-RO、IJRR。

1. 点击「分析论文」查看方向、平台、匹配词和摘要原文片段。可选的「AI 简析与模型配置」在同一面板中，配置 OpenAI 兼容接口后可以生成研究问题、方法和验证三项说明。只有主动确认才发送题摘及所选公开 PDF 页文本。
2. 卡片上点「导入 Zotero 精读」，选择分类后导入文献和可用 PDF。也可以在导入入口下载 RIS，或选一个本机 PDF（上限 25 MiB）。同机 Zotero 10+ 需要在「设置 → 高级」启用本机 API，并允许请求。已匹配文献保留已有分类和 PDF；没有可下载的 PDF 时可先保存书目。导入后从卡片上的「在 Zotero 中精读」打开。
3. 点击「我的理解 → 写这篇论文的理解」。新记录预先关联论文，可填写问题、方法、结果、自己的想法及证据页码。保存后，可以从论文详情再打开这条记录，或从记录返回原论文。
4. 同机 Zotero 启用本机 API 后，论文雷达里的「Zotero 文献库」可以按需查看笔记和批注。已有 Zotero 条目可以先手动关联到已保存论文，也能直接起草一条带 Zotero 链接的理解。参考 [Zotero Local API](https://www.zotero.org/support/dev/web_api/v3/local_api)。

### 论文与仓库如何衔接

- 论文详情的「复现路径」有三个入口。先看论文摘要中的代码或项目链接，也可手动检查可访问的公开 PDF 前 10 页。线索不足时使用 GitHub 搜索，结果会标明 README 是否明确引用同一 DOI 或 arXiv ID。还找不到对应实现时，可下载 Agent 复现提示词并手动交给 Agent。
- 复现区列出机器人品牌和型号、外设、主机 CPU/GPU、内存/显存及系统/仿真环境。摘录标明来自论文哪个位置或仓库 README，缺失项显示待核实。新建任务会保留这份清单。
- 也可以从 GitHub 仓库开始，独立保存复现候选，或选一篇已保存论文关联。任务可记录仓库版本、环境、数据、阶段与评测，并导出 Markdown。任务详情可以返回关联论文。

## 中文内容概览

论文、GitHub 项目和产业新闻在列表卡片上显示中文概览及来源。中文摘要按内容版本保存。原始标题、摘要或公开简介更新后，会先显示当前内容的关键词速览，避免呈现旧摘要。只有题目时会标明依据，不提供文章未给出的结果。配置并开启模型后，可从列表手动给本页最多八条生成详细中文摘要，发送前会显示目标服务并要求勾选。该流程仅使用公开收录字段，不发送 Zotero 笔记或本地 PDF。

## 采集与报告

资讯源在 `config/news_sources.json` 中启用或停用。国内来源包括工信部、北京市经信局、上海交大自主机器人实验室、中科院沈阳自动化所和宇树科技，海外保留 The Robot Report、IEEE Spectrum Robotics 和 NVIDIA Robotics Blog。页面可按来源地区和类型筛选，采集来源面板可以打开各原始栏目。

工作台读取公开列表或 RSS/Atom 中的标题、原文链接、日期和可用短摘要。政府和科研机构的综合栏目经过机器人关键词筛选，可能漏掉没有明确提及机器人的资料。看「科研日报周报」可统一刷新、查看逐源结果和导出 Markdown。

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
