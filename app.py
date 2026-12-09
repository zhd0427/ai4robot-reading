import streamlit as st
import json
from html import escape
from pathlib import Path
from services import paper_service, paper_code, paper_journey, zotero_local, research_records, node_status
from collectors import arxiv_collector, openalex_collector, github_collector
from services import radar_store, record_metadata, repo_evidence, workbench_ui, workbench_theme, summary_ui
from services import cloud_runtime

st.set_page_config(page_title="AI4Robot 科研工作台", page_icon="🤖", layout="wide")
cloud_runtime.begin()
workbench_theme.apply()
page = workbench_theme.navigation()

if page == "科研首页":
    workbench_theme.dashboard()
elif page == "文献阅读":
    workbench_theme.page_header("论文与精读","论文雷达",
        "先看一句话速览，感兴趣就点 AI 分析。需要精读或做笔记时，再导入 Zotero。")
    focus_paper = workbench_theme.journey(page).get("paper_id")
    paper_journey.show_import_feedback()
    with st.container(border=True,key="paper-search"):
        st.subheader("在线检索")
        query_col, source_col, action_col = st.columns([3,1.15,1.1],vertical_alignment="bottom")
        query = query_col.text_input("检索关键词","robot manipulation")
        source = source_col.selectbox("搜索来源",["arXiv","OpenAlex"])
        run_search = action_col.button("手动搜索",type="primary",width="stretch",icon=":material/search:")
    if run_search:
        try:
            found=(arxiv_collector.fetch(query) if source == "arXiv" else openalex_collector.fetch(query)); paper_service.save_papers(found)
            radar_store.log(source,"成功",len(found))
            st.success(f"获取 {len(found)} 条，已按来源标识去重保存。")
        except (ValueError, RuntimeError) as exc:
            radar_store.log(source,"失败",0,type(exc).__name__)
            st.error(f"刷新失败：{exc}")
    if cloud_runtime.is_public():
        with st.expander("Zotero 文献库"):
            st.info("在线服务不能直连访客电脑上的 Zotero。请在论文来源页使用 Zotero Connector，或从论文详情下载 RIS。")
    else:
        with st.expander("Zotero 文献库 · 查询、读批注与手动关联"):
            st.caption("仅在点击搜索时访问本机 Zotero；需要先启动 Zotero 并启用本机 API。不会修改文献库。")
            zotero_query=st.text_input("Zotero 搜索词")
            if st.button("搜索 Zotero"):
                try:
                    for old in st.session_state.get("zotero_matches",[]):
                        st.session_state.pop("zot-notes-"+old["key"],None)
                    st.session_state["zotero_matches"] = zotero_local.search(zotero_query)
                    if not st.session_state["zotero_matches"]:
                        st.info("没有匹配的 Zotero 文献。")
                except (ValueError,RuntimeError) as exc:
                    st.session_state.pop("zotero_matches",None)
                    st.warning(str(exc))
            saved_papers = paper_service.list_papers()
            paper_by_id = {p["arxiv_id"]:p["title"] for p in saved_papers}
            for item in st.session_state.get("zotero_matches", []):
                st.text(f"{item['title']} · {item['authors']} · {item['date']}")
                st.caption("DOI " + (item["doi"] or "未提供"))
                st.code(item["url"],language=None)
                st.button("从此 Zotero 条目写理解",key="zot-understand-"+item["key"],on_click=workbench_theme.navigate_to,
                          args=("我的理解",{"title":item["title"],"source":item["url"]}))

                if st.button("读取此条目的笔记和批注",key="zot-details-"+item["key"]):
                    try:
                        st.session_state["zot-notes-"+item["key"]] = zotero_local.annotations(item["key"],server_id=item["server"])
                    except (ValueError,RuntimeError) as error:
                        st.warning(str(error))
                if (notes := st.session_state.get("zot-notes-"+item["key"])) is not None:
                    if not notes:
                        st.caption("未找到笔记或支持的 PDF 批注")
                    for entry in notes:
                        st.caption(entry["kind"] + (" · 页 " + entry["page"] if entry["page"] else ""))
                        st.text(entry["text"])
                if paper_by_id:
                    with st.form("zot-link-"+item["key"]):
                        linked = st.selectbox("关联到已保存论文",["",*paper_by_id],
                                              format_func=lambda ident: f"{paper_by_id[ident]} [{ident}]" if ident else "请选择")
                        if st.form_submit_button("保存关联") and linked:
                            record_metadata.link_zotero(linked,item["key"])
                            st.success("已保存关联")
    st.subheader("已保存论文")
    directions = json.loads((Path(__file__).parent / "config/paper_keywords.json").read_text(encoding="utf-8"))
    with st.container(border=True,key="paper-saved-filters"):
        q_col, date_col, direction_col = st.columns([2,1,1.25])
        keyword = q_col.text_input("搜索已保存论文",placeholder="题目、作者或摘要")
        days = date_col.selectbox("日期",["全部","1 天","7 天","30 天"])
        direction = direction_col.selectbox("研究方向（关键词规则，可能遗漏）",["全部",*directions])
        favorite_col, route_col = st.columns(2)
        favorites = favorite_col.checkbox("仅显示收藏")
        routes_only = route_col.checkbox("只看有代码线索或复现任务的论文")
    papers = paper_service.list_papers()
    rows = paper_service.filter_papers(papers, keyword,
        None if days == "全部" else int(days.split()[0]), direction, favorites)
    if focus_paper:
        focused = next((item for item in papers if item["arxiv_id"] == focus_paper),None)
        if focused:
            rows = [focused]
            st.button("返回全部论文",key="clear-paper-focus",on_click=workbench_theme.navigate_to,args=(page,))
    related = paper_service.related_papers()
    doi_map = paper_service.doi_by_paper()
    zotero_links = record_metadata.zotero_links()
    repositories = radar_store.repos()
    records_by_paper = {}
    for record in research_records.list_records():
        if record["paper_id"] and record["kind"] in ("understanding","reproduction"):
            records_by_paper.setdefault(record["paper_id"],{}).setdefault(record["kind"],[]).append(record)
    entries = []
    for row in rows:
        ident = row["arxiv_id"]
        linked = records_by_paper.get(ident,{})
        paper = dict(row,doi=doi_map.get(ident,""))
        routes = paper_code.code_routes(paper,repositories)
        if routes_only and not (routes or linked.get("reproduction") or ident == focus_paper):
            continue
        entries.append((paper,linked,routes))
    workbench_theme.result_count(len(entries),"篇",total=len(papers))
    visible = summary_ui.paginate(entries,"papers")
    summaries = summary_ui.prepare("paper",[row for row,_,_ in visible],"paper")
    for row, linked, routes in visible:
        ident = row["arxiv_id"]
        is_openalex = ident.startswith("openalex:")
        tag = "有复现任务" if linked.get("reproduction") else ("有代码线索" if routes else "")
        with st.container(border=True,key="summary-paper-"+ident):
            summary_ui.heading(row["title"],summaries[ident],"OpenAlex" if is_openalex else "arXiv",
                (row["published"] or "")[:10],row["reading_status"],tag,
                "已收藏" if row["favorite"] else "")
            paper_journey.quick_actions(row,zotero_links.get(ident))
            with st.expander("论文详情、理解与复现",expanded=ident == focus_paper):
                st.text(row["authors"])
                st.markdown("**来源摘要**")
                st.html('<p class="paper-abstract">'+escape(row["summary"] or "来源未提供摘要。")+'</p>')
                paper_journey.show(row,zotero_links.get(ident),routes,
                                   linked.get("understanding",[]),linked.get("reproduction",[]))
                for match in related.get(row['arxiv_id'], []):
                    st.caption("关联来源（相同 DOI；版本关系需核实）：" + match['right_id'] + " · " + match['doi'])
                    st.container(key="related-"+row["arxiv_id"]+"-"+match["right_id"]).link_button("查看关联来源", match['right_url'])
                with st.form('paper-'+row['arxiv_id']):
                    fav=st.checkbox("收藏",value=bool(row['favorite']))
                    states=['待读','阅读中','已读']
                    status=st.selectbox("阅读状态",states,index=states.index(row['reading_status']))
                    notes=st.text_area("笔记",value=row['notes'])
                    if st.form_submit_button("保存"):
                        paper_service.update_state(row['arxiv_id'],fav,status,notes); st.success("已保存")
    if not entries: st.info("没有符合条件的论文。可以调整筛选，或搜索新的论文。")
