import assert from 'node:assert/strict';
import test from 'node:test';
import { isExampleMiss, EXAMPLE_MISS_CODE, EXAMPLE_MISS_NAME } from '../src/utils/exampleMiss.ts';
import { lookupGuidance } from '../src/utils/lookupGuidance.ts';

test('the built-in example is a reserved marker with an explicit, non-retry missing result', () => {
    assert.ok(isExampleMiss(EXAMPLE_MISS_CODE, EXAMPLE_MISS_NAME));
    assert.equal(isExampleMiss(EXAMPLE_MISS_CODE, '不同名称'), false);
    assert.equal(isExampleMiss('GB 55008-2021', EXAMPLE_MISS_NAME), false);
    assert.equal(lookupGuidance('demo_not_found', EXAMPLE_MISS_CODE).retry, false);
    assert.match(lookupGuidance('demo_not_found', EXAMPLE_MISS_CODE).hint, /虚构示例/);
});
