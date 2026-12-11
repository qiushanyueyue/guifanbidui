import assert from 'node:assert/strict';
import test from 'node:test';

import { filterStandardCandidatesLocally } from '../src/utils/localFilter.ts';

test('strips unrelated project overview prose and keeps only standard citations', () => {
  const input = `一、工程概况
本项目为XX市第一人民医院门诊楼，建设单位为XX卫健委，总建筑面积38500㎡，地上6层，地下2层。
二、设计依据
本工程设计严格执行《建筑结构可靠性设计统一标准》GB 50068-2018、《建筑抗震设计规范》GB 50011-2010（2016年版）以及现行《建筑设计防火规范》GB 50016-2014（2018年版）。主体采用钢筋混凝土框架结构，混凝土强度等级C35。`;

  const result = filterStandardCandidatesLocally(input);

  assert.equal(result.candidateCount, 3);
  assert.equal(result.wasTrimmed, true);
  assert.match(result.filteredText, /《建筑结构可靠性设计统一标准》GB 50068-2018/);
  assert.match(result.filteredText, /《建筑抗震设计规范》GB 50011-2010（2016年版）/);
  assert.match(result.filteredText, /《建筑设计防火规范》GB 50016-2014（2018年版）/);
  assert.doesNotMatch(result.filteredText, /第一人民医院|卫健委|38500|框架结构|C35/);
});

test('keeps bare standard lines without book-title quotes and official documents', () => {
  const input = `设计依据：
民用建筑设计统一标准 GB 50352-2019
《公路工程基本建设项目设计文件编制办法》
GB 50157-2003`;

  const result = filterStandardCandidatesLocally(input);

  assert.equal(result.candidateCount, 3);
  assert.match(result.filteredText, /民用建筑设计统一标准 GB 50352-2019/);
  assert.match(result.filteredText, /《公路工程基本建设项目设计文件编制办法》/);
  assert.match(result.filteredText, /GB 50157-2003/);
  assert.doesNotMatch(result.filteredText, /设计依据/);
});

test('returns empty candidates when pasted text contains no standard references', () => {
  const input = '本项目位于北京市朝阳区，总建筑面积5000平方米，结构形式为框架结构。';
  const result = filterStandardCandidatesLocally(input);

  assert.equal(result.candidateCount, 0);
  assert.equal(result.filteredText, '');
});
