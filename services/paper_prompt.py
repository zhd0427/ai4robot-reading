"""Prepare user-controlled reading prompts from explicitly selected metadata."""
def make_prompt(paper):
    title=paper.get('title') or '未知题目'
    authors=paper.get('authors') or '未知作者'
    url=paper.get('url') or '未提供'
    summary=paper.get('summary') or '来源未提供摘要，请勿推测论文内容。'
    return f"""# 论文初筛：{title}

请依据下方提供的题目、作者和摘要，用中文做简短初筛：
1. 论文尝试解决的问题。
2. 摘要中明确描述的方法和实验结果；如果没有，请写“摘要未说明”。
3. 与机器人或具身智能的可能关系，明确标为“推断”。
4. 值得进一步精读的问题，以及需要到全文核实的内容。

只使用下面的材料，不假装阅读了全文，不编造方法、数字、实验结果或引用；标明每项依据为题目、摘要或推断。若摘要不足，直接说明。

题目：{title}
作者：{authors}
来源链接：{url}

摘要（原文）：
{summary}
"""
