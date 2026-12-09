"""The three reproduction routes shown beneath a saved paper."""
from concurrent.futures import ThreadPoolExecutor

import streamlit as st

from collectors import github_collector
from services import paper_code, repo_evidence, reproduction_evidence as evidence, workbench_theme, zotero_pdf


PAPER, GITHUB, AGENT = "论文提供", "GitHub 查找", "Agent 提示词"


def _inspect_candidate(repo, paper):
    try:
        repo = repo_evidence.inspect(repo, timeout=6)
    except (ValueError, RuntimeError):
        return repo, "README 暂无法核查"
    if paper_code.papers_in_readme(repo, (paper,)):
        return repo, "README 引用了同一论文标识"
    return repo, "README 未找到对应 DOI 或 arXiv ID"


def _find_candidates(paper, query):
    candidates = github_collector.fetch(query, limit=4, timeout=10)
    with ThreadPoolExecutor(max_workers=2) as pool:
        checks = list(pool.map(lambda repo: _inspect_candidate(repo, paper), candidates))
    return checks


def _hardware(hardware):
    st.markdown("**复现硬件条件**")
    if not hardware:
        st.caption("机器人品牌／型号、末端执行器／传感器、主机 CPU／GPU、内存／显存和系统／仿真环境均待核实。")
        return
    st.caption("以下是资料中提到的配置。最低要求须以明确说明为准。")
    for label in evidence.HARDWARE:
        if clue := hardware.get(label):
            st.text(f"{label} · {clue['quote']}（{clue['source']}）")
        else:
            st.caption(f"{label} · 待核实")


def _start_task(paper, hardware, repo=None):
    ident = paper["arxiv_id"]
    detail = {"paper_id": ident, "title": "复现 · " + paper["title"],
              "hardware_notes": evidence.hardware_markdown(hardware)}
    key = "paper-reproduce-" + ident
    label = "为这篇论文新建复现任务"
    if repo:
        url = evidence.public_link(repo.get("repo_url") or repo["url"])
        if not url:
            return
        detail["details"] = {"repo": url, "license": repo.get("license", "")}
        key += "-" + repo["name"]
        label = "用此仓库建复现任务" if url.startswith("https://github.com/") else "用此项目建复现任务"
    st.button(label, key=key, on_click=workbench_theme.navigate_to, args=("项目复现", detail))


def _choose_route(key, route):
    st.session_state[key] = route


def show(paper, routes, tasks):
    ident = paper["arxiv_id"]
    route_key = "paper-reproduction-route-" + ident
    scan_key = "paper-reproduction-pdf-" + ident
    st.markdown("**复现路径**")
    route = st.radio("选择复现路径", (PAPER, GITHUB, AGENT), key=route_key,
                     horizontal=True, label_visibility="collapsed")
    for task in tasks:
        st.button(task["title"], key=f"paper-task-{ident}-{task['id']}",
                  icon=":material/arrow_forward:", on_click=workbench_theme.navigate_to,
                  args=("项目复现", {"paper_id": ident, "record_id": task["id"]}))
    pages, pdf_notice = st.session_state.get(scan_key, ([], ""))
    if route == PAPER and paper.get("pdf_url"):
        if st.button("检查公开 PDF 中的复现线索", key="paper-check-pdf-" + ident):
            try:
                with st.spinner("正在查找公开 PDF 中的代码链接和硬件配置"):
                    pages = evidence.scan_public_pdf(paper)
                pdf_notice = f"已检查公开 PDF 前 {len(pages)} 页。附录或扫描件中的线索可能需要人工核对。"
            except (ValueError, zotero_pdf.PDFUnavailable) as error:
                pages, pdf_notice = [], f"公开 PDF 无法核查：{error}"
            st.session_state[scan_key] = pages, pdf_notice
        if pdf_notice:
            st.caption(pdf_notice)
    paper_links, hardware = evidence.paper_evidence(paper, pages)

    if route == PAPER:
        stored = {item["name"].casefold(): item for item, _ in routes}
        if not paper_links:
            st.caption("已核对的论文材料里未找到明确路径。可以继续查 GitHub。")
            st.button("转到 GitHub 查找", key="paper-to-github-" + ident,
                      on_click=_choose_route, args=(route_key, GITHUB))
        for item, source in paper_links:
            repo = stored.get(item["name"].casefold(), item)
            st.link_button(item["name"], item["url"])
            st.caption(source + " · 是否为作者实现、能否复现仍需核对。")
            _start_task(paper, {**(repo.get("hardware") or {}), **hardware}, repo)
        _hardware(hardware)
        return

    if route == GITHUB:
        state_key = "paper-reproduction-github-" + ident
        title = " ".join(paper["title"].replace('"', '').split())[:180]
        query = st.text_input("GitHub 检索词", f'"{title}" in:readme', key="paper-github-query-" + ident)
        if st.button("搜索 GitHub", key="paper-github-search-" + ident):
            try:
                with st.spinner("正在搜索仓库并核对 README"):
                    st.session_state[state_key] = (_find_candidates(paper, query), "")
            except (ValueError, RuntimeError) as error:
                st.session_state[state_key] = ([], str(error))
        found, error = st.session_state.get(state_key, ([], ""))
        if error:
            st.warning(error)
        checked = [(repo, note) for repo, note in routes if note == "仓库 README 引用了论文"]
        candidates = {repo["name"].casefold(): (repo, note) for repo, note in [*found, *checked]}
        options = sorted(candidates.values(), key=lambda pair: "引用" not in pair[1])
        if options:
            labels = {repo["name"]: (repo, note) for repo, note in options}
            selected = st.selectbox("候选仓库", tuple(labels), key="paper-github-candidate-" + ident)
            repo, note = labels[selected]
            if url := evidence.public_link(repo.get("url")):
                st.link_button("查看仓库", url)
            st.caption(note + " · 可作为候选，作者身份和实际可复现性待核对。")
            hardware = {**(repo.get("hardware") or {}), **hardware}
            _start_task(paper, hardware, repo)
        elif state_key in st.session_state and not error:
            st.caption("本次 GitHub 搜索未找到候选。可以尝试方法名称，或使用 Agent 提示词。")
        if not any("引用" in note for _, note in options):
            st.button("转到 Agent 提示词", key="paper-to-agent-" + ident,
                      on_click=_choose_route, args=(route_key, AGENT))
        _hardware(hardware)
        return

    _hardware(hardware)
    prompt = evidence.agent_prompt(paper)
    st.caption("复制或下载后可手动交给 Agent，先核对资料、硬件条件和离线验证计划。")
    st.code(prompt, language=None)
    st.download_button("下载 Agent 复现提示词", prompt, file_name="paper-reproduction-prompt.md",
                       mime="text/markdown", key="paper-reproduction-prompt-" + ident)
    _start_task(paper, hardware)
