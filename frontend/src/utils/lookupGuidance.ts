import type { LookupState } from '../api';

export function lookupGuidance(state: LookupState | undefined, code: string, alreadyRetried = false) {
    const hasCode = Boolean(code.trim());
    const unresolved = typeof state === 'object' && state !== null && 'unresolved' in state;
    const inputHint = '请补充完整规范编号（含年份）。';
    if (state === 'demo_not_found') return { label: '未找到', title: '未找到匹配规范', hint: '虚构示例，不代表真实规范。', retry: false };
    if (state === 'not_found' || (unresolved && state.match_type === 'not_found')) {
        return {
            label: '未找到', title: '未找到匹配规范',
            hint: hasCode ? '请核对名称、编号及年份。' : inputHint, retry: false,
        };
    }
    if (unresolved && state.match_type === 'ambiguous') {
        return { label: '多个候选', title: '找到多个可能的版本', hint: inputHint, retry: false };
    }
    if (unresolved && state.match_type === 'source_unavailable') {
        return {
            label: '来源暂不可用', title: '来源暂不可用，未能核实',
            hint: hasCode ? '可先查看右侧来源。' : inputHint, retry: false,
        };
    }
    if (state === 'error') {
        return {
            label: '查询失败', title: '本次查询未完成',
            hint: hasCode ? '请检查网络连接。' : inputHint,
            retry: hasCode && !alreadyRetried,
        };
    }
    return null;
}
