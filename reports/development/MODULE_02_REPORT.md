# Module 02 论文搜索验收记录（2026-12-08）

## 已实现与验证

- arXiv 官方 Atom API，手动搜索，保存元数据、原文及 PDF 链接；以无版本 arXiv ID 去重，保留较新版本及用户收藏、状态和笔记。
- 本地关键词、1/7/30 天、收藏、研究方向筛选。方向采用 config/paper_keywords.json 中可编辑关键词规则，可能漏判或误判。
- 网络请求超时、有限重试；单进程内串行、至少 3 秒间隔、5 分钟内存缓存。失败不写数据库。
- 首次升级使用 SQLite 在线备份；测试检查备份数据和 integrity_check，未执行对生产库的覆盖恢复。

## 证据

- ` .\.venv\Scripts\python.exe -m unittest discover -s tests -v`：7 项通过，0 失败；临时数据库及模拟 feed，包括离线、筛选、版本与备份。
- ` .\.venv\Scripts\python.exe -m pip check`：无依赖冲突。
- 实际 arXiv 查询 `robot manipulation`，获取 3 条；使用临时数据库重复导入，3 条唯一记录，收藏和中文笔记保持。真实查询未写入用户数据库。
- Streamlit AppTest 首页及论文页面各 0 异常，临时数据库。
- 启动临时服务于 127.0.0.1:18501，`/_stcore/health` 返回 HTTP 200 `ok`，随后停止。并非默认端口可用性测试。

## 未通过或未验收

- 缓存与节流只覆盖单进程，不适合多服务实例；不应并行运行多个采集服务。
- 尚未做真实浏览器逐项交互、真实服务重启后状态、生产数据备份恢复、实际链接逐项打开测试。
- 暂无中文 AI 总结、手动总结提示词、Zotero 接入；仅展示 arXiv 原始摘要。方向关键词配置需手动修改 JSON。
- 此记录不能视为全部 Module 02 验收门槛均通过。

## OpenAlex 扩展（2026-12-08）

已提供来源选择、OpenAlex 关键词搜索、元数据及可用摘要和开放 PDF 链接，使用 OpenAlex 工作标识去重；没有摘要或 PDF 时显示为空。网络失败不会覆盖旧数据，限额错误不显示 API key。可选 OPENALEX_API_KEY 环境变量，默认无需密钥；本机真实无密钥查询 `robot manipulation` 返回 3 条，仅查询未写入用户数据库。

` .\.venv\Scripts\python.exe -m unittest discover -s tests -v`：10 项通过；包括模拟元数据、持久化、限额与密钥脱敏。Streamlit AppTest 来源切换无异常。

未完成：跨 arXiv/OpenAlex 的 DOI 或版本关联及合并（相同论文可能出现两条）；尚未验收真实浏览器交互、搜索结果分页、服务重启、跨来源统计去重。OpenAlex 与 arXiv 类型和版本信息未建立对应关系。未实现 Crossref、Zotero 或 AI 总结。

## DOI 跨来源关联（2026-12-08）

现提取 arXiv Atom 的 DOI 和 OpenAlex DOI；规范化后仅在 DOI 完全相同时双向显示关联来源，保留两条记录、各自笔记和原始链接；不按标题自动关联，也不判断正式版本与预印本的关系。已有 OpenAlex 的 DOI 链接在迁移时可补入索引；已有 arXiv 记录须重新采集才能获取 DOI。无 DOI 或 DOI 不同的同一论文可能无法关联。首页统计仍按记录计数，不是跨来源论文数。

数据库从 v1 升至 v2 前 SQLite 在线备份；临时库模拟迁移、备份完整性与笔记保留通过。自动测试 13 项通过，Streamlit 空库页面 AppTest 无异常。关联测试使用模拟数据，未进行真实跨来源配对或真实浏览器验收；不会合并记录或同步用户状态。

## 手动初筛与 Zotero 只读入口（2026-12-08）

论文卡可生成并下载 Markdown 提示词，仅包括选中条目的题目、作者、摘要和链接；用户自行复制发送，程序不发给 AI 服务。未提供摘要时明确提示。

论文页面增加按关键词查询本机 Zotero API 的只读入口，展示个人文献条目题目、作者、日期、DOI 和可复制的 zotero:// 条目链接。不自动连接、不写 Zotero，不读取 PDF 或批注，不自动匹配或保存关联。需 Zotero 开启并允许本机 API；Zotero 运行在工作台服务所在机器。当前机器未发现运行中的 Zotero 进程与 23119 监听，本机实连不可用；不能宣称真实文献库读取通过。

` .\.venv\Scripts\python.exe -m unittest discover -s tests -v`：18 项通过，包含 Zotero 模拟响应、断网和只读 GET、提示词缺摘要。Streamlit AppTest 含测试论文的提示词展示与 Zotero 入口通过；真实浏览器交互和 Zotero 实连待验收。

## 2026-12-08 本次交付

保留 arXiv / OpenAlex、DOI 关联和原记录。实际一键刷新各返回 20 条。新增 RIS 导出，可让用户手动导入 Zotero；同 DOI 关联为模拟数据测试，首页仍按各来源记录计数。

验证命令：` .\.venv\Scripts\python.exe -m unittest discover -s tests -v`。完整环境和测试结果见 [总验收](ACCEPTANCE.md)。
