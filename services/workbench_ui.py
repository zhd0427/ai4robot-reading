"""Streamlit screens for workflows that share the radar database."""
from datetime import datetime, timedelta
from html import escape
from urllib.parse import urlsplit
import csv
import io
from itertools import islice
import math
import streamlit as st
from collectors import rss_collector
from nodes import ros2_snapshot, ssh_probe
from services import radar_store, reading, workflow, record_metadata, workbench_theme, summary_ui

def industry():
    workbench_theme.page_header("发现","机器人资讯","查看国内外的机器人政策、高校科研和行业动态。")
    sources = {s["id"]:s for s in rss_collector.sources()}
    if st.button("刷新资讯",type="primary",icon=":material/refresh:"):
        try:
            with st.spinner("正在采集公开栏目"):
                run = workflow.collect(news_only=True)
            failed = sum(status != "成功" for _, status, _, _ in run)
            with st.expander("本次采集结果", expanded=bool(failed)):
                show_results(run)
            st.caption(f"本次 {len(run)-failed}/{len(run)} 个来源成功，获取 {sum(row[2] for row in run)} 条。")
        except RuntimeError as error:
            st.warning(str(error))
    with st.expander("查看采集来源"):
        st.caption("综合栏目按机器人相关关键词筛选。每条资讯保留来源；需查全文时请打开原文。")
        for entry in sources.values():
            if entry["enabled"]:
                with st.container(horizontal=True):
                    st.link_button(entry["name"], entry.get("homepage", entry["url"]))
                    st.caption(f"{entry.get('region', '未分类')} · {entry.get('kind', '未分类')}")
    with st.container(border=True,key="news-filters"):
        query_col, region_col, kind_col = st.columns([2,1,1.3])
        query = query_col.text_input("搜索新闻",placeholder="标题或摘要").strip().casefold()
        region = region_col.selectbox("来源地区", ("全部", "国内", "海外"))
        kind = kind_col.selectbox("来源类型", ("全部", "政府与政策", "高校与科研", "企业与行业"))
        with st.expander("更多筛选"):
            source_col, date_col = st.columns([1.7,1])
            source = source_col.selectbox("来源", ["全部",*sources],
                                          format_func=lambda value:sources.get(value,{}).get("name",value))
            days = date_col.selectbox("发布日期", [0,1,7,30],format_func=lambda n:f"最近 {n} 天" if n else "不限")
            favorites = st.checkbox("仅收藏")
    now = datetime.now().astimezone()
    matches = []
    for row in workflow.rank_news(radar_store.news()):
        origin = sources.get(row["source"], {})
        if region != "全部" and origin.get("region") != region:
            continue
        if kind != "全部" and origin.get("kind") != kind:
            continue
        if source != "全部" and row["source"] != source:
            continue
        if favorites and not row["favorite"]:
            continue
        if query not in (row["title"]+" "+row["summary"]).casefold():
            continue
        if days and not workflow._dated(row["published"],now-timedelta(days=days),now):
            continue
        matches.append(row)
    workbench_theme.result_count(len(matches))
    if not matches:
        st.info("暂无符合条件的新闻")
    st.caption("排序依据：机器人主题相关性、来源类型和发布时间；来源未提供可比较的浏览量。")
    limit = st.session_state.setdefault("news-visible-limit", 30)
    visible = matches[:limit]
    summaries = summary_ui.prepare("news",visible,"news")
    for row in visible:
        ident = row["url"]
        origin = sources.get(row["source"], {})
        with st.container(border=True,key="summary-news-"+ident):
            summary_ui.heading(row["title"],summaries[ident],origin.get("name",row["source"]),
                origin.get("region"),origin.get("kind"),
                row["category"],(row["published"] or "")[:10],"已收藏" if row["favorite"] else "")
            with st.expander("报道来源与收藏"):
                st.caption(row["provenance"])
                st.caption(f"发布 {row['published'] or '日期未知'} · 首次采集（UTC） {row['collected']}")
                st.text(row["summary"])
                st.container(key="news-link-"+row["url"]).link_button("阅读来源",row["url"])
                if st.button("取消收藏" if row["favorite"] else "收藏",key="news-fav-"+row["url"]):
                    radar_store.favorite_news(row["url"],not row["favorite"])
                    st.rerun()
    if st.button("再来一些", key="more-news"):
        try:
            with st.spinner("正在检查各来源的更多资讯"):
                workflow.collect(news_only=True)
            st.session_state["news-visible-limit"] = limit + 30
            st.rerun()
        except RuntimeError as error:
            st.warning(str(error))
    if limit > 30 and len(matches) <= limit:
        st.caption("已显示当前可用资讯；各来源未必提供更多内容。")

