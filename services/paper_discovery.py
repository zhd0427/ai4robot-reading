"""The paper radar's online searches and their per-session result lists."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import zip_longest

import streamlit as st

from collectors import arxiv_collector, crossref_collector, openalex_collector
from services import paper_service, radar_store, robot_paper_topics


PAGE_SIZE = 30
SEARCH_KEY = "paper-discovery-search"
SCOPE_KEY = "paper-discovery-scope"
WORK_TYPES = {"journal-article": "期刊论文", "conference-paper": "会议论文", "preprint": "预印本"}


@dataclass
class Search:
    mode: str
    query: str
    selection: str
    latest: bool
    journal_only: bool = False
    topic: str = robot_paper_topics.ALL_TOPICS
    results: dict = field(default_factory=dict)
    next_pages: dict = field(default_factory=dict)
    errors: dict = field(default_factory=dict)

    @property
    def filters(self):
        return (self.mode, self.query, self.selection, self.latest, self.journal_only, self.topic)

    def start(self):
        if self.mode == "按期刊浏览":
            sources = ("Crossref",)
        elif self.selection == "arXiv + OpenAlex":
            sources = ("arXiv", "OpenAlex")
        else:
            sources = (self.selection,)
        self.next_pages = dict.fromkeys(sources, 1)
        self.load()

    def _fetch(self, source, page):
        offset = (page - 1) * PAGE_SIZE
        if source == "arXiv":
            return arxiv_collector.fetch(self.query, limit=PAGE_SIZE, retries=0, timeout=12,
                                         start=offset, latest=self.latest)
        if source == "OpenAlex":
            return openalex_collector.fetch(self.query, limit=PAGE_SIZE, timeout=12,
                                            page=page, journal_only=self.journal_only, latest=self.latest)
        return crossref_collector.fetch(self.selection, self.query, limit=PAGE_SIZE, start=offset)

    def load(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = {source: pool.submit(self._fetch, source, page)
                    for source, page in self.next_pages.items()}
            for source, job in jobs.items():
                page = self.next_pages.pop(source)
                try:
                    found = job.result()
                except (ValueError, RuntimeError) as error:
                    radar_store.log(source, "失败", 0, type(error).__name__)
                    self.errors[source] = str(error)
                    continue
                radar_store.log(source, "成功", len(found))
                ids = self.results.setdefault(source, {})
                ids.update((row["arxiv_id"], row) for row in found)
                if len(found) == PAGE_SIZE:
                    self.next_pages[source] = page + 1

    def select_papers(self, papers):
        saved = {paper["arxiv_id"]: paper for paper in papers}
        found = {ident: row for source in self.results.values() for ident, row in source.items()}
        ids = dict.fromkeys(ident for rank in zip_longest(*self.results.values())
                            for ident in rank if ident in found)
        rows = [saved.get(ident, dict(found[ident], favorite=0, reading_status="待读", notes="")) for ident in ids]
        return sorted(rows, key=lambda paper: paper.get("published") or "", reverse=True) if self.latest else rows


def search_panel():
    """Return the active search (if any) and the selected technical direction."""
    with st.container(border=True, key="paper-search"):
        st.subheader("找机器人论文")
        topic = robot_paper_topics.ALL_TOPICS
        with st.expander("更多检索选项"):
            mode = st.radio("检索方式", ("关键词检索", "按期刊浏览"), horizontal=True)
            if mode == "关键词检索":
                journal_only = st.checkbox("只看期刊论文")
                sources, order = st.columns(2)
                if journal_only:
                    selection = "OpenAlex"
                    sources.caption("期刊检索 · OpenAlex")
                else:
                    selection = sources.selectbox("搜索来源", ("arXiv + OpenAlex", "arXiv", "OpenAlex"))
                latest = order.selectbox("排序", ("相关度", "最新")) == "最新"
        if mode == "按期刊浏览":
            selection = st.selectbox("期刊", tuple(crossref_collector.JOURNALS))
            name, _, url = crossref_collector.JOURNALS[selection]
            st.caption(f"{name} · Crossref 书目信息")
            st.link_button("打开期刊官网" if selection == "IJRR" else "在 IEEE Xplore 查看期刊", url)
            query = st.text_input("期刊内关键词（可选）", placeholder="留空浏览最新论文")
            journal_only, latest = True, True
            run = st.button("查看期刊论文", type="primary", icon=":material/search:")
        else:
            direction, keywords = st.columns([1, 2])
            topic = direction.selectbox("技术方向", (topic, *robot_paper_topics.TOPICS),
                                       help="按论文研究的技术环节归类。平台形态单独显示，同一篇论文可涉及多个方向。")
            seed = robot_paper_topics.search_query("", topic)
            words = keywords.text_input("检索关键词（可选）", placeholder=f"留空使用 {seed}")
            query = robot_paper_topics.search_query(words, topic)
            run = st.button("手动搜索", type="primary", icon=":material/search:")
            if topic != robot_paper_topics.ALL_TOPICS:
                st.caption("按标题和摘要匹配方向。只想扩大词的覆盖时，可切回全部方向。")
        candidate = Search(mode, query.strip(), selection, latest, journal_only, topic)
        current = st.session_state.get(SEARCH_KEY)
        if run:
            with st.spinner("正在检索论文"):
                candidate.start()
            current = st.session_state[SEARCH_KEY] = candidate
            st.session_state[SCOPE_KEY] = "本次检索"
            st.session_state["page-papers"] = 1
        if current is None or current.filters != candidate.filters:
            return None, topic
        if current.next_pages and st.button("加载更多"):
            with st.spinner("正在加载更多论文"):
                current.load()
        for source, ids in current.results.items():
            st.caption(f"{source} · 本次已获取 {len(ids)} 条")
        for source, message in current.errors.items():
            st.warning(message if message.startswith(source) else f"{source} · {message}")
        scope = st.radio("查看范围", ("本次检索", "已保存论文"), horizontal=True, key=SCOPE_KEY)
    return (current if scope == "本次检索" else None), topic
