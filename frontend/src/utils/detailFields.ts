import type { SearchResult, StandardDetail } from '../api';

const absent = /^(?:[-–—－]+|暂无|暂无数据|无|未知|未收录|未提供|不详|n\/a|null|unknown)$/i;

export function detailValue(...values: (string | null | undefined)[]): string | undefined {
    return values.map(value => value?.trim()).find(value => value && !absent.test(value));
}

export function mandatoryClauseLabel(value: string | null | undefined): string | undefined {
    switch (value?.trim().toLowerCase()) {
        case 'current': return '现行';
        case 'partially_repealed': return '部分已废止';
        case 'repealed': return '已废止';
        case 'conflict': return '来源冲突，暂无法确认';
        default: return undefined;
    }
}

export function detailFields(result: SearchResult, details?: StandardDetail) {
    return [
        { label: '发布日期', value: detailValue(details?.publish_date, details?.release_date, result.publish_date) },
        { label: '实施日期', value: detailValue(details?.implement_date, result.implement_date) },
        { label: '废止日期', value: detailValue(details?.abolish_date, details?.obsolete_date, result.abolish_date) },
        { label: '发布部门', value: detailValue(details?.issuing_authority, details?.department, result.issuing_authority) },
        { label: '版次', value: detailValue(details?.edition, result.edition) },
        { label: '局部修订说明', value: detailValue(details?.amendment, result.amendment) },
        { label: '英文名称', value: detailValue(details?.englishName), wide: true },
        { label: '归口单位', value: detailValue(details?.technical_committee) },
        { label: '起草单位', value: detailValue(details?.drafting_unit) },
        { label: '出版社', value: detailValue(details?.publisher) },
        { label: '页数', value: detailValue(details?.pages) },
        { label: 'ICS分类', value: detailValue(details?.ics) },
        { label: '中标分类', value: detailValue(details?.ccs) },
    ].filter(field => field.value);
}
