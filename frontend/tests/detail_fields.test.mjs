import assert from 'node:assert/strict';
import test from 'node:test';
import { detailFields, detailValue } from '../src/utils/detailFields.ts';

test('detail displays only real metadata and falls back to the canonical dates when detail is sparse', () => {
    const fields = detailFields(
        { publish_date: '2012-03-30', implement_date: '2012-09-01' },
        { release_date: '-', implement_date: ' — ', pages: '', englishName: 'Codes for accessibility design',
          department: '中华人民共和国住房和城乡建设部', ccs: '暂无数据' },
    );
    assert.deepEqual(fields.map(({ label, value }) => [label, value]), [
        ['发布日期', '2012-03-30'], ['实施日期', '2012-09-01'],
        ['发布部门', '中华人民共和国住房和城乡建设部'], ['英文名称', 'Codes for accessibility design'],
    ]);
    assert.equal(detailValue('－', '未收录', undefined), undefined);
    assert.deepEqual(detailFields({}, { obsolete_date: '-', drafting_unit: ' ' }), []);
});
