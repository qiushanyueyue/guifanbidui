import { detailValue, mandatoryClauseLabel } from '../utils/detailFields';
import { lookupGuidance } from '../utils/lookupGuidance';
import { hasCsresEvidence, verificationNote } from '../utils/verificationNote';
import React, { useState } from 'react';
import { api, isInactiveStatus, isMatchedResult, isUnresolvedLookup, STATUS_NOT_TRANSFERABLE, statusLabel, type LookupState, type StandardInfo, type SearchResult, type Stats } from '../api';
import { StandardDetailModal } from './StandardDetailModal';
import { FeedbackModal } from './FeedbackModal';
import { openCsresSearch } from '../utils/csres';

const formatDataUpdatedAt = (value: string | null): string => {
    if (!value) return '暂无';
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return '暂无';
    return new Intl.DateTimeFormat('zh-CN', {
        timeZone: 'Asia/Shanghai',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
    }).format(parsed).replaceAll('/', '.');
};

interface ComparisonTableProps {
    standards: StandardInfo[];
    resultsMap: Record<string, LookupState>;
    onCheckSingle: (code: string, name?: string, edition?: string | null, resultKey?: string) => Promise<void>;
    onSelectCandidate?: (index: number, candidate: SearchResult) => void;
    onOpenExport?: () => void;
    getResultKey: (standard: StandardInfo) => string;
    onClear?: () => void;
    onAdd?: () => void;
    onRemove?: (index: number) => void;
    onUpdate?: (index: number, field: keyof StandardInfo, value: string) => void;
    checkTrigger?: number;
    stats?: Stats;
}

