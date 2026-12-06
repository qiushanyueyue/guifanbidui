import assert from 'node:assert/strict';
import test from 'node:test';
import { lookupGuidance } from '../src/utils/lookupGuidance.ts';

const unresolved = match_type => ({
    unresolved: true, match_type, message: '请稍后重试', candidates: [],
});

test('a genuine miss stays a miss and does not offer retry', () => {
    for (const value of ['not_found', unresolved('not_found')]) {
        assert.deepEqual(lookupGuidance(value, 'GB 12345-2026'), {
            label: '未找到', title: '未找到匹配规范', hint: '请核对名称、编号及年份。', retry: false,
        });
    }
});

test('name-only rows that did not resolve point to a full code instead of re-trying', () => {
    for (const value of ['not_found', 'error', unresolved('source_unavailable'), unresolved('ambiguous')]) {
        const guidance = lookupGuidance(value, '   ');
        assert.equal(guidance.retry, false);
        assert.match(guidance.hint, /完整规范编号（含年份）/);
    }
});

test('with a code, availability and ambiguity still differ from a transport failure', () => {
    const code = 'GB 55001-2021';
    assert.equal(lookupGuidance(unresolved('source_unavailable'), code).retry, false);
    assert.equal(lookupGuidance(unresolved('ambiguous'), code).retry, false);
    assert.equal(lookupGuidance('error', code).retry, true);
    assert.equal(lookupGuidance('error', code, true).retry, false);
    assert.equal(lookupGuidance('loading', code), null);
});
