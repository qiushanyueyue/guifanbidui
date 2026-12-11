import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const inputSection = await readFile(new URL('../src/components/InputSection.tsx', import.meta.url), 'utf8');
const comparisonTable = await readFile(new URL('../src/components/ComparisonTable.tsx', import.meta.url), 'utf8');
const exportModal = await readFile(new URL('../src/components/ExportModal.tsx', import.meta.url), 'utf8');
const modalCss = await readFile(new URL('../src/components/StandardDetailModal.css', import.meta.url), 'utf8');
const app = await readFile(new URL('../src/App.tsx', import.meta.url), 'utf8');
const appCss = await readFile(new URL('../src/App.css', import.meta.url), 'utf8');

test('primary flow is named as one-click extraction and verification', () => {
  assert.match(inputSection, /提取并查新/);
  assert.match(inputSection, /重新查新/);
});

test('the browser tab and site header share the same vector icon', async () => {
  const html = await readFile(new URL('../index.html', import.meta.url), 'utf8');
  const icon = html.match(/rel="icon" type="image\/svg\+xml" href="([^"]+)"/)?.[1];
  assert.equal(icon, '/standard-check.svg');
  assert.ok(app.includes(`src="${icon}" alt=""`));
  const graphic = await readFile(new URL(`../public${icon}`, import.meta.url), 'utf8');
  assert.match(graphic, /viewBox="0 0 24 24"/);
});

test('results expose the dataset update time and responsive table affordances', () => {
  assert.match(comparisonTable, /数据更新时间/);
  assert.match(comparisonTable, /Asia\/Shanghai/);
  assert.match(comparisonTable, /className="results-toolbar"/);
  assert.match(comparisonTable, /className="table-scroll"/);
});

test('primary interface does not use emoji as controls or section icons', () => {
  for (const source of [app, inputSection]) {
    assert.doesNotMatch(source, /[📄📝⚡🔍📑]/u);
  }
});

