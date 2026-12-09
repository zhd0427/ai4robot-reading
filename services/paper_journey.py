"""Contextual links from a saved paper to reading, understanding and reproduction."""
from html import escape

import streamlit as st

from services import paper_analysis, paper_service, reading, record_metadata, workbench_theme, zotero_import, zotero_local, zotero_pdf

@st.dialog("导入 Zotero",width="large")
def _choose_destination(paper, targets):
    st.text(paper["title"])
    target = st.selectbox("保存到哪个 Zotero 分类？",targets,index=None,format_func=lambda item:item.path,
                          placeholder="请选择分类或明确选择仅我的文库")
    if target is not None:
        preview = zotero_import.collection_uri(target)
        if preview:
            st.link_button("在 Zotero 中查看所选分类",preview)
    if paper.get("pdf_url"):
        st.caption("会尝试保存原文 PDF 文件。若来源限制下载，文献仍可保存，也可以补选本机 PDF。")
    else:
        st.caption("来源未提供直达 PDF，可选本机已有文件。")
    with st.expander("使用本机 PDF（可选）"):
        file = st.file_uploader("选择 PDF",type=["pdf"],key="zot-file-"+paper["arxiv_id"])
    st.caption("首次写入资料时 Zotero 会请求授权。PDF 附件包含多个写入步骤，选择「始终允许」可减少授权弹窗。")
    if st.button("导入文献并保存 PDF",type="primary",disabled=target is None):
        try:
            local_pdf = zotero_pdf.validate(file.getvalue()) if file else None
            with st.spinner("正在核对分类、查重并保存附件。如有 Zotero 授权弹窗，请切换确认"):
                result = zotero_import.import_paper(paper,target,
                    st.session_state.setdefault("zotero_write_authorizations",{}),local_pdf=local_pdf)
            record_metadata.link_zotero(paper["arxiv_id"],result.key)
            opened = zotero_import.open_collection(target,result.key)
            st.session_state["zotero_import_feedback"] = {
                "title":paper["title"],"path":target.path,"pdf_saved":result.pdf_saved,
                "pdf_problem":result.pdf_problem,"opened":opened,
                "uri":zotero_import.collection_uri(target,result.key),
            }
            st.rerun()
        except (ValueError,zotero_pdf.PDFUnavailable,zotero_import.ImportErrorLocal) as error:
            st.warning(str(error))
            ris_download(paper,key_prefix="import-fallback-")

def _submit_import(paper):
    from services.cloud_runtime import is_public
    if is_public():
        st.info("在线服务无法访问你电脑上的 Zotero。请打开论文来源网页，用 Zotero Connector 选择分类并保存可用 PDF；也可下载 RIS 导入。")
        ris_download(paper, key_prefix="cloud-ris-")
        return
    try:
        with st.spinner("正在读取 Zotero 分类"):
            destinations = zotero_import.collections()
        _choose_destination(paper,destinations)
    except zotero_import.ImportErrorLocal as error:
        st.warning(str(error))
        ris_download(paper,key_prefix="import-fallback-")

def show_import_feedback():
    result = st.session_state.pop("zotero_import_feedback",None)
    if not result:
        return
    notice = "已保存到 Zotero「"+result["path"]+"」"
    message = result.get("pdf_problem") or "来源没有可保存的 PDF"
    if result["pdf_saved"]:
        st.success(notice+"，PDF 文件已作为附件保存。")
    else:
        st.warning(notice+"，PDF 尚未保存："+message+"。可在同一张卡片重新导入并选择本机 PDF。")
    if result["uri"]:
        label = "再次打开 Zotero 查看" if result["opened"] else "打开 Zotero 查看"
        st.link_button(label,result["uri"])

def ris_download(paper, *, key_prefix="ris-"):
    ris_paper = dict(paper,doi=paper.get("doi") or paper_service.normalize_doi(paper.get("url")))
    st.download_button("下载 RIS",zotero_local.ris(ris_paper),file_name="paper.ris",
                       mime="application/x-research-info-systems",key=key_prefix+paper["arxiv_id"])