export const ComparisonTable: React.FC<ComparisonTableProps> = ({
    standards,
    resultsMap,
    onCheckSingle,
    onSelectCandidate,
    onOpenExport,
    getResultKey,
    onClear,
    onAdd,
    onRemove,
    onUpdate,
    stats
}) => {
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [selectedStandard, setSelectedStandard] = useState<{
        detail: SearchResult;
        identifiedName: string | null;
        identifiedCode: string | null;
    } | null>(null);

    const [isFeedbackOpen, setIsFeedbackOpen] = useState(false);
    const [feedbackStandard, setFeedbackStandard] = useState<{ name: string, code: string } | null>(null);
    const [filter, setFilter] = useState<'all' | 'issues' | 'obsolete' | 'update' | 'not_found'>('all');
    const [emptyDraft, setEmptyDraft] = useState({ name: '', code: '' });

    const [intakeEnabled, setIntakeEnabled] = useState(false);
    React.useEffect(() => {
        const controller = new AbortController();
        api.isStandardIntakeEnabled(controller.signal)
            .then(enabled => { if (!controller.signal.aborted) setIntakeEnabled(enabled); })
            .catch(() => { if (!controller.signal.aborted) setIntakeEnabled(false); });
        return () => controller.abort();
    }, []);

    // checkStandard logic REMOVED (moved to App.tsx)

    // global checkTrigger effect REMOVED (handled in App.tsx)

    const handleViewDetail = (detail: SearchResult, std: StandardInfo) => {
        setSelectedStandard({
            detail,
            identifiedName: std.name,
            identifiedCode: std.code
        });
        setIsModalOpen(true);
    };

    const handleFeedback = (std: StandardInfo) => {
        setFeedbackStandard({
            name: std.name || '',
            code: std.code
        });
        setIsFeedbackOpen(true);
    };

    const commitEmptyDraft = () => {
        const name = emptyDraft.name.trim();
        const code = emptyDraft.code.trim();
        if (!name && !code) return;
        if (onUpdate) {
            onUpdate(0, 'name', name);
            onUpdate(0, 'code', code);
        } else {
            onAdd?.();
        }
        setEmptyDraft({ name: '', code: '' });
    };

    const handleEmptyDraftKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
        if (event.key === 'Enter') {
            event.preventDefault();
            commitEmptyDraft();
        }
    };

    const visibleStandards = standards
        .map((standard, index) => ({ standard, index, result: resultsMap[getResultKey(standard)] }))
        .filter(({ result }) => {
            if (filter === 'all') return true;
            if (filter === 'not_found') return result === 'not_found' || result === 'demo_not_found';
            if (!isMatchedResult(result)) return filter === 'issues';
            if (filter === 'obsolete') return ['obsolete', 'replaced'].includes(result.match_type || '') || isInactiveStatus(result.status);
            if (filter === 'update') return ['revision_missing', 'code_type_mismatch', 'code_mismatch', 'name_mismatch', 'code_incomplete'].includes(result.match_type || '');
            return result.match_type !== 'exact' && result.match_type !== 'document_match';
        });

    const batchCounts = standards.reduce(
        (counts, standard) => {
            const result = resultsMap[getResultKey(standard)];
            if (result === 'loading') counts.loading += 1;
            else if (result === 'not_found' || result === 'demo_not_found') counts.notFound += 1;
            else if (isUnresolvedLookup(result) || result === 'error') counts.issues += 1;
            else if (isMatchedResult(result)) {
                if (result.match_type === 'exact') counts.exact += 1;
                else if (['obsolete', 'replaced'].includes(result.match_type || '') || isInactiveStatus(result.status)) counts.obsolete += 1;
                else if (result.match_type !== 'document_match') counts.issues += 1;
            }
            if (result && result !== 'loading') counts.completed += 1;
            return counts;
        },
        { exact: 0, issues: 0, obsolete: 0, notFound: 0, loading: 0, completed: 0 },
    );

    return (
        <div className="comparison-table">
            <div className="results-header">
                <div className="results-title-block">
                    <h2>2. 查新结果</h2>
                    <div className="dataset-status" aria-live="polite">
                        {stats ? (
                            <>数据库 {stats.count} 条 · 数据更新时间 {formatDataUpdatedAt(stats.last_updated)}</>
                        ) : (
                            '加载统计中...'
                        )}
                    </div>
                </div>
                <div className="results-actions">
                    {standards.length > 0 && onOpenExport && (
                        <button className="btn-primary" onClick={onOpenExport}>导出规范引用</button>
                    )}
                    <button className="btn-secondary" onClick={onAdd}>新增一行</button>
                    <button className="btn-danger" onClick={onClear}>清空表格</button>
                </div>
            </div>

            <div className="results-toolbar">
                {standards.length > 0 ? (
                    <div className="filter-group" role="group" aria-label="结果筛选">
                        {([
                            ['all', '全部'], ['issues', '仅问题'], ['obsolete', '已废止'], ['update', '需更新'], ['not_found', '未找到'],
                        ] as const).map(([value, label]) => (
                            <button
                                className={`filter-button${filter === value ? ' is-active' : ''}`}
                                key={value}
                                onClick={() => setFilter(value)}
                            >{label}</button>
                        ))}
                    </div>
                ) : (
                    <span className="empty-toolbar-hint">还没有待查规范，先在下方填写名称和编号</span>
                )}
                <span className="results-summary" aria-live="polite">
                    {standards.length > 0
                        ? `${batchCounts.loading > 0 ? `正在查新 ${batchCounts.completed}/${standards.length} · ` : ''}本次识别 ${standards.length} 条 · 完全一致 ${batchCounts.exact} · 需修改 ${batchCounts.issues} · 已废止 ${batchCounts.obsolete} · 未找到 ${batchCounts.notFound}`
                        : '尚未开始查新'}
                </span>
            </div>

            <div className="table-scroll" tabIndex={0} aria-label="规范查新结果表格，可横向滚动">
            <table className="comparison-grid">
                <colgroup>
                    <col style={{ width: '4%' }} />
                    <col style={{ width: '19%' }} />
                    <col style={{ width: '14%' }} />
                    <col style={{ width: '22%' }} />
                    <col style={{ width: '15%' }} />
                    <col style={{ width: '10.5%' }} />
                    <col style={{ width: '15.5%' }} />
                </colgroup>
                <thead>
                    <tr>
                        <th scope="col" className="col-center">序号</th>
                        <th scope="col">规范名称(识别)</th>
                        <th scope="col">规范编号(识别)</th>
                        <th scope="col">匹配规范</th>
                        <th scope="col" title="比对你的引用写法是否正确、是否需要修改">业务判定</th>
                        <th scope="col" className="col-center" title="匹配到的规范本身的官方实施状态">规范状态</th>
                        <th scope="col" className="col-center">操作</th>
                    </tr>
                </thead>
                <tbody>
                    {standards.length === 0 ? (
                        <tr className="empty-state-row">
                            <td className="empty-state-index">—</td>
                            <td>
                                <input
                                    className="empty-state-input"
                                    aria-label="新增规范名称"
                                    value={emptyDraft.name}
                                    onChange={(event) => {
                                        const value = event.target.value;
                                        setEmptyDraft((previous) => ({ ...previous, name: value }));
                                    }}
                                    onKeyDown={handleEmptyDraftKeyDown}
                                    placeholder="输入规范名称"
                                />
                            </td>
                            <td>
                                <input
                                    className="empty-state-input"
                                    aria-label="新增规范编号"
                                    value={emptyDraft.code}
                                    onChange={(event) => {
                                        const value = event.target.value;
                                        setEmptyDraft((previous) => ({ ...previous, code: value }));
                                    }}
                                    onKeyDown={handleEmptyDraftKeyDown}
                                    placeholder="输入规范编号，如 GB 50016-2014"
                                />
                            </td>
                            <td colSpan={4}>
                                <div className="empty-state-content">
                                    <strong>暂无待查规范</strong>
                                    <span>填写名称或编号后即可进入查新列表；也可以先粘贴文本，再点击“提取并查新”。</span>
                                    <button
                                        className="btn-secondary empty-state-add"
                                        type="button"
                                        onClick={commitEmptyDraft}
                                        disabled={!emptyDraft.name.trim() && !emptyDraft.code.trim()}
                                    >加入查新列表</button>
                                </div>
                            </td>
                        </tr>
                    ) : visibleStandards.map(({ standard: std, index }) => (
                            <StandardRowControlled
                                key={getResultKey(std)}
                                intakeEnabled={intakeEnabled}
                                index={index + 1}
                                standard={std}
                                resultStatus={resultsMap[getResultKey(std)]}
                                onCheck={() => onCheckSingle(std.code, std.name || undefined, std.edition || std.revision_year, getResultKey(std))}
                                onSelectCandidate={onSelectCandidate ? (candidate) => onSelectCandidate(index, candidate) : undefined}
                                onViewDetail={(result) => handleViewDetail(result, std)}
                                onRemove={() => onRemove && onRemove(index)}
                                onUpdate={(field, value) => onUpdate && onUpdate(index, field, value)}
                                onFeedback={() => handleFeedback(std)}
                            />
                        ))}
                </tbody>
            </table>
            </div>

            <aside className="results-note" aria-label="查新说明">
                <div className="results-note-head">
                    <strong>查新说明</strong>
                    <span className="results-note-disclaimer">正式出图或审查，以发布机构原文为准。</span>
                </div>
                <div className="results-note-columns">
                    <span><b>业务判定</b>（看你的引用写得对不对）：检查名称、编号、标准属性或修订版是否需要修改；「完全一致」的深浅绿区分核验来源。</span>
                    <span><b>规范状态</b>（看规范本身是否有效）：表示匹配到的规范当前官方实施状态（例如规范本身「现行」，但引用漏写修订版或写错 GB/JGJ，左侧会提示修改、右侧仍显示「现行」）。</span>
                </div>
                <div className="results-note-groups">
                    <section aria-label="匹配来源">
                        <h3>匹配来源</h3>
                        <ul className="results-note-list">
                            <li><b className="match-badge match-badge--csres">工标网核验</b><span>业务判定显示深绿，编号与名称一致且有工标网核验记录。</span></li>
                            <li><b className="match-badge match-badge--reference">非工标网匹配</b><span>业务判定显示浅绿，仅人工确认收录，仅供参考。</span></li>
                        </ul>
                    </section>
                    <section aria-label="查新结果">
                        <h3>结果状态</h3>
                        <ul className="results-note-list">
                            <li><b className="match-badge legend-current">现行</b><span>规范本身有效，可按当前版本继续使用。</span></li>
                            <li><b className="match-badge legend-update">需更新</b><span>业务判定提示修改（如修订版需更新、属性/编号/名称错误），需修正引用写法。</span></li>
                            <li><b className="match-badge legend-obsolete">已废止</b><span>该版本已失效，优先改用下方提示的替代规范。</span></li>
                            <li><b className="match-badge legend-unknown">暂无法确认</b><span>未找到、缺少证据、来源不可用或属行政文件，需另行核验。</span></li>
                        </ul>
                    </section>
                </div>
            </aside>

            <StandardDetailModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                detail={selectedStandard?.detail || null}
                identifiedName={selectedStandard?.identifiedName || null}
                identifiedCode={selectedStandard?.identifiedCode || null}
            />

            <FeedbackModal
                isOpen={isFeedbackOpen}
                onClose={() => setIsFeedbackOpen(false)}
                identifiedName={feedbackStandard?.name}
                identifiedCode={feedbackStandard?.code}
            />
        </div>
    );
};

