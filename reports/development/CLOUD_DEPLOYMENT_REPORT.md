# 统一 Python 工作台部署验收

日期：2026-12-09（Asia/Shanghai）。

## 目标与变更

旧 GitHub Pages 简化阅读页退役，GitHub 保存完整工程源码；本机 app.py 与云端 cloud_app.py 复用同一套 11 页界面及服务。

新增会话独立数据库、未绑定工作区时拒绝默认库访问、JSON 数据备份与仅空库恢复。在线模型仅使用访客显式配置，限制 HTTPS 域名，不读取服务器 LLM 密钥；底层禁止公共运行模式的 Zotero Local API 和 SSH。Zotero 使用 Connector/RIS 说明，本机直接导入保留。

提供精简直接依赖 requirements.txt，原本机完整依赖记录保留于 requirements-lock-local.txt。提供非 root Dockerfile、部署文档；没有改动现有虚拟环境或私人数据库。

## 可复现检查

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

正常本机权限运行：56 个测试通过，0 失败；pip check 无依赖冲突。

受限沙盒运行：55 通过、1 错误。唯一错误为原本机磁盘测试调用 shutil.disk_usage(Path.home()) 被沙盒拒绝访问（WinError 5）；同一测试正常本机权限通过，没有隐藏或跳过。

专项覆盖：公共模式 11 页 AppTest、两个访客数据库隔离、未绑定拒绝访问、JSON 中文及关联往返、拒绝覆盖、无效导入事务回滚、大小限制、模型端点与服务端密钥隔离、Zotero/SSH 无网络副作用。

## 真实与模拟边界

- 真实：Windows Python、现有依赖检查、本机测试运行。
- Streamlit AppTest：页面逻辑和表单检查，属于测试运行器，不等同于公网浏览器验收。
- 模拟：模型传输、Zotero、SSH；本次未使用真实 API Key、未连接设备。
- Docker：配置已提供，本机没有 Docker，未完成实际构建。
- 云托管：待创建服务并验证实际公网地址；GitHub 源码发布、旧 Pages 停用结果在完成后补记。

## 存储限制

公共访客工作区是会话级，没有账号或持久云存储。会话失效、刷新或服务器重启后可能无法找回，需下载 JSON 备份。备份不包含 PDF 文件和密钥。本机私人数据库不上传。长期私人部署还需受保护入口、持久磁盘和独立备份配置。
