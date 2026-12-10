# 统一 Python 工作台部署验收

日期：2026-12-09（Asia/Shanghai）。

## 目标与变更

旧 GitHub Pages 简化阅读页退役，GitHub 保存完整工程源码；本机 app.py 与云端 cloud_app.py 复用同一套 10 页界面及服务。

新增会话独立数据库、未绑定工作区时拒绝默认库访问、JSON 数据备份与仅空库恢复。在线模型仅使用访客显式配置，限制 HTTPS 域名，不读取服务器 LLM 密钥；底层禁止公共运行模式的 Zotero Local API 和 SSH。Zotero 使用 Connector/RIS 说明，本机直接导入保留。

提供精简直接依赖 requirements.txt，原本机完整依赖记录保留于 requirements-lock-local.txt。提供非 root Dockerfile、部署文档；没有改动现有虚拟环境或私人数据库。

## 可复现检查

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

正常本机权限运行：56 个测试通过，0 失败；pip check 无依赖冲突。

受限沙盒运行：55 通过、1 错误。唯一错误为原本机磁盘测试调用 shutil.disk_usage(Path.home()) 被沙盒拒绝访问（WinError 5）；同一测试正常本机权限通过，没有隐藏或跳过。

专项覆盖：公共模式 10 页 AppTest、两个访客数据库隔离、未绑定拒绝访问、JSON 中文及关联往返、拒绝覆盖、无效导入事务回滚、大小限制、模型端点与服务端密钥隔离、Zotero/SSH 无网络副作用。

## 真实与模拟边界

- 真实：Windows Python、现有依赖检查、本机测试运行。
- Streamlit AppTest：页面逻辑和表单检查，属于测试运行器，不等同于公网浏览器验收。
- 模拟：模型传输、Zotero、SSH；本次未使用真实 API Key、未连接设备。
- Docker：配置已提供，本机没有 Docker，未完成实际构建。
- 云托管：尚未创建并验证在线 Python 服务，没有可交付的公网工作台地址。

## GitHub 发布与旧站停用：实际核验

2026-12-09 已将完整源码发布到 `zhd0427/ai4robot-reading`，分支 `main`，源码提交 `0b88609add088821b749473a49ad6e2e1ae5baa7`。通过 GitHub REST 再次读取确认 84 个源码文件，包含 app.py、cloud_app.py、ui/workbench.css、services/cloud_runtime.py、requirements.txt 和 DEPLOYMENT.md。远端当前树中的旧 docs 静态站文件为 0；保留 Git 提交历史。

GitHub Pages 配置已删除。实际核验 Pages API 返回 HTTP 404，旧站 `https://zhd0427.github.io/ai4robot-reading/` 返回 HTTP 404。此地址已退役，不再作为分享链接。

本机云入口临时监听 18501，首页和 `/_stcore/health` 均返回 HTTP 200，健康正文为 ok；测试进程已停止。这仅是本机启动验收。

没有上传私人数据库、PDF、笔记或密钥。公开报告不包含私人数据库的校验值。

## 当前托管阻塞及接续

已准备 Streamlit Community Cloud 部署源：仓库 `zhd0427/ai4robot-reading`，分支 `main`，入口 `cloud_app.py`，Python 3.13。

本次浏览器清单显示托管标签页标题为 Sign in · Streamlit；两次尝试绑定该标签页分别在 30 秒、60 秒后超时并重置运行时，未能读取当前登录状态或创建服务。未绕过登录、OAuth 或权限要求。当前没有平台创建成功、构建日志或公网健康检查的证据。

接续需在 `https://share.streamlit.io/` 完成托管账号登录及必要的 GitHub 授权，然后使用上述仓库、分支、入口创建应用。以平台实际分配的地址为准，完成构建并验证首页、健康端点及关键页面后，才能标记公网部署完成。源代码准备、单元测试和旧站退役均已完成。

## 存储限制

公共访客工作区是会话级，没有账号或持久云存储。会话失效、刷新或服务器重启后可能无法找回，需下载 JSON 备份。备份不包含 PDF 文件和密钥。本机私人数据库不上传。长期私人部署还需受保护入口、持久磁盘和独立备份配置。
