"""Explicit hosted mode, context-local storage and provider restrictions."""
import os
import secrets
import tempfile
from pathlib import Path

def is_public():
    return os.environ.get("AI4ROBOT_RUNTIME") == "public"

def provider_allowed(host):
    hosts = os.environ.get("AI4ROBOT_PUBLIC_MODEL_HOSTS", "api.deepseek.com,api.openai.com")
    return host in {part.strip().lower() for part in hosts.split(",") if part.strip()}

def begin():
    import db
    from services import reading
    if not is_public():
        db.set_workspace_root()
        reading.set_session_model(None)
        return
    import streamlit as st
    workspace = st.session_state.setdefault("_public_workspace", secrets.token_hex(24))
    base = Path(os.environ.get("AI4ROBOT_PUBLIC_DATA_ROOT",
                               str(Path(tempfile.gettempdir()) / "ai4robot-public")))
    db.set_workspace_root(base / workspace)
    reading.set_session_model(st.session_state.get("paper-analysis-model-config"))
    with st.sidebar.expander("在线工作区与备份", expanded=False):
        st.caption("完整工作台 · 当前会话独立数据。页面重载、会话失效或服务重启后可能无法找回，请下载备份。")
        from services import workspace_transfer
        st.download_button("下载我的工作区备份", workspace_transfer.export_data(),
                           file_name="ai4robot-workspace.json", mime="application/json",
                           key="workspace-export")
        item = st.file_uploader("恢复备份（仅限空工作区）", type=["json"], key="workspace-restore-file")
        if st.button("恢复到当前工作区", disabled=item is None):
            try:
                workspace_transfer.import_data(item.getvalue())
                st.success("工作区已恢复")
                st.rerun()
            except ValueError as error:
                st.warning(str(error))
