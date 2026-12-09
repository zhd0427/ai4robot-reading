# 完整工作台在线部署

在线和本机统一使用 `app.py`、`ui/workbench.css` 及全部服务。`cloud_app.py` 只设置公共运行模式后执行同一个入口，没有第二套页面。GitHub 保存源码，旧 GitHub Pages 静态阅读站退役。

## Streamlit Community Cloud

官方入口：https://share.streamlit.io/ 。登录并连接自己的 GitHub 后选择 Create app，填写：

| 配置 | 值 |
|---|---|
| Repository | `zhd0427/ai4robot-reading` |
| Branch | `main` |
| Main file path | `cloud_app.py` |
| Python | `3.13` |

不要将本机数据库、论文、笔记或密钥加入仓库或公共服务。发布后的真实地址以平台返回值为准；没有构建成功并检查健康端点之前，不把预想域名当作交付地址。

## 公共在线数据与模型

每个浏览器会话使用随机独立目录与 SQLite。侧栏可下载 JSON 工作区备份、向空工作区恢复。工作区数据包括论文状态、理解、复现任务及关联；不含 PDF 原件和模型密钥。刷新页面、WebSocket 会话失效或服务重启后可能无法找回该会话，请主动下载备份。当前没有账号登录、持久云盘或跨设备同步；不应把它作为唯一科研档案。

DeepSeek/OpenAI 兼容接口由访客在界面填写，密钥只留在当前服务端会话内存，明确点击生成才发送所选内容。公共模式不会使用服务端环境里的 LLM 密钥。默认允许 `api.deepseek.com`、`api.openai.com` 的 HTTPS 443 端点；管理员可通过 `AI4ROBOT_PUBLIC_MODEL_HOSTS` 更改明确允许的域名。本机模式仍支持本机模型端点。

线上不能直连访客电脑的 Zotero Local API。使用论文来源页的 Zotero Connector 选择分类和保存可获取 PDF，或下载 RIS。RIS 的 PDF 引用不保证附件自动下载。本机版保留现有直接导入与分类预览。

公共模式禁止 Zotero 回环请求和 SSH 探测，不连接 GPU 工作站或机器人。实验登记、离线日志与 ROS2 快照导入仍可用。

## 其他 Python 托管服务

提供 Dockerfile，适合支持 Docker 的服务。构建 `docker build -t ai4robot .`；运行 `docker run --rm -p 127.0.0.1:8501:8501 ai4robot`。容器内监听 `0.0.0.0` 供平台反向代理连接，本机启动脚本仍监听 `127.0.0.1`。平台可设置 `PORT`，健康检查为 `/_stcore/health`。容器不包含本机数据，使用非 root 用户。当前机器未安装 Docker，未声称完成容器构建验收。

## 长期个人工作台

本机现有数据仍由本机 `app.py` 使用。若未来要将自己的完整历史迁往持久云服务，需要单独配置受保护的访问入口、持久存储和备份策略，再显式迁移私有备份。不要把私人数据库直接放进公共访客实例。

官方资料：
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/develop/concepts/connections/connecting-to-data
