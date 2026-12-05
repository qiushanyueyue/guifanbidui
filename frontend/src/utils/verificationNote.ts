import type { SourceInfo } from '../api';

const names: Record<string, string> = {
    csres: '工标网',
    soujianzhu: '搜建筑',
    ndls: '国家数字标准馆',
    mohurd: '住建部',
    samr: '市场监管总局',
    openstd: '国家标准全文公开',
};

function hasEvidence(s: SourceInfo): boolean {
    return Boolean(s.url) && Boolean(s.status)
        && !['unknown', 'conflict'].includes(s.status) && s.parse_status === 'ok';
}

export function hasCsresEvidence(sources: SourceInfo[]): boolean {
    return sources.some(s => s.name === 'csres' && hasEvidence(s));
}

export function verificationNote(sources: SourceInfo[], conflict: boolean): string {
    if (conflict) return '来源冲突';
    const active = sources.filter(hasEvidence);
    const verified = ['csres', 'mohurd', 'samr', 'openstd', 'ndls', 'soujianzhu']
        .find(name => active.some(s => s.name === name));
    if (verified) return `核验：${names[verified]}`;
    return '人工确认收录（非工标网）';
}