interface StandardRowControlledProps {
    intakeEnabled: boolean;
    index: number;
    standard: StandardInfo;
    resultStatus: LookupState | undefined;
    onCheck: () => void;
    onSelectCandidate?: (candidate: SearchResult) => void;
    onViewDetail: (result: SearchResult) => void;
    onRemove: () => void;
    onUpdate: (field: keyof StandardInfo, value: string) => void;
    onFeedback: () => void;
}

const StandardRowControlled: React.FC<StandardRowControlledProps> = ({ intakeEnabled, index, standard, resultStatus, onCheck, onSelectCandidate, onViewDetail, onRemove, onUpdate, onFeedback }) => {
    const result = isMatchedResult(resultStatus) ? resultStatus : null;
    const unresolved = isUnresolvedLookup(resultStatus) ? resultStatus : null;
    const isLoading = resultStatus === 'loading';
    const isExample = resultStatus === 'demo_not_found';
    const [alreadyRetried, setAlreadyRetried] = useState(false);
    const guidance = lookupGuidance(resultStatus, standard.code || '', alreadyRetried);

    const matchLabels: Record<string, string> = {
        exact: '完全一致',
        document_match: '需另行核验',
        revision_missing: '修订版需更新',
        code_type_mismatch: '标准属性错误',
        code_mismatch: '规范编号错误',
        name_mismatch: '规范名称错误',
        name_only: '仅名称匹配',
        obsolete: '已废止',
        replaced: '被替代',
        unknown: '暂无法确认',
        source_conflict: '来源冲突',
        code_incomplete: '编号缺少年份',
        version_unconfirmed: '版本待确认',
        ambiguous: '多个候选',
        source_unavailable: '来源暂不可用',
    };
    const matchType = result?.match_type || unresolved?.match_type || 'unknown';
    const isExact = matchType === 'exact';
    const matchLabel = guidance?.label || ((result || unresolved) ? (matchLabels[matchType] || '暂无法确认') : '-');
    const isConsistent = isExact ? matchLabel : (result?.message || (!guidance && unresolved?.message) || matchLabel);
    // The cited standard's status is unknown when the record is another standard or version.
    const displayStatus = result && STATUS_NOT_TRANSFERABLE.includes(result.match_type ?? 'unknown') ? 'unknown' : result?.status;
    const amendment = detailValue(result?.amendment);
    const clause = mandatoryClauseLabel(result?.mandatory_clause_status);
    const revisionMismatch = matchType === 'revision_missing'
        || isConsistent.includes('版本')
        || isConsistent.includes('修订版')
        || isConsistent.includes('年份');
    const sourceNote = result && (result.source === 'normative_document'
        ? '来源：交通运输部' : verificationNote(result.sources || [], Boolean(result.source_conflict)));
    const matchTone = !isExact || !result || result.source_conflict || result.status === 'conflict'
        ? 'issue' : hasCsresEvidence(result.sources || []) ? 'csres' : 'reference';
    const csresUrl = result?.sources?.find((source) => source.name === 'csres' && source.url)?.url;
    const soujianzhuKeyword = result?.name || standard.name || standard.code;
    const soujianzhuSearchUrl = `https://www.soujianzhu.cn/Search/SouGuifan.aspx?skey=${encodeURIComponent(soujianzhuKeyword)}`;
    const statusTone = displayStatus === 'current'
        ? { background: '#f0fdf4', color: '#15803d' }
        : ['upcoming', 'partially_amended'].includes(displayStatus || '')
            ? { background: '#fffbeb', color: '#b45309' }
            : displayStatus === 'unknown'
                ? { background: '#f3f4f6', color: '#6b7280' }
                : { background: '#fef2f2', color: '#b91c1c' };

    // Replacement Info Logic
    const [intake, setIntake] = React.useState<{ key: string; message: string; done: boolean }>({ key: '', message: '', done: false });
    const intakeKey = JSON.stringify([standard.code, standard.name]);
    const submitIntake = async () => {
        setIntake({ key: intakeKey, message: '提交中…', done: true });
        try {
            const { status } = await api.requestStandardIntake(standard.code.trim(), (standard.name || '').trim());
            setIntake({ key: intakeKey, message: status === 'already_listed' ? '库里已有该规范' :
                status === 'already_requested' ? '已申请，无需重复提交' : '已申请收录', done: true });
        } catch {
            setIntake({ key: intakeKey, message: '暂未提交，请核对编号和名称后重试', done: false });
        }
    };
    // Replacement Info Logic: only show "replaced by" (never "replaces", which points to older standards).
    const [fetchedReplacement, setFetchedReplacement] = React.useState<{ key: string; text: string } | null>(null);
    const resultCodeKey = result ? `${result.id ?? ''}:${result.code}` : '';
    const inlineReplacement = result?.replaced_by?.trim() || '';
    const replacementInfo = inlineReplacement || (fetchedReplacement?.key === resultCodeKey ? fetchedReplacement.text : null);
    const isFetchingReplacement = Boolean(result && isInactiveStatus(result.status) && !inlineReplacement && fetchedReplacement?.key !== resultCodeKey);

    React.useEffect(() => {
        if (!result || !isInactiveStatus(result.status) || inlineReplacement) return;
        let cancelled = false;
        api.getStandardDetail(result.url || undefined, result.code, result.id)
            .then(detail => {
                if (cancelled) return;
                if (detail.code !== result.code || (result.id && result.id !== detail.id)) {
                    setFetchedReplacement({ key: resultCodeKey, text: '暂无替代信息' });
                    return;
                }
                if (detail.replaced_by_code) {
                    const namePart = detail.replaced_by_name ? ` ${detail.replaced_by_name}` : '';
                    setFetchedReplacement({ key: resultCodeKey, text: `${detail.replaced_by_code}${namePart}` });
                } else {
                    setFetchedReplacement({ key: resultCodeKey, text: detail.replaced_by || '暂无替代信息' });
                }
            })
            .catch(err => {
                if (cancelled) return;
                console.error('Failed to fetch replacement info', err);
                setFetchedReplacement({ key: resultCodeKey, text: '查询失败' });
            });
        return () => { cancelled = true; };
    }, [result, resultCodeKey, inlineReplacement]);

    const handleInputKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
        if (event.key === 'Enter') {
            event.preventDefault();
            onCheck();
        }
    };


    const hasNameMismatch = isConsistent.includes('名称');
    const hasCodeMismatch = isConsistent.includes('编号') || revisionMismatch;
    const showPrimaryActions = Boolean(
        (result && csresUrl) ||
        (result && !csresUrl) ||
        (!isExample && (!result || !csresUrl || resultStatus === 'not_found' || resultStatus === 'error'))
    );

    return (
        <tr className="standard-row">
            <td className="col-center row-index">{index}</td>

            {/* 规范名称(识别) - Editable */}
            <td>
                <input
                    type="text"
                    value={standard.name || ''}
                    onChange={(e) => onUpdate('name', e.target.value)}
                    onKeyDown={handleInputKeyDown}
                    title="修改后按 Enter 可快速重查"
                    className={`table-cell-input${hasNameMismatch ? ' table-cell-input--warning' : ''}`}
                />
            </td>

            {/* 规范编号(识别) - Editable */}
            <td>
                <input
                    type="text"
                    value={standard.code}
                    onChange={(e) => onUpdate('code', e.target.value)}
                    onKeyDown={handleInputKeyDown}
                    title="修改后按 Enter 可快速重查"
                    className={`table-cell-input table-cell-input--code${hasCodeMismatch ? ' table-cell-input--warning' : ''}`}
                />
                {(standard.edition || standard.revision_year) && <small className="row-edition">{standard.edition || standard.revision_year}</small>}
            </td>

            {/* 匹配规范 */}
            <td className="match-cell">
                {isLoading && <span className="row-loading">查询中...</span>}
                {guidance && (
                    <div className="lookup-guidance">
                        <strong>{guidance.title}</strong>
                        <span>{guidance.hint}</span>
                        {guidance.retry && <button type="button" className="lookup-action" onClick={() => {
                            setAlreadyRetried(true);
                            onCheck();
                        }}>重新查询</button>}
                    </div>
                )}
                {unresolved?.match_type === 'ambiguous' && onSelectCandidate && <div className="candidate-list">
                    {unresolved.candidates.map(candidate => <button type="button" className="candidate-chip"
                        key={candidate.id ?? candidate.code} onClick={() => onSelectCandidate(candidate)}>
                        {candidate.code}（{candidate.status_label || statusLabel(candidate.status)}）
                    </button>)}
                </div>}
                {intakeEnabled && !result && !isLoading && (resultStatus === 'not_found' || unresolved?.match_type === 'not_found'
                    || unresolved?.match_type === 'source_unavailable') && (
                    <div className="intake-action-wrap">
                        <button type="button" className="source-action source-action--search" onClick={submitIntake}
                            disabled={!standard.code?.trim() || !standard.name?.trim() || (intake.key === intakeKey && intake.done)}>
                            申请收录
                        </button>
                        {intake.key === intakeKey && <span role="status" className="intake-status">{intake.message}</span>}
                    </div>
                )}
                {!resultStatus && (standard.code?.trim() || standard.name?.trim()) && (
                    <button type="button" className="lookup-action" onClick={onCheck}>点击查询</button>
                )}

                {result && (
                    <div className="match-info">
                        <div className="match-title">{result.name} {result.code}</div>
                        {amendment && <div className="match-metadata">局部修订：{amendment}</div>}
                        {clause && <div className="match-metadata">强制性条文：{clause}</div>}
                        <div className="match-source-note"
                            title={result.last_verified_at ? `最近核验：${result.last_verified_at.slice(0, 10)}` : undefined}>
                            {result.edition || result.revision_year ? `${result.edition || result.revision_year} · ` : ''}{sourceNote}
                        </div>
                    </div>
                )}
            </td>

            {/* 匹配徽章、简要说明、明确替代方向与采纳操作 */}
            <td className="decision-cell">
                <span className={`match-badge match-badge--${matchTone}`}>{matchLabel}</span>
                {result && displayStatus === result.status && isInactiveStatus(result.status) ? (
                    <small className="decision-detail">{isFetchingReplacement ? '读取替代信息…' :
                        replacementInfo && !['暂无替代信息', '查询失败'].includes(replacementInfo) ?
                            `替代规范：${replacementInfo}` : replacementInfo}</small>
                ) : !guidance && isConsistent !== matchLabel && <small className="decision-detail">{isConsistent}</small>}
            </td>

            {/* 匹配规范状态 */}
            <td className="col-center">
                {result && (
                    <span className="status-pill" style={{
                        background: statusTone.background,
                        color: statusTone.color,
                    }}>
                        {displayStatus !== result.status
                            ? statusLabel(displayStatus)
                            : (result.business_conclusion || result.status_label || statusLabel(result.status))}
                    </span>
                )}
                {(guidance || unresolved) && (
                    <span className="status-pill status-pill--muted">
                        暂无法确认
                    </span>
                )}
            </td>

            {/* 详细信息 & 操作 */}
            <td className="col-center">
                <div className="row-actions">
                    {showPrimaryActions && (
                        <div className="row-actions-primary">
                            {result && csresUrl ? (
                                <button
                                    onClick={() => onViewDetail({ ...result, url: csresUrl })}
                                    className="source-action source-action--csres"
                                >
                                    工标网查看
                                </button>
                            ) : null}

                            {result && !csresUrl && <button type="button"
                                onClick={() => onViewDetail(result)} className="source-action source-action--csres">
                                规范详情
                            </button>}
                            {!isExample && (!result || !csresUrl || resultStatus === 'not_found' || resultStatus === 'error') && (
                                <button
                                    onClick={() => {
                                        const keyword = standard.name || standard.code;
                                        openCsresSearch(keyword);
                                    }}
                                    className="source-action source-action--csres-search"
                                >
                                    工标网搜索
                                </button>
                            )}
                        </div>
                    )}

                    <div className="row-actions-meta">
                        {!isExample && soujianzhuKeyword && (
                            <a
                                href={result?.soujianzhu_url || soujianzhuSearchUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                title={result?.soujianzhu_url ? '前往搜建筑查看' : '在搜建筑搜索该规范'}
                                className={`row-meta-link ${result?.soujianzhu_url ? 'row-meta-link--soujianzhu' : 'row-meta-link--search'}`}
                            >
                                {result?.soujianzhu_url ? '搜建筑↗' : '搜建筑搜索'}
                            </a>
                        )}
                        {result && (
                            <button
                                type="button"
                                onClick={onCheck}
                                title="重新核验该行"
                                className="row-recheck-btn"
                            >
                                重查
                            </button>
                        )}
                        <button
                            type="button"
                            onClick={onFeedback}
                            title="反馈错误"
                            className="row-meta-btn"
                        >
                            反馈
                        </button>
                        <button
                            type="button"
                            onClick={onRemove}
                            title="删除该行"
                            className="row-meta-btn row-meta-btn--danger"
                        >
                            删除
                        </button>
                    </div>
                </div>
            </td>
        </tr>
    );
};
