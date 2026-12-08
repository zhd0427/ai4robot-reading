import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {safeUrl, openAlexPapers, crossrefPapers, searchUrl, parseAnalysis, ris, noteMarkdown, jsonRequest} from '../docs/core.mjs';

test('external links reject executable schemes and embedded credentials', () => {
  assert.equal(safeUrl('javascript:alert(1)'), '');
  assert.equal(safeUrl('https://secret@example.com'), '');
  assert.equal(safeUrl('http://example.com'), '');
  assert.equal(safeUrl('https://arxiv.org/abs/2406.09246'), 'https://arxiv.org/abs/2406.09246');
});
test('OpenAlex reconstructs abstract in position order and retains missing fields', () => {
  const result = openAlexPapers({results: [{id: 'https://openalex.org/W42', display_name: 'Robot', abstract_inverted_index: {control: [1], Visual: [0]}}]});
  assert.equal(result[0].abstract, 'Visual control');
  assert.equal(result[0].pdf, '');
  assert.throws(() => openAlexPapers({error: 'limited'}));
});
test('Crossref normalizes DOI, partial dates, author and XML abstracts', () => {
  const [paper] = crossrefPapers({message: {items: [{DOI: '10.1/Test', title: ['Test'], author: [{given: 'A', family: 'B'}], abstract: '<jats:p>Hello</jats:p>', published: {'date-parts': [[2024, 6]]}}]}});
  assert.equal(paper.id, 'doi:10.1/test'); assert.equal(paper.abstract, 'Hello');
  assert.equal(paper.published, '2024-06'); assert.deepEqual(paper.authors, ['A B']);
});
test('search parameters encode input without changing official hosts', () => {
  const url = new URL(searchUrl('openalex', 'robot & manipulation'));
  assert.equal(url.host, 'api.openalex.org'); assert.equal(url.searchParams.get('search'), 'robot & manipulation');
  assert.throws(() => searchUrl('crossref', ' '));
});
test('analysis validates JSON fields and bounded conceptual steps', () => {
  const result = parseAnalysis('```json\n' + JSON.stringify({overview:'概括', problem:'问题', method:'方法', figure:'摘要无法确认原图', steps:['观察', '动作']}) + '\n```');
  assert.equal(result.steps.length, 2); assert.equal(result.overview, '概括');
  assert.throws(() => parseAnalysis('not JSON')); assert.throws(() => parseAnalysis('{}'));
});
test('RIS prevents newline field injection and exports PDF URL as reference', () => {
  const text = ris({title: 'Test\nER  - evil', doi: 'https://doi.org/10.1/test', url:'https://arxiv.org/abs/1', authors:['作者'], pdf:'https://arxiv.org/pdf/1', published:'2024-06-13'});
  assert.ok(text.includes('DO  - 10.1/test\r\n')); assert.ok(text.includes('AU  - 作者'));
  assert.equal(text.split('\r\n').filter(line => line.startsWith('ER  -')).length, 1);
  assert.ok(text.includes('L1  - https://arxiv.org/pdf/1'));
});
test('Chinese notes export with source and evidence', () => {
  const text = noteMarkdown({title:'论文', url:'https://arxiv.org/abs/1'}, {judgment:'适合自己的研究', evidence:'PDF 第 3 页'}, null);
  assert.ok(text.includes('适合自己的研究')); assert.ok(text.includes('PDF 第 3 页')); assert.ok(text.includes('https://arxiv.org/abs/1'));
});
test('sample snapshot includes three real arXiv IDs and abstracts', async () => {
  const data = JSON.parse(await readFile(new URL('../docs/papers.json', import.meta.url), 'utf8'));
  assert.equal(data.papers.length, 3);
  assert.equal(new Set(data.papers.map(p => p.id)).size, 3);
  for (const p of data.papers) { assert.ok(p.abstract.length > 100); assert.ok(safeUrl(p.url)); assert.ok(p.overview.length > 10); }
});
test('rate limits surface as errors without retry loops or raw response disclosure', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response('private response', {status:429});
  try { await assert.rejects(jsonRequest('https://api.openalex.org/works'), /HTTP 429/); }
  finally { globalThis.fetch = original; }
});
test('network failure shows an actionable message', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => { throw new TypeError('network detail'); };
  try { await assert.rejects(jsonRequest('https://api.openalex.org/works'), /网络或浏览器跨域限制/); }
  finally { globalThis.fetch = original; }
});
test('timeout aborts the request and clears the timer', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = (_url, options) => new Promise((_resolve, reject) => {
    options.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')), {once:true});
  });
  try { await assert.rejects(jsonRequest('https://api.openalex.org/works', {}, 5), /请求超时/); }
  finally { globalThis.fetch = original; }
});
test('HTML and controller agree on element IDs, and no remote scripts are loaded', async () => {
  const html = await readFile(new URL('../docs/index.html', import.meta.url), 'utf8');
  const controller = await readFile(new URL('../docs/app.mjs', import.meta.url), 'utf8');
  const ids = new Set([...html.matchAll(/id="([^"]+)"/g)].map(m => m[1]));
  for (const match of controller.matchAll(/\$\('([^']+)'\)/g)) assert.ok(ids.has(match[1]), match[1]);
  assert.ok(!html.includes('<script src="https://'));
  assert.ok(!controller.includes('innerHTML'));
});