def show_results(results):
    if not results:
        st.info("没有已启用的来源")
    for source,status,count,detail in results:
        st.write(f"{source} · {status} · {count} 条" + (f" · {detail}" if detail else ""))

def _render_report(document):
    """Render generated report structure while treating every entry as text."""
    contents = []
    list_open = False
    for line in document.splitlines():
        if line.startswith("- "):
            if not list_open:
                contents.append('<ul class="lab-report-list">')
                list_open = True
            title, marker, raw_link = line[2:].rpartition(" — <")
            url = raw_link[:-1] if marker and raw_link.endswith(">") else ""
            try:
                is_link = urlsplit(url).scheme.lower() in {"http","https"}
            except ValueError:
                is_link = False
            if is_link:
                contents.append(f'<li><a href="{escape(url,quote=True)}" target="_blank" rel="noopener noreferrer">{escape(title)}</a></li>')
            else:
                contents.append(f"<li>{escape(line[2:])}</li>")
            continue
        if list_open:
            contents.append("</ul>")
            list_open = False
        if line.startswith("## "):
            contents.append(f"<h3>{escape(line[3:])}</h3>")
        elif line.startswith("# "):
            contents.append(f"<h2>{escape(line[2:])}</h2>")
        elif line:
            contents.append(f"<p>{escape(line)}</p>")
    if list_open:
        contents.append("</ul>")
    st.html('<article class="lab-report">'+"".join(contents)+"</article>")

def reports():
    workbench_theme.page_header("研究回顾","科研日报与周报","按时间汇总论文、仓库、产业动态和实验记录。")
    with st.container(border=True,key="report-refresh"):
        a,b=st.columns([2.5,1.5],vertical_alignment="bottom")
        query=a.text_input("采集公开检索词","robot manipulation")
        refresh=b.button("刷新论文、GitHub 和新闻",type="primary",width="stretch",icon=":material/refresh:")
        if refresh:
            try:
                with st.spinner("正在采集公开来源"):
                    show_results(workflow.collect(query))
            except (ValueError,RuntimeError) as error:
                st.warning(str(error))
    a,b=st.columns([2,1],vertical_alignment="bottom")
    days = a.radio("报告周期",[1,7],format_func=lambda n:"日报" if n == 1 else "周报",horizontal=True)
    document = workflow.report(days)
    b.download_button("下载 Markdown",document,file_name=f"research-{days}d.md",mime="text/markdown",width="stretch")
    entries = radar_store.runs()
    report_panel, activity = st.columns([1.6,1],gap="medium")
    with report_panel:
        _render_report(document)
    with activity:
        with st.container(border=True,key="report-activity"):
            st.subheader("采集记录")
            if entries:
                for entry in entries[:5]:
                    st.text(entry["source"])
                    workbench_theme.metadata(entry["status"],f"{entry['count']} 条",workbench_theme._local_stamp(entry["finished"]))
                with st.expander("查看全部近期日志"):
                    st.dataframe(entries,hide_index=True)
            else:
                st.info("尚无采集日志。刷新后可在这里查看各来源的运行结果。")
    with st.expander("查看 Markdown 原文"):
        st.code(document,language=None)

def pdf_reader(context=None):
    context = context or {}
    workbench_theme.page_header("阅读与整理","PDF 精读","选择本地 PDF 和页码，生成带页码的中文精读提示词。页码从 1 开始。")
    if context.get("paper_id"):
        st.button("返回这篇论文",key="pdf-back-paper",on_click=workbench_theme.navigate_to,
                  args=("文献阅读",{"paper_id":context["paper_id"]}))
    item = st.file_uploader("选择 PDF（上限 20 MiB）",type="pdf",
                            key="pdf-upload-"+context.get("paper_id","manual"))
    with st.form("extract-pages"):
        st.subheader("提取范围")
        left,right=st.columns(2)
        first = left.number_input("起始页",min_value=1,max_value=300,value=1)
        last = right.number_input("结束页",min_value=1,max_value=300,value=1)
        title = left.text_input("标题",value=context.get("title",""))
        source = right.text_input("原文或 Zotero 条目链接（可选）",value=context.get("source",""))
        extract = st.form_submit_button("提取指定页",type="primary")
    pdf_key = "pdf_prompt-"+context.get("paper_id","manual")
    ai_key = "pdf_ai-"+context.get("paper_id","manual")
    if extract:
        st.session_state.pop(pdf_key,None)
        st.session_state.pop(ai_key,None)
        if item is None:
            st.info("请先选择 PDF")
        else:
            try:
                selected = reading.pages(item.getvalue(),first,last)
                if not any(body for _,body in selected):
                    st.warning("选中页面无可提取文本。扫描件需要先进行 OCR。")
                st.session_state[pdf_key] = reading.prompt(title or item.name, source, selected)
            except ValueError as error:
                st.warning(str(error))
    if saved := st.session_state.get(pdf_key):
        st.code(saved,language=None)
        st.download_button("下载精读提示词",saved,file_name="paper-reading.md",mime="text/markdown")
        if configured := reading.endpoint():
            st.caption(f"配置的模型服务：{configured[0].hostname} · {configured[1]}")
            consent = st.checkbox("我已检查内容，同意将上面选取的文本发送至此服务")
            if st.button("生成精读草稿",disabled=not consent):
                st.session_state.pop(ai_key,None)
                try:
                    st.session_state[ai_key] = reading.summarize(saved,consent=consent)
                except (ValueError,RuntimeError) as error:
                    st.warning(str(error))
            if answer := st.session_state.get(ai_key):
                st.caption("AI 草稿，引用和结论需人工核实")
                st.text(answer)
        else:
            st.caption("模型未配置，仍可复制提示词或下载 Markdown。")

