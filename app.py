"""Public, session-isolated AI4Robot paper reading demo."""
import re

import streamlit as st

from collectors import arxiv_collector, openalex_collector
from services import paper_analysis, reading


SAMPLE = {
    "arxiv_id": "2612.11385",
    "title": "From Hesitation to Decision: Guiding Robotic Actions through Introspective Attention Dynamics",
    "summary": "The authors propose Introspective Attention Guidance (IAG), a training-free inference method that uses attention uncertainty to refine action predictions in vision-language-action models.",
    "url": "https://arxiv.org/abs/2612.11385v1",
    "pdf_url": "https://arxiv.org/pdf/2612.11385v1",
    "published": "2026-12-07",
}
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"

st.set_page_config(page_title="AI4Robot · 论文阅读", layout="wide")
st.title("AI4Robot 论文阅读")

with st.sidebar:
    st.subheader("DeepSeek API")
    model = st.selectbox("模型", ["deepseek-flash", "deepseek-v4-pro"])
    api_key = st.text_input("API Key", type="password")
    st.caption("选填，密钥只用于当前会话。")

with st.form("search"):
    query = st.text_input("搜索论文", max_chars=160, placeholder="robot manipulation")
    source = st.selectbox("文献来源", ["arXiv", "OpenAlex"])
    search = st.form_submit_button("检索", type="primary")
if search:
    if not query.strip():
        st.warning("请输入检索关键词。")
    else:
        collector = arxiv_collector if source == "arXiv" else openalex_collector
        try:
            with st.spinner("正在检索"):
                st.session_state.papers = collector.fetch(query.strip(), limit=15, timeout=12)
        except (ValueError, RuntimeError):
            st.warning("暂时无法访问所选论文源，可稍后重试。")

papers = st.session_state.get("papers", [SAMPLE])
if not papers:
    st.info("没有匹配论文，请调整关键词。")
    st.stop()
if "papers" not in st.session_state:
    st.caption("下方是一篇公开示例，可直接体验阅读流程。")
paper = papers[st.selectbox("论文", range(len(papers)), format_func=lambda index: papers[index]["title"])]
ident = paper["arxiv_id"]
st.subheader(paper["title"])
st.caption((paper.get("published") or "")[:10])
if paper is SAMPLE:
    st.write("论文利用视觉语言动作模型的注意力不确定性，在推理时改进动作预测。")
if paper["url"].startswith("https://"):
    st.link_button("打开原文", paper["url"])
with st.expander("来源摘要"):
    st.text(paper.get("summary") or "来源未提供摘要。")

analysis_tab, zotero_tab, note_tab = st.tabs(["AI 分析", "Zotero 精读", "我的理解"])
with analysis_tab:
    if api_key.strip():
        st.caption("生成时会把论文标题和公开摘要发送给 DeepSeek。")
    if st.button("生成分析", key="analysis-"+ident, disabled=not api_key.strip(), type="primary"):
        try:
            with st.spinner("正在分析"):
                config = reading.ModelConfig(DEEPSEEK_URL, model, api_key.strip())
                st.session_state["result-"+ident] = paper_analysis.generate(paper, config=config)
        except (ValueError, RuntimeError) as error:
            st.warning(str(error))
    if result := st.session_state.get("result-"+ident):
        details, steps, _, _ = result
        for label, field in (("研究问题", "problem"), ("解决方法", "method")):
            st.markdown("**"+label+"**")
            st.text(details[field])
        st.markdown("**方法示意**")
        st.text(" → ".join(steps) if len(steps) > 1 else "摘要不足以确认处理流程。")
        st.text(details["figure"])
    with st.expander("复制分析提示词"):
        st.code(paper_analysis.make_prompt(paper), language=None)

with zotero_tab:
    st.caption("在 Zotero 选择「文件 → 导入」，再选中下载的 RIS 文件。PDF 可从原文打开后添加到条目。")
    clean_field = lambda value: " ".join((value or "").split())
    fields = [("TI", paper["title"]), ("UR", paper["url"]), ("DO", paper.get("doi")),
              ("PY", (paper.get("published") or "")[:4])]
    ris = "TY  - JOUR\n" + "".join(f"{tag}  - {clean_field(value)}\n" for tag, value in fields if value)
    ris += "".join(f"AU  - {clean_field(author)}\n" for author in (paper.get("authors") or "").split(", ") if author)
    st.download_button("下载 Zotero 导入文件", ris+"ER  - \n", file_name="paper.ris", mime="application/x-research-info-systems")

with note_tab:
    st.caption("理解记录以 Markdown 下载，当前网页会话结束后会清除。")
    note_key = "note-"+ident
    with st.form("note-form-"+ident):
        judgment = st.text_area("我的判断", value=st.session_state.get(note_key, ("", ""))[0])
        evidence = st.text_area("证据页码或待验证问题", value=st.session_state.get(note_key, ("", ""))[1])
        if st.form_submit_button("保存理解"):
            if judgment.strip():
                st.session_state[note_key] = (judgment.strip(), evidence.strip())
                st.success("已保存到当前会话。")
            else:
                st.info("请先写下你的判断。")
    if saved := st.session_state.get(note_key):
        markdown = f"# {paper['title']}\n\n{paper['url']}\n\n## 我的判断\n{saved[0]}\n\n## 证据或待验证问题\n{saved[1]}\n"
        filename = re.sub(r"[^A-Za-z0-9._-]", "-", ident)
        st.download_button("下载阅读笔记", markdown, file_name=f"{filename}.md", mime="text/markdown")
