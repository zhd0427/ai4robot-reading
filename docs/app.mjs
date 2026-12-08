import {safeUrl, openAlexPapers, crossrefPapers, searchUrl, makePrompt, parseAnalysis, ris, noteMarkdown, jsonRequest} from './core.mjs';

const $ = id => document.getElementById(id);
const state = {papers: [], examples: [], selected: null, analyses: new Map(), notes: new Map(), analyzing: false};
const noteFields = ['problem', 'method', 'judgment', 'evidence'];
const noteKey = paper => 'ai4robot.reading.note.v1.' + paper.id;
function status(id, text) { $(id).textContent = text; }

function loadNote(paper) {
  if (state.notes.has(paper.id)) return state.notes.get(paper.id);
  try {
    const stored = JSON.parse(localStorage.getItem(noteKey(paper)) || '{}');
    const safe = Object.fromEntries(noteFields.map(k => [k, typeof stored?.[k] === 'string' ? stored[k].slice(0, 12000) : '']));
    state.notes.set(paper.id, safe);
    return safe;
  } catch { return {}; }
}
function draftNote() {
  if (!state.selected) return;
  state.notes.set(state.selected.id, Object.fromEntries(noteFields.map(k => [k, $('note-' + k).value])));
}
function listPapers() {
  $('paper-list').replaceChildren();
  status('paper-count', `${state.papers.length} 篇`);
  for (const paper of state.papers) {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'paper-choice';
    button.setAttribute('aria-pressed', String(paper.id === state.selected?.id));
    const title = document.createElement('span'); title.className = 'choice-title'; title.textContent = paper.title;
    const meta = document.createElement('span'); meta.className = 'choice-meta'; meta.textContent = `${paper.source} · ${paper.published || '日期未知'}`;
    button.append(title, meta); button.addEventListener('click', () => selectPaper(paper));
    $('paper-list').append(button);
  }
}
function showAnalysis() {
  const result = state.analyses.get(state.selected.id);
  $('analysis-result').hidden = !result;
  if (!result) return;
  for (const name of ['overview', 'problem', 'method']) status('ai-' + name, result[name]);
  status('overview', result.overview + '（AI 依据标题与摘要生成，待核实）');
  status('figure', result.figure + ' · 下方流程为 AI 概念示意。');
  $('flow').replaceChildren();
  if (result.steps.length < 2) { status('flow', '当前资料不足以确认处理流程。'); return; }
  result.steps.forEach((step, i) => {
    if (i) { const arrow = document.createElement('span'); arrow.className = 'flow-arrow'; arrow.textContent = '→'; $('flow').append(arrow); }
    const box = document.createElement('span'); box.className = 'flow-step'; box.textContent = step; $('flow').append(box);
  });
}
function selectPaper(paper) {
  draftNote(); state.selected = paper;
  $('paper-detail').hidden = false;
  status('paper-title', paper.title); status('paper-meta', `${paper.source} · ${paper.published || '日期未提供'}`);
  status('paper-authors', paper.authors.join(' · ') || '来源未提供作者');
  status('overview', paper.overview ? paper.overview + '（根据摘要整理的中文导读）' : '中文概括尚未生成。可点击「AI 分析」，或复制提示词在常用 AI 工具中阅读。');
  status('abstract', paper.abstract || '来源未提供摘要。请打开原文查看；AI 分析将只能依据标题。');
  for (const [id, value] of [['original', paper.url], ['pdf-link', paper.pdf]]) {
    const url = safeUrl(value); $(id).hidden = !url;
    if (url) $(id).href = url; else $(id).removeAttribute('href');
  }
  $('prompt').value = makePrompt(paper);
  const note = loadNote(paper);
  for (const k of noteFields) $('note-' + k).value = note[k] || '';
  for (const id of ['note-status', 'ai-status', 'copy-status']) status(id, '');
  listPapers(); showAnalysis();
}
function setPapers(papers) {
  draftNote(); state.selected = null; state.papers = papers;
  if (papers.length) selectPaper(papers[0]);
  else { $('paper-detail').hidden = true; listPapers(); }
}