elif page == "产业新闻":
    workbench_ui.industry()
elif page == "科研日报周报":
    workbench_ui.reports()
elif page == "PDF 精读":
    workbench_ui.pdf_reader(workbench_theme.journey(page))
elif page == "计算节点管理":
    workbench_theme.page_header("实验与设备","计算节点","查看当前主机和已配置工作站的只读资源状态。")
    if cloud_runtime.is_public():
        st.info("在线工作台未连接你的电脑、GPU 工作站或机器人。可在实验管理中导入离线日志和快照；设备连接仅在本机部署中配置。")
    else:
        info = node_status.local_status()
        host, cpu, disk = st.columns([1.2,1,1.2])
        host.metric("当前主机",info["hostname"])
        cpu.metric("CPU 逻辑核心",info["cpu_count"])
        disk.metric("磁盘可用",f"{info['disk_free']/1024**3:.1f} GiB")
        st.caption(info["platform"])
        st.progress(1-info["disk_free"]/info["disk_total"],
                    text=f"磁盘已用 · 总容量 {info['disk_total']/1024**3:.1f} GiB")
        workbench_ui.ssh_status()
elif page == "GitHub 项目":
    workbench_theme.page_header("发现 · 开源项目","GitHub 项目","检索仓库、核查 README，并保存为复现候选。")
    with st.container(border=True,key="github-search"):
        query_col, button_col = st.columns([3,1],vertical_alignment="bottom")
        query = query_col.text_input("搜索关键词","robot manipulation")
        run_search = button_col.button("搜索 GitHub",type="primary",width="stretch",icon=":material/search:")
    if run_search:
        try:
            found = github_collector.fetch(query)
            radar_store.save_repos(found)
            radar_store.log("GitHub","成功",len(found))
            st.success(f"获取 {len(found)} 条")
        except (ValueError,RuntimeError) as exc:
            radar_store.log("GitHub","失败",0,type(exc).__name__)
            st.error(str(exc))
    repo_keyword = st.text_input("筛选已保存仓库").casefold()
    only_favorite = st.checkbox("仅显示已收藏仓库")
    repositories = [r for r in radar_store.repos() if repo_keyword in (r["name"]+" "+r["description"]).casefold()
                    and (not only_favorite or r["favorite"])]
    workbench_theme.result_count(len(repositories),"个仓库")
    saved_papers = paper_service.list_papers()
    doi_map = paper_service.doi_by_paper()
    paper_options = {"":"先只做仓库复现"}
    paper_options.update({paper["arxiv_id"]:paper["title"] for paper in saved_papers})
    saved_papers = [dict(paper,doi=doi_map.get(paper["arxiv_id"],"")) for paper in saved_papers]
    if not repositories:
        st.info("没有匹配的仓库")
    visible = summary_ui.paginate(repositories,"repositories")
    summaries = summary_ui.prepare("repository",visible,"github")
    for repo in visible:
        ident = repo["id"]
        with st.container(border=True,key="summary-repo-"+ident):
            summary_ui.heading(repo["name"],summaries[ident],repo["language"],
                f"★ {repo['stars']:,}",repo["license"],repo["updated"][:10],
                "已收藏" if repo["favorite"] else "")
            with st.expander("仓库文档与复现"):
                st.text(repo["description"])
                if repo["url"]:
                    st.container(key="repo-"+repo["id"]).link_button("打开仓库",repo["url"])
                if st.button("取消收藏" if repo["favorite"] else "收藏仓库",key="repo-fav-"+repo["id"]):
                    radar_store.favorite_repo(repo["id"],not repo["favorite"])
                    st.rerun()
                if st.button("核查 README",key="readme-"+repo["id"]):
                    try:
                        radar_store.save_repos([repo_evidence.inspect(repo)])
                        st.rerun()
                    except (ValueError,RuntimeError) as error:
                        st.warning(str(error))
                if repo.get("readme"):
                    score, license_declared = repo_evidence.score(repo)
                    st.caption(f"文档线索 {score}/5。许可证标识和四类 README 线索各计一分。依赖与复现结果待验证。")
                    for label in repo_evidence.MARKERS:
                        st.text(label + " · " + repo.get("evidence",{}).get(label,"未知"))
                    for url in repo.get("paper_urls",[]):
                        st.write(url)
                else:
                    st.caption("README 证据尚未核查")
                matches = paper_code.papers_in_readme(repo,saved_papers)
                for paper in matches:
                    st.button("查看 README 引用的库内论文 · "+paper["title"],
                              key=f"repo-paper-open-{repo['id']}-{paper['arxiv_id']}",
                              on_click=workbench_theme.navigate_to,args=("文献阅读",{"paper_id":paper["arxiv_id"]}))
                selected = st.selectbox("关联论文（可选）",list(paper_options),
                                        format_func=paper_options.get,key="repo-paper-"+repo["id"])
                if st.button("保存为复现候选",key="candidate-"+repo["id"]):
                    marker = "GitHub ID: "+repo["id"]
                    tasks = research_records.list_records("reproduction")
                    existing = next((task for task in tasks if marker in task["content"].splitlines()
                                     and (task["paper_id"] or "") == selected),None)
                    if existing:
                        st.info("这个仓库和论文组合已保存为候选")
                        task_id = existing["id"]
                    else:
                        task_id = research_records.create("reproduction",repo["name"],marker+"\n\n## 实验计划\n",selected,
                            details={"stage":"候选","repo":repo["url"],"license":repo["license"]})
                        st.success("已保存到复现任务")
                    st.session_state["repo-last-task-"+repo["id"]] = (task_id,selected)
                if recent := st.session_state.get("repo-last-task-"+repo["id"]):
                    st.button("打开复现任务",key="repo-task-open-"+repo["id"],on_click=workbench_theme.navigate_to,
                              args=("项目复现",{"record_id":recent[0],"paper_id":recent[1]}))
