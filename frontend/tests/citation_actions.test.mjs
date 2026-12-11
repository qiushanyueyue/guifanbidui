import assert from 'node:assert/strict';
import test from 'node:test';
import { acceptedCitation, explicitReplacement, resultForCitation, withEdition } from '../src/utils/citationActions.ts';
import { decodePlainText, extractLocalReferences } from '../src/utils/localDocument.ts';
import { detailValue, mandatoryClauseLabel } from '../src/utils/detailFields.ts';

const live = { status: 'current', code: 'GB/T 50010-2010', name: '混凝土结构设计标准',
    edition: '2024年版', amendment: '局部修订', recommended_citation: '《混凝土结构设计标准》GB/T 50010-2010（2024年版+局部修订）' };

test('recommendation carries exact name, code, edition and amendment without duplicating the version', () => {
    for (const match_type of ['revision_missing','code_type_mismatch','code_incomplete','name_mismatch']) {
        const citation = acceptedCitation({ ...live, match_type });
        assert.equal(citation.name, live.name);
        assert.equal(citation.code, live.code);
        assert.equal(citation.edition, '2024年版+局部修订');
        assert.equal(withEdition(citation.code, citation.edition), 'GB/T 50010-2010（2024年版+局部修订）');
    }
    assert.equal(acceptedCitation({...live, match_type:'code_mismatch'}), null);
    assert.equal(acceptedCitation({...live, match_type:'name_mismatch', source_conflict:true}), null);
});

test('only a single explicit exact usable successor can replace an inactive citation', () => {
    const old = { code: 'GB 50010-2002', name: '旧规范', status: 'abolished', replaced_by: live.code };
    assert.equal(explicitReplacement(old), live.code);
    assert.equal(resultForCitation(old, {}), undefined);
    assert.equal(resultForCitation(old, {[live.code]:live}), live);
    for (const changed of [{...live, status:'upcoming'}, {...live,status:'unknown'}, {...live,source_conflict:true},
        {...live,code:'GB 50010-2010'}]) {
        assert.equal(resultForCitation(old,{[live.code]:changed}), undefined);
    }
    for (const changed of [{...old, replaced_by:'GB/T 50010-2010; GB 55008-2021'}, {...old,replaced_by:old.code},
        {...old, match_type:'code_mismatch'}, {...old,replaced_by:null,replaces:live.code}]) {
        assert.equal(explicitReplacement(changed), null);
    }
});

test('local file extraction retains citation fields without sending unstructured project text', () => {
    const t = '虚构项目_仅本机_9B71；锚点 PZ-12/L7；35 kPa，C35。\n(1)《混凝土结构设计标准》ＧＢ／Ｔ ５００１０－２０１０（2024年版）\n(2)《混凝土结构通用规范》（GB 55008-2021）\n(3) GB 55008-2021';
    const rows = extractLocalReferences(t);
    assert.deepEqual(rows.map(({name, code, edition})=> [name,code,edition]), [
        ['混凝土结构设计标准','GB/T 50010-2010','2024年版'], ['混凝土结构通用规范','GB 55008-2021',null]
    ]);
    assert.equal(extractLocalReferences('虚构项目 PZ-12/L7；35 kPa').length,0);
    assert.equal(decodePlainText(new Uint8Array([255,254,65,0])), 'A');
});

test('only real clause states are displayed', () => {
    assert.equal(detailValue(' unknown ', '—'), undefined);
    assert.equal(mandatoryClauseLabel('partially_repealed'), '部分已废止');
    assert.equal(mandatoryClauseLabel('unknown'), undefined);
});