def _model_settings(ident):
    config_key = "paper-analysis-model-config"
    current = st.session_state.get(config_key)
    with st.expander("配置模型 API", expanded=not reading.endpoint(current)):
        st.caption("支持 OpenAI 兼容的 Chat Completions 接口。配置仅用于当前网页会话。")
        with st.form("analysis-api-config-"+ident, clear_on_submit=True):
            address = st.text_input("完整 API 地址", placeholder="https://你的服务地址/v1/chat/completions")
            model = st.text_input("模型 ID", placeholder="填写服务商提供的模型标识")
            key = st.text_input("API Key（本地免鉴权可留空）", type="password")
            if st.form_submit_button("保存并启用"):
                candidate = reading.ModelConfig(address.strip(), model.strip(), key.strip())
                if not reading.endpoint(candidate) or any(char in candidate.key for char in "\r\n"):
                    from services.cloud_runtime import is_public
                    st.error("在线模式仅允许管理员配置的 HTTPS 模型服务（默认 DeepSeek、OpenAI）。" if is_public()
                             else "请填写有效的 HTTPS API 地址和模型 ID。本机接口也可用 HTTP。")
                else:
                    st.session_state[config_key] = candidate
                    st.rerun()
        if current:
            st.caption(f"当前模型 · {current.model}")
            if st.button("清除会话配置", key="analysis-clear-config-"+ident):
                del st.session_state[config_key]
                st.rerun()
        if reading.endpoint(current) and st.button("测试连接", key="analysis-test-api-"+ident):
            try:
                with st.spinner("正在测试连接"):
                    reading.summarize("请回复 OK。", consent=True, timeout=15, config=current)
                st.success("模型连接成功，测试未发送论文内容。")
            except (ValueError, RuntimeError):
                st.error("连接失败，请检查 API 地址、模型 ID、密钥或服务状态。")
    return current


def _analyze(paper):
    ident = paper["arxiv_id"]
    result_key = "paper-analysis-result-" + ident
    config = _model_settings(ident)
    if configured := reading.endpoint(config):
        st.caption(f"生成时会将选中的公开论文材料发送到 {configured[0].hostname}。")
        include_pdf = st.checkbox("加入公开 PDF 前 8 页的文字（如可获取）",
                                  disabled=not paper.get("pdf_url"),key="analysis-pdf-"+ident)
        if st.button("同意发送并生成分析",key="analysis-run-"+ident,type="primary"):
            try:
                with st.spinner("正在分析这篇论文"):
                    st.session_state[result_key] = paper_analysis.generate(paper,include_pdf=include_pdf,config=config)
            except (ValueError,RuntimeError) as error:
                st.warning(str(error))
    else:
        st.info("网页内 AI 分析尚未启用。请使用「配置模型 API」，也可复制提示词手动分析。")
        with st.expander("复制分析提示词"):
            prompt = paper_analysis.make_prompt(paper)
            st.code(prompt,language=None)
            st.download_button("下载分析提示词",prompt,file_name="paper-analysis-prompt.md",
                               mime="text/markdown",key="prompt-"+ident)

    if result := st.session_state.get(result_key):
        details, steps, pages, notice = result
        sources = "标题与摘要" if paper.get("summary") else "标题"
        if pages:
            sources += "、PDF 原文文字（页 " + "、".join(map(str,pages)) + "）"
        st.caption("AI 分析依据 · " + sources)
        if notice:
            st.caption(notice)
        for label, field in (("研究问题","problem"),("解决方法","method")):
            st.markdown("**"+label+"**")
            st.text(details[field])
        st.markdown("**方法框图**")
        if len(steps) >= 2:
            boxes = [f'<span class="paper-method-step">{escape(step)}</span>' for step in steps]
            st.html('<div class="paper-method-flow">'+'<span aria-hidden="true">→</span>'.join(boxes)+'</div>')
            st.caption("AI 根据所选文字绘制的示意图")
        else:
            st.caption("当前资料不足以画出方法流程。")
        st.text(details["figure"])


