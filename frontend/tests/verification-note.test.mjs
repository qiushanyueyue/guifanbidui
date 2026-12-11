import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import ts from 'typescript';

const source = await readFile(new URL('../src/utils/verificationNote.ts', import.meta.url), 'utf8');
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } });
const { hasCsresEvidence, verificationNote } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`);
const ref = (name, status = 'current') => ({ name, status, url: 'https://example.test/item', parse_status: 'ok' });

test('requires real CSRES status evidence for the regular green match', () => {
  assert.equal(hasCsresEvidence([ref('csres')]), true);
  assert.equal(hasCsresEvidence([ref('csres', 'unknown'), ref('soujianzhu')]), false);
  assert.equal(hasCsresEvidence([{...ref('csres'), url: null}]), false);
});

test('shows one short note without turning inclusion into status evidence', () => {
  assert.equal(verificationNote([ref('ndls')], false), '核验：国家数字标准馆');
  assert.equal(verificationNote([ref('soujianzhu', 'unknown')], false), '人工确认收录（非工标网）');
  assert.equal(verificationNote([ref('csres'), ref('soujianzhu')], true), '来源冲突');
});