$('search-form').addEventListener('submit', async event => {
  event.preventDefault();
  const source = $('source').value;
  const button = $('search-button'); button.disabled = true;
  status('search-status', `正在从 ${source === 'crossref' ? 'Crossref' : 'OpenAlex'} 获取公开文献……`);
  try {
    const response = await jsonRequest(searchUrl(source, $('query').value));
    const papers = (source === 'crossref' ? crossrefPapers : openAlexPapers)(response);
    setPapers(papers);
    status('search-status', papers.length ? `本次在线检索返回 ${papers.length} 篇 · ${new Date().toLocaleString('zh-CN')} · 非实时订阅` : '没有匹配论文，请调整关键词或切换文献源。');
  } catch (error) { status('search-status', error.message + ' 可切换来源，或继续阅读现有论文。'); }
  finally { button.disabled = false; }
});
$('examples').addEventListener('click', () => {
  if (!state.examples.length) { status('search-status', '示例尚未加载，请刷新网页重试。'); return; }
  setPapers(state.examples); status('search-status', '已切回公开示例；示例为固定快照，在线检索请点击「检索论文」。');
});
$('analyze').addEventListener('click', async () => {
  if (!state.selected || state.analyzing) return;
  const key = $('api-key').value.trim();
  if (!key) { $('model-settings').open = true; $('api-key').focus(); status('ai-status', '请先填写你自己的 DeepSeek API Key，或复制提示词使用。'); return; }
  const paper = state.selected;
  state.analyzing = true; $('analyze').disabled = true;
  status('ai-status', '正在向 DeepSeek 发送本篇公开标题与摘要……');
  try {
    const response = await jsonRequest('https://api.deepseek.com/chat/completions', {
      method: 'POST', headers: {'Content-Type': 'application/json', Authorization: 'Bearer ' + key},
      body: JSON.stringify({model: $('model').value, messages: [{role: 'user', content: makePrompt(paper)}], stream: false, max_tokens: 1800})
    }, 60000);
    state.analyses.set(paper.id, parseAnalysis(response?.choices?.[0]?.message?.content));
    if (state.selected.id === paper.id) { showAnalysis(); status('ai-status', '分析完成。请核对原文，尤其是方法示意与实验结论。'); }
  } catch (error) { if (state.selected.id === paper.id) status('ai-status', error.message); }
  finally { state.analyzing = false; $('analyze').disabled = false; }
});
$('copy-prompt').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('prompt').value); status('copy-status', '已复制'); }
  catch { $('prompt').focus(); $('prompt').select(); status('copy-status', '请按 Ctrl+C 或长按复制'); }
});
function download(text, filename, type) {
  const url = URL.createObjectURL(new Blob([text], {type}));
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename;
  document.body.append(anchor); anchor.click(); anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$('download-ris').addEventListener('click', () => {
  if (state.selected) download(ris(state.selected), 'ai4robot-paper.ris', 'application/x-research-info-systems;charset=utf-8');
});
$('note-form').addEventListener('submit', event => {
  event.preventDefault(); draftNote();
  try { localStorage.setItem(noteKey(state.selected), JSON.stringify(state.notes.get(state.selected.id))); status('note-status', '已保存到本浏览器'); }
  catch { status('note-status', '浏览器无法保存，请立即导出 Markdown。'); }
});
$('download-note').addEventListener('click', () => {
  if (!state.selected) return;
  draftNote();
  download(noteMarkdown(state.selected, state.notes.get(state.selected.id), state.analyses.get(state.selected.id)), 'ai4robot-reading-note.md', 'text/markdown;charset=utf-8');
});
for (const k of noteFields) $('note-' + k).addEventListener('input', () => status('note-status', '有未保存修改'));
try {
  const snapshot = await jsonRequest('./papers.json');
  if (!Array.isArray(snapshot.papers) || !snapshot.papers.length) throw new Error('示例数据为空。');
  state.examples = snapshot.papers;
  setPapers(state.examples);
  status('search-status', `公开示例 ${snapshot.papers.length} 篇 · 元数据采集于 ${snapshot.fetchedAt.slice(0, 10)} · 可直接体验或在线检索`);
} catch { status('search-status', '示例暂未加载成功。可直接输入关键词在线检索，或刷新网页重试。'); }
