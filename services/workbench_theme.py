"""Presentation shared by the Streamlit workbench pages."""
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from db import counts
from services import paper_service, radar_store, research_records

NAV_KEY = "workbench_page"
PAGES = [
    "科研首页",
    "文献阅读", "我的理解",
    "GitHub 项目", "项目复现", "实验管理",
    "产业新闻",
    "科研知识库", "科研日报周报", "计算节点管理",
]
LABELS = {"文献阅读":"论文雷达", "项目复现":"复现任务", "产业新闻":"机器人资讯"}
CONTEXT_KEY = "workbench_journey"
STYLE = Path(__file__).resolve().parents[1] / "ui" / "workbench.css"

def apply():
    st.html("<style>" + STYLE.read_text(encoding="utf-8") + "</style>")

def navigation():
    if st.session_state.get(NAV_KEY, PAGES[0]) not in PAGES:
        st.session_state[NAV_KEY] = "文献阅读"
        clear_context()
    with st.sidebar:
        st.html(
            '<div class="lab-brand"><span class="lab-brand-mark" aria-hidden="true">R</span>'
            '<div><strong>AI4Robot</strong><small>具身智能科研工作台</small></div></div>'
        )
        page = st.radio("导航", PAGES, key=NAV_KEY, label_visibility="collapsed",
                        format_func=lambda value:LABELS.get(value,value), on_change=clear_context)
        from services.cloud_runtime import is_public
        st.html('<div class="lab-local">'+("在线完整工作台" if is_public() else "本机工作台")+'</div>')
        return page

def page_header(group, title, description):
    st.html(
        f'<header class="lab-page-heading"><div class="lab-eyebrow">{escape(group)}</div>'
        f'<h1>{escape(title)}</h1><p>{escape(description)}</p></header>'
    )

def clear_context():
    st.session_state.pop(CONTEXT_KEY,None)

def navigate_to(page, context=None):
    clear_context()
    if context:
        st.session_state[CONTEXT_KEY] = dict(context,page=page)
    st.session_state[NAV_KEY] = page

def journey(page):
    context = st.session_state.get(CONTEXT_KEY,{})
    return context if context.get("page") == page else {}

def action(label, page, *, primary=False):
    st.button(
        label, key="home-to-" + page, width="stretch",
        type="primary" if primary else "secondary", on_click=navigate_to, args=(page,),
        icon=":material/arrow_forward:",
    )

def metadata(*items):
    spans = "".join(f"<span>{escape(str(item))}</span>" for item in items if item)
    if spans:
        st.html(f'<div class="lab-meta">{spans}</div>')

def result_count(count, unit="条", total=None):
    details = f"匹配 {count} {unit}"
    if total is not None:
        details += f" · 已保存 {total} {unit}"
    st.html(f'<p class="lab-result-note">{escape(details)}</p>')

def _local_stamp(raw):
    try:
        dt = datetime.fromisoformat(raw)
        return dt.replace(tzinfo=dt.tzinfo or timezone.utc).astimezone().strftime("%m/%d %H:%M")
    except (TypeError, ValueError):
        return "时间未知"

def _paper_list(papers):
    rows = []
    for paper in papers[:4]:
        title = escape(paper["title"])
        url = paper.get("url") or ""
        try:
            allowed = urlsplit(url).scheme.lower() in {"http", "https"}
        except ValueError:
            allowed = False
        heading = (f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{title}</a>'
                   if allowed else f"<strong>{title}</strong>")
        date = (paper.get("published") or "")[:10]
        source = escape(paper_service.source_name(paper["arxiv_id"]))
        rows.append(f"<li>{heading}<small>{source} · {escape(date or '日期未知')}</small></li>")
    if rows:
        st.html('<ul class="lab-list">' + "".join(rows) + "</ul>")
    else:
        st.html('<p class="lab-empty">还没有待读论文。在论文雷达中点击「阅读这篇」后，这里会显示记录。</p>')

def _reading_progress(papers):
    total = len(papers)
    rows = []
    for status in ("待读", "阅读中", "已读"):
        count = sum(p["reading_status"] == status for p in papers)
        percent = count * 100 / total if total else 0
        rows.append(
            f'<div class="lab-progress-row"><span>{status}</span>'
            '<span class="lab-progress-track" aria-hidden="true">'
            f'<i style="width:{percent:.2f}%"></i></span><strong>{count}</strong></div>'
        )
    st.html('<div class="lab-progress-list">' + "".join(rows) + "</div>")

def dashboard():
    papers = paper_service.list_explicit_papers()
    values = counts()
    values["paper"] = len(papers)
    values["project"] = len(radar_store.explicit_repos())
    values["news"] += len(radar_store.news())
    values["experiment"] += len(research_records.list_records("experiment"))
    runs = radar_store.runs()
    if runs:
        last = runs[0]
        summary = " · ".join((last["source"], last["status"], _local_stamp(last["finished"])))
    else:
        summary = "尚无采集记录"
    st.html(
        '<header class="lab-hero"><div><div class="lab-eyebrow">研究总览</div>'
        '<h1>机器人科研工作台</h1><p>从论文、开源项目或产业动态开始，按需要关联研究记录。</p></div>'
        f'<div class="lab-hero-note"><small>最近采集</small><strong>{escape(summary)}</strong></div></header>'
    )
    with st.container(key="dashboard-metrics"):
        columns = st.columns(4)
        for col, label, kind in zip(
            columns, ("论文记录", "GitHub 仓库", "机器人资讯", "实验记录"),
            ("paper", "project", "news", "experiment"),
        ):
            col.metric(label, values[kind])
    st.subheader("从这里开始")
    paths = st.columns(3)
    for index, (name, description, label, destination) in enumerate((
        ("文献研究", "找论文 → 在 Zotero 精读 → 保存我的理解", "进入论文雷达", "文献阅读"),
        ("项目与复现", "找仓库 → 核查文档 → 建复现任务", "进入 GitHub 项目", "GitHub 项目"),
        ("机器人资讯", "查看政策、高校科研和企业动态", "进入机器人资讯", "产业新闻"),
    )):
        with paths[index]:
            with st.container(border=True,key=f"entry-path-{index}"):
                st.markdown(f"**{name}**")
                st.caption(description)
                action(label,destination,primary=index == 0)
    st.caption("论文有代码线索时，在详情的「复现路径」直接建任务，论文和仓库会随任务带入。")
    recent, progress = st.columns([1.55, 1], gap="medium")
    with recent:
        with st.container(border=True, key="recent-panel"):
            st.subheader("已保存论文")
            st.caption("按发布日期排序")
            _paper_list(papers)
    with progress:
        with st.container(border=True, key="reading-panel"):
            st.subheader("阅读进度")
            st.caption("按论文雷达中的阅读状态统计")
            _reading_progress(papers)
            favorites = sum(bool(p["favorite"]) for p in papers)
            st.caption(f"已收藏 {favorites} 篇")