test('compact desktop source actions restore a 44px mobile touch target', () => {
  assert.match(appCss, /\.source-action\s*\{[\s\S]*?min-height:\s*36px/);
  assert.match(appCss, /@media\s*\(max-width:\s*768px\)[\s\S]*?\.source-action\s*\{[\s\S]*?min-height:\s*44px/);
});

test('results use a stable row identity instead of code-only keys', () => {
  assert.match(app, /WeakMap/);
  assert.match(app, /getResultKey\(std\)/);
  assert.match(comparisonTable, /getResultKey\(standard\)/);
  assert.match(comparisonTable, /getResultKey\(std\)/);
});

test('export preview uses the same stable row identity as the results table', () => {
  assert.match(exportModal, /getResultKey\(std\)/);
  assert.doesNotMatch(app, /legacyKey/);
});

test('source search links remain available when the local lookup is missing', () => {
  assert.match(comparisonTable, /result\?\.soujianzhu_url\s*\|\|/);
  assert.match(comparisonTable, /standard\.name\s*\|\|\s*standard\.code/);
  assert.match(comparisonTable, /搜建筑搜索/);
  assert.match(comparisonTable, /工标网搜索/);
});

test('csres actions keep one compact polished button style and soujianzhu remains a secondary link', () => {
  assert.doesNotMatch(comparisonTable, /sourceActionStyle/);
  assert.match(appCss, /\.source-action\s*\{[\s\S]*?width:\s*84px/);
  assert.match(appCss, /\.source-action\s*\{[\s\S]*?border-radius:\s*7px/);
  assert.match(appCss, /\.source-action:hover/);
  assert.match(appCss, /\.source-action:focus-visible/);
  assert.match(comparisonTable, /row-meta-link--soujianzhu/);
  assert.match(comparisonTable, /row-meta-link--search/);
  assert.match(comparisonTable, /source-action--csres/);
  assert.match(comparisonTable, /source-action--csres-search/);
});

test('extraction drops rows whose name and code are both blank', () => {
  assert.match(app, /const nonEmptyStandards = extracted\.filter/);
  assert.match(app, /standard\.code\?\.trim\(\)/);
  assert.match(app, /standard\.name\?\.trim\(\)/);
  assert.match(app, /setStandards\(nonEmptyStandards\)/);
  assert.match(app, /checkStandards\(nonEmptyStandards\)/);
});

test('revision-missing results explicitly drive the code highlight', () => {
  assert.match(comparisonTable, /matchType\s*===\s*['"]revision_missing['"]/);
  assert.match(comparisonTable, /revisionMismatch/);
});

test('exact matches are presented as fully consistent without pending verification text', () => {
  assert.match(comparisonTable, /exact:\s*'完全一致'/);
  assert.match(comparisonTable, /const isExact = matchType === 'exact'/);
  assert.match(comparisonTable, /const isConsistent = isExact \? matchLabel/);
  assert.match(comparisonTable, /result\.business_conclusion \|\| result\.status_label \|\| statusLabel\(result\.status\)/);
  assert.match(comparisonTable, /· 完全一致 \$\{batchCounts\.exact\}/);
});

test('unknown is reserved for exceptional cases and shown as temporarily unconfirmed', () => {
  assert.doesNotMatch(comparisonTable, /待核验/);
  assert.match(comparisonTable, /暂无法确认/);
  assert.match(comparisonTable, />规范状态</);
});

test('empty results keep an actionable row and do not auto-check', () => {
  assert.doesNotMatch(comparisonTable, /if\s*\(standards\.length\s*===\s*0\)\s*return\s+null/);
  assert.match(comparisonTable, /className="empty-state-row"/);
  assert.match(comparisonTable, /aria-label="新增规范名称"/);
  assert.match(comparisonTable, /aria-label="新增规范编号"/);
  assert.match(comparisonTable, /暂无待查规范/);
  assert.match(comparisonTable, /加入查新列表/);
  assert.match(comparisonTable, /event\.key === 'Enter'/);
  assert.doesNotMatch(comparisonTable, /onChange=\{\(event\)[\s\S]{0,220}onUpdate\?\.\(0/);
});

test('table and export modal keep overflow inside their own containers', () => {
  assert.match(appCss, /\.table-scroll\s*\{[\s\S]*?overflow-x:\s*auto/);
  assert.match(appCss, /\.table-scroll\s*\{[\s\S]*?max-width:\s*100%/);
  assert.match(appCss, /\.comparison-grid\s*\{[\s\S]*?min-width:\s*1160px/);
  assert.match(exportModal, /className="modal-overlay export-modal-overlay"/);
  assert.match(exportModal, /className="modal-content export-modal-content"/);
  assert.match(exportModal, /className="modal-body export-modal-body"/);
  assert.match(exportModal, /className="standard-list export-standard-list"/);
  assert.match(exportModal, /className="export-preview-text"/);
  assert.match(modalCss, /\.export-modal-content\s*\{/);
  assert.match(modalCss, /\.export-standard-list\s*\{[\s\S]*?overflow:\s*auto/);
  assert.match(modalCss, /@media\s*\(max-width:\s*720px\)/);
  assert.match(modalCss, /\.export-modal-body\s*\{[\s\S]*?flex-direction:\s*column/);
});

test('clipboard success is shown only after a completed write and failure selects text', () => {
  assert.match(exportModal, /await navigator\.clipboard\.writeText\(previewText\)/);
  assert.match(exportModal, /catch\s*\{\s*previewRef\.current\?\.focus\(\);\s*previewRef\.current\?\.select\(\);/);
  assert.doesNotMatch(exportModal, /alert\('已复制/);
});

test('the bottom explanation reuses both result badge colors and labels them independently of status', () => {
  assert.match(comparisonTable, /aria-label="查新说明"[\s\S]*?match-badge--csres">工标网核验[\s\S]*?match-badge--reference">非工标网匹配/);
  assert.match(comparisonTable, /match-badge--\$\{matchTone\}/);
  assert.match(appCss, /\.match-badge--csres\s*\{\s*background: #ccebd8/);
  assert.match(appCss, /\.match-badge--reference\s*\{\s*background: #e9f6ed/);
  assert.match(appCss, /\.match-badge\s*\{[\s\S]*?border: none/);
  assert.doesNotMatch(appCss, /\.match-badge--reference\s*\{[^}]*border/);
  assert.match(comparisonTable, /<h3>匹配来源<\/h3>[\s\S]*?<h3>结果状态<\/h3>/);
  assert.doesNotMatch(appCss, /\.results-note-groups\s*\{[^}]*max-width/);
  assert.match(appCss, /\.results-note-list--statuses\s*\{\s*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
  assert.match(appCss, /@media \(max-width: 768px\)\s*\{[\s\S]*?\.results-note-groups\s*\{\s*grid-template-columns: minmax\(0, 1fr\)/);
  assert.match(comparisonTable, /className="results-note-header"[\s\S]*?正式出图或审查，以发布机构原文为准。/);
});

test('detail omits empty metadata groups and preserves the partial-repeal distinction', async () => {
  const detail = await readFile(new URL('../src/components/StandardDetailModal.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(detail, /爬取|暂无替代说明|本规范适用于\.\.\./);
  assert.match(detail, /fields\.length > 0/);
  assert.match(detail, /timeline\.length > 0/);
  assert.match(detail, /summary &&/);
  assert.match(detail, /不代表整本规范废止/);
});