def fields(kind, current):
    details = {}
    if kind == "reproduction":
        stage = current.get("stage",record_metadata.STAGES[0])
        details["stage"] = st.selectbox("复现阶段",record_metadata.STAGES,index=record_metadata.STAGES.index(stage))
        for name,label in (("repo","仓库 URL"),("commit","Commit 或版本"),("license","许可证"),
                           ("deps","依赖"),("dataset","数据及权重"),
                           ("device","机器人品牌／型号、末端与传感器"),
                           ("host","主机 CPU／GPU、内存／显存"),
                           ("metrics","目标与评测指标")):
            details[name] = st.text_input(label,value=current.get(name,""))
    if kind == "experiment":
        mode = current.get("mode",record_metadata.MODES[0])
        details["mode"] = st.selectbox("实验模式",record_metadata.MODES,index=record_metadata.MODES.index(mode))
        for name,label in (("device","设备"),("dataset","数据集"),("model","模型"),("topics","ROS2 topics"),("repo","关联仓库 URL")):
            details[name] = st.text_input(label,value=current.get(name,""))
    if kind == "note":
        details["tags"] = st.text_input("标签（空格分隔）",value=current.get("tags",""))
        details["repo"] = st.text_input("关联仓库 URL",value=current.get("repo",""))
        details["experiment"] = st.text_input("关联实验 ID",value=current.get("experiment",""))
    return details

def robot_snapshot():
    st.info("机器人状态未连接。可以导入现场导出的历史快照。")
    item = st.file_uploader("导入 ROS2 topic 元信息 JSON",type="json")
    if item is not None:
        try:
            data = ros2_snapshot.parse_snapshot(item.getvalue())
            st.caption("离线快照 · " + data["captured"])
            st.dataframe(data["topics"],hide_index=True)
        except ValueError as error:
            st.warning(f"快照无法读取：{error}")

def ssh_status():
    if not ssh_probe.configured():
        st.info("Ubuntu SSH 未配置，未连接")
    elif st.button("只读探测 Ubuntu"):
        try:
            st.json(ssh_probe.probe())
        except ValueError as error:
            st.warning(str(error))


def experiment_log():
    st.caption("可预览本机或远端复制来的日志。CSV 支持时间或步数与数值指标。")
    item = st.file_uploader("导入日志预览（TXT / CSV，上限 1 MiB）",type=["txt","csv"])
    if item is None:
        return
    if item.size > 1_000_000:
        st.warning("日志超过 1 MiB")
        return
    text = item.getvalue().decode("utf-8-sig",errors="replace")
    if item.name.lower().endswith(".csv"):
        try:
            reader = csv.DictReader(io.StringIO(text))
            columns = reader.fieldnames or []
            rows = list(islice(reader,5000))
            if len(columns) >= 2 and rows:
                x = st.selectbox("横轴",columns)
                y = st.selectbox("数值指标",[v for v in columns if v != x])
                chart = []
                for row in rows:
                    try:
                        number = float(row[y])
                        if math.isfinite(number):
                            chart.append({x:row[x],y:number})
                    except (TypeError,ValueError):
                        continue
                if chart:
                    import pandas as pd
                    st.line_chart(pd.DataFrame(chart),x=x,y=y)
                else:
                    st.info("所选列没有可绘制的数值")
        except (csv.Error,ValueError) as error:
            st.warning(f"CSV 解析失败：{error}")
    with st.expander("日志文本预览"):
        st.code(text[:10000],language=None)
    return text