elif page in ("我的理解", "科研知识库", "项目复现", "实验管理"):
    page_copy = {
        "我的理解":("阅读与整理","把论文问题、方法、结果和自己的理解整理为可保存的研究图。"),
        "科研知识库":("阅读与整理","保存、搜索和导出与论文、仓库或实验关联的 Markdown 笔记。"),
        "项目复现":("实验与设备","记录仓库版本、环境、评测和复现阶段，导出执行前的审阅材料。"),
        "实验管理":("实验与设备","记录实验模式、数据集、模型和结果，查看导入的日志及快照。"),
    }
    context = workbench_theme.journey(page)
    group, description = page_copy[page]
    workbench_theme.page_header(group,page,description)
    kinds={"我的理解":"understanding", "科研知识库":"note", "项目复现":"reproduction", "实验管理":"experiment"}
    kind=kinds[page]
    templates={"understanding":"## 研究问题\n\n## 核心方法\n\n## 输入与输出\n\n## 实验结果\n\n## 局限与疑问\n\n## 我的理解和想法\n\n## 来源与页码\n", "note":"## 记录\n\n## 来源与关联\n", "reproduction":"## 仓库、论文与版本\n\n## 许可证、依赖、数据和权重\n\n## 设备与目标\n\n## 计划命令（不会执行）\n\n## 阶段与评测指标\n\n## 日志与结果\n", "experiment":"## 模式（离线/模拟/影子/实机）\n\n## 设备与状态\n\n## 目标、数据与模型\n\n## 结果及日志\n"}
    if kind == "understanding":
        with st.expander("查看理解图模板"):
            st.graphviz_chart(research_records.understanding_graph(""))
    if kind in ("experiment","reproduction"): st.info("仅登记计划和记录，不运行命令、不连接机器人。")
    imported_log = None
    if kind == "experiment":
        workbench_ui.robot_snapshot()
        imported_log = workbench_ui.experiment_log()
    if kind == "note":
        uploaded = st.file_uploader("导入 Obsidian / Markdown 笔记",type="md")
        if uploaded is not None and st.button("导入为新笔记"):
            try:
                title, body = record_metadata.import_markdown(uploaded.getvalue())
                research_records.create("note",title,body)
                st.success("已导入")
            except ValueError as error:
                st.warning(str(error))
    papers = {item["arxiv_id"]:item for item in paper_service.list_papers()}
    requested_paper = context.get("paper_id")
    selected_record = context.get("record_id")
    if requested_paper in papers:
        st.text("关联论文 · "+papers[requested_paper]["title"])
        st.button("返回这篇论文",key="record-back-paper",
                  on_click=workbench_theme.navigate_to,args=("文献阅读",{"paper_id":requested_paper}))
    if context:
        st.button("进入全部记录",key="clear-record-focus",on_click=workbench_theme.navigate_to,args=(page,))
    if not selected_record:
        options = {"":"不关联论文"}
        options.update({ident:f"{paper['title']} [{ident}]" for ident,paper in papers.items()})
        scope = requested_paper or "manual"
        st.subheader("新建记录")
        with st.form("new-"+kind,clear_on_submit=True):
            title = st.text_input("标题",value=context.get("title",""),key=f"new-title-{kind}-{scope}")
            selected = st.selectbox("关联已保存论文",list(options),format_func=options.get,
                                    index=list(options).index(requested_paper) if requested_paper in options else 0,
                                    key=f"new-paper-{kind}-{scope}")
            template = templates[kind]
            if context.get("source"):
                template += "\n来源：" + context["source"] + "\n"
            content = st.text_area("Markdown 内容",value=template,height=220)
            details = workbench_ui.fields(kind,context.get("details",{}))
            attach_log = st.checkbox("将选中的日志附入此记录") if imported_log is not None else False
            if st.form_submit_button("新建记录"):
                if attach_log:
                    content += "\n\n## 导入日志\n\n" + imported_log
                try:
                    created = research_records.create(kind,title,content,selected,details=details)
                    if context:
                        st.session_state[workbench_theme.CONTEXT_KEY] = {
                            "page":page,"record_id":created,"paper_id":selected
                        }
                        st.rerun()
                    st.success("已保存")
                except ValueError as exc:
                    st.error(str(exc))
    st.subheader("当前记录" if selected_record else "已保存记录")
    search = st.text_input("搜索记录",placeholder="标题、正文或标签") if not selected_record else ""
    records = research_records.list_records(kind,search)
    if selected_record:
        records = [record for record in records if record["id"] == selected_record]
    workbench_theme.result_count(len(records))
    if not records: st.info("暂无匹配记录。")
    for rec in records:
        with st.expander(rec["title"],expanded=rec["id"] == selected_record):
            if linked_paper := papers.get(rec["paper_id"]):
                st.button("查看关联论文 · "+linked_paper["title"],key=f"record-paper-{rec['id']}",
                          on_click=workbench_theme.navigate_to,args=("文献阅读",{"paper_id":rec["paper_id"]}))
            elif rec["paper_id"]:
                st.caption("关联论文 ID · "+rec["paper_id"])
            else:
                st.caption("独立记录")
            if kind == "understanding": st.graphviz_chart(research_records.understanding_graph(rec['content']))
            data=record_metadata.load(rec["id"])
            if data.get("stage") or data.get("mode"):
                st.caption(data.get("stage") or data["mode"])
            with st.form('edit-'+str(rec['id'])):
                newtitle=st.text_input("标题",value=rec['title'])
                newpaper=st.text_input("关联论文 ID",value=rec['paper_id'] or '')
                newcontent=st.text_area("Markdown 内容",value=rec['content'],height=250)
                details=workbench_ui.fields(kind,data)
                if st.form_submit_button("保存修改"):
                    try: research_records.update(rec['id'],newtitle,newcontent,newpaper,details=details); st.rerun()
                    except ValueError as exc: st.error(str(exc))
            export=research_records.markdown(rec) + ("\n## 记录字段\n" + "\n".join(f"- {k} · {v}" for k,v in data.items() if v) if data else "")
            if kind == "reproduction":
                st.download_button("下载 Codex 复现指令","请将以下记录转成可审阅的复现计划。标明来源、依赖、证据缺口和评测条件。运行前等待授权。\n\n"+export,file_name="codex-reproduction.md",key="codex-"+str(rec["id"]))
            st.download_button("导出 Markdown",export.encode('utf-8'),file_name=f"record-{rec['id']}.md",mime="text/markdown",key='download-'+str(rec['id']))
            confirm=st.checkbox("确认删除此记录",key='confirm-'+str(rec['id']))
            if st.button("删除",key='delete-'+str(rec['id']),disabled=not confirm):
                research_records.delete(rec['id']); st.rerun()
else:
    st.title(page)
    st.info("此模块尚未开发，当前仅预留导航入口。")
    if page == "计算节点管理":
        st.caption("未来计划接入 Ubuntu SSH 计算节点和 R1 Pro 轻量节点；当前不会连接设备或执行任务。")