def quick_actions(paper,zotero_key):
    ident = paper["arxiv_id"]
    open_key = "paper-analysis-open-" + ident
    with st.container(key="paper-actions-"+ident,horizontal=True):
        analysis_label = "收起 AI 分析" if st.session_state.get(open_key) else "AI 分析"
        if st.button(analysis_label,key="paper-ai-"+ident,icon=":material/auto_awesome:"):
            st.session_state[open_key] = not st.session_state.get(open_key,False)
            st.rerun()
        if paper.get("pdf_url"):
            st.link_button("打开 PDF",paper["pdf_url"])
        elif paper.get("url"):
            st.link_button("查看原文",paper["url"])
        if zotero_key:
            st.link_button("在 Zotero 中精读","zotero://select/library/items/"+zotero_key)
        if st.button("导入 Zotero 精读",key="zot-import-"+ident,
                     help="先选择 Zotero 分类，再保存文献与 PDF 文件。"):
            _submit_import(paper)
    if st.session_state.get(open_key):
        with st.container(border=True):
            _analyze(paper)

def show(paper, zotero_key, routes, understandings, tasks):
    ident = paper["arxiv_id"]
    title = paper["title"]
    reading, insight, reproduce = st.tabs(["原文与精读", "我的理解", "复现路径"])

    with reading:
        with st.container(key="paper-links-"+ident,horizontal=True):
            if paper.get("url") and paper.get("pdf_url"):
                st.link_button("来源网页",paper["url"])
            st.button("在本地提取 PDF 页码",key="paper-extract-"+ident,on_click=workbench_theme.navigate_to,
                      args=("PDF 精读",{"paper_id":ident,"title":title,"source":paper["url"] or ""}))
        with st.expander("更多 Zotero 导入选项"):
            st.caption("Zotero 本机 API 位于「设置 → 高级 → 允许此计算机上的其他应用与 Zotero 通信」。")
            if zotero_key:
                st.code("zotero://select/library/items/"+zotero_key,language=None)
            ris_download(paper)
            st.caption("也可以在 Zotero 选择「文件 → 导入」并选中 RIS 文件。")

    with insight:
        for note in understandings:
            st.button(note["title"],key=f"paper-note-{ident}-{note['id']}",
                      icon=":material/arrow_forward:",on_click=workbench_theme.navigate_to,
                      args=("我的理解",{"paper_id":ident,"record_id":note["id"]}))
        if not understandings:
            st.caption("读完后保存你的理解。可以填写研究问题、核心方法、证据页码和个人想法。")
        st.button("写这篇论文的理解",key="paper-understand-"+ident, type="primary",
                  on_click=workbench_theme.navigate_to,args=("我的理解",{"paper_id":ident,"title":title}))

    with reproduce:
        for task in tasks:
            st.button(task["title"],key=f"paper-task-{ident}-{task['id']}",
                      icon=":material/arrow_forward:",on_click=workbench_theme.navigate_to,
                      args=("项目复现",{"paper_id":ident,"record_id":task["id"]}))
        if routes:
            st.caption("以下仓库由摘要链接或 README 引用发现。是否为作者代码以及能否复现，需要查看仓库说明。")
        else:
            st.caption("目前未找到代码线索。可以先记录复现目标，找到仓库后再补链接。")
        for repo, evidence in routes:
            st.text(repo["name"])
            workbench_theme.metadata(evidence)
            with st.container(horizontal=True):
                st.container(key="paper-repo-"+ident+"-"+repo["name"]).link_button("查看仓库",repo["url"])
                st.button("用此仓库建复现任务",key="paper-reproduce-"+ident+"-"+repo["name"],
                          on_click=workbench_theme.navigate_to,
                          args=("项目复现",{"paper_id":ident, "title":"复现 · "+title,
                                             "details":{"repo":repo["url"],"license":repo.get("license","")}}))
        st.button("为这篇论文新建复现任务",key="paper-reproduce-"+ident,
                  on_click=workbench_theme.navigate_to,args=("项目复现",{"paper_id":ident,"title":"复现 · "+title}))
