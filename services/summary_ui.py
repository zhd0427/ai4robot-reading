"""List-card presentation and explicit per-page summary generation."""
from html import escape
from math import ceil
import re

import streamlit as st

from services import content_summaries, reading

def paginate(items, key, *, size=12):
    pages = max(1,ceil(len(items)/size))
    if pages == 1:
        return items
    widget = f"page-{key}"
    active = st.session_state.get(widget,1)
    if active > pages:
        st.session_state[widget] = 1
    page = st.selectbox("结果页",range(1,pages+1),key=widget,format_func=lambda n:f"第 {n} / {pages} 页")
    return items[(page-1)*size:page*size]

def prepare(kind, rows, key):
    sources = [content_summaries.source(kind,row) for row in rows]
    saved = content_summaries.load(sources)
    remaining = [item for item in sources if item.ident not in saved][:8]
    if remaining and (configured := reading.endpoint()):
        with st.expander("生成本页中文摘要"):
            st.caption(f"将 {len(remaining)} 条公开标题及摘要或仓库简介发送到 {configured[0].hostname}。")
            consent = st.checkbox("同意发送本批公开内容",key=f"summary-consent-{key}")
            if st.button("生成并保存中文摘要",disabled=not consent,key=f"summary-run-{key}"):
                try:
                    with st.spinner("正在生成摘要"):
                        content_summaries.generate(remaining)
                    st.rerun()
                except (ValueError,RuntimeError) as error:
                    st.warning(str(error))
    summaries = {}
    for item in sources:
        text, label = saved[item.ident] if item.ident in saved else (content_summaries.baseline(item),"关键词速览")
        if kind == "paper" and (end := re.search(r"[。！？][”’」』】）]*(?=\s*\S)|[.!?](?=\s+\S)",text)):
            text = text[:end.end()]
        summaries[item.ident] = (text,label,item.basis)
    return summaries

def heading(title, summary, *tags):
    text, label, basis = summary
    tag_html = "".join(f'<span>{escape(str(tag))}</span>' for tag in tags if tag)
    st.html(
        f'<div class="lab-entry"><h3>{escape(str(title))}</h3>'
        f'<div class="lab-meta">{tag_html}</div>'
        f'<p class="lab-entry-summary">{escape(text)}</p>'
        f'<p class="lab-entry-basis">{escape(label)} · {escape(basis)}</p></div>'
    )
