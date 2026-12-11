import { useEffect, useState } from 'react';
import './StandardDetailModal.css';
import { api, isInactiveStatus, statusLabel, type SearchResult, type StandardDetail } from '../api';
import { detailFields, detailValue, mandatoryClauseLabel } from '../utils/detailFields';
import { verificationNote } from '../utils/verificationNote';

interface StandardDetailModalProps {
    isOpen: boolean;
    onClose: () => void;
    detail: SearchResult | null;
    identifiedName: string | null;
    identifiedCode: string | null;
}

export function StandardDetailModal({ isOpen, detail, ...props }: StandardDetailModalProps) {
    if (!isOpen || !detail) return null;
    return <StandardDetailPanel key={`${detail.id ?? ''}:${detail.code}`} detail={detail} {...props} />;
}

function StandardDetailPanel({ onClose, detail, identifiedName, identifiedCode }:
    Omit<StandardDetailModalProps, 'isOpen' | 'detail'> & { detail: SearchResult }) {
    const [fullDetail, setFullDetail] = useState<StandardDetail>();
    const [isLoading, setLoading] = useState(true);
    useEffect(() => {
        const controller = new AbortController();
        api.getStandardDetail(detail.url || undefined, detail.code, detail.id, controller.signal)
            .then(value => {
                if (!controller.signal.aborted && value.code === detail.code && value.name &&
                    (!detail.id || value.id === detail.id)) setFullDetail(value);
            })
            .catch(() => { /* Keep already verified search results available. */ })
            .finally(() => {
                if (!controller.signal.aborted) setLoading(false);
            });
        return () => controller.abort();
    }, [detail.code, detail.id, detail.url]);

    const fields = detailFields(detail, fullDetail);
    const input = [
        ['识别名称', detailValue(identifiedName)],
        ['识别编号', detailValue(identifiedCode)],
    ].filter(([, value]) => value);
    const status = detail.status;
    const statusClass = status === 'current' ? 'active' : isInactiveStatus(status) ? 'abolished' : '';
    const sources = detail.sources?.length ? detail.sources : fullDetail?.sources || [];
    const note = detail.source === 'normative_document' ? '来源：交通运输部' : verificationNote(sources, Boolean(detail.source_conflict || fullDetail?.source_conflict || status === 'conflict'));
    const csresUrl = sources.find(source => source.name === 'csres' && source.url)?.url;
    const targetUrl = detail.source === 'normative_document' ? null : csresUrl || detail.url || fullDetail?.url;
    const summary = detailValue(fullDetail?.summary);
    const clauseStatus = detailValue(fullDetail?.mandatory_clause_status, detail.mandatory_clause_status);
    const clause = mandatoryClauseLabel(clauseStatus);
    const replaces = detailValue(fullDetail?.replaces, detail.replaces);
    const replacesWith = detailValue(fullDetail?.replaced_by, detail.replaced_by);
    const timeline = [
        ['替代原规范', replaces],
        ['后续替代规范', replacesWith],
    ].filter(([, value]) => value);

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal-content standard-detail-panel" role="dialog" aria-modal="true" aria-labelledby="standard-detail-title" onClick={event => event.stopPropagation()}>
                <div className="modal-header">
                    <h3 id="standard-detail-title">标准详细信息</h3>
                    <button className="close-button" aria-label="关闭标准详情" onClick={onClose}>&times;</button>
                </div>
                <div className="modal-body">
                    {(input.length > 0 || timeline.length > 0) && <div className="modal-sidebar">
                        {input.map(([label, value]) => <div className="sidebar-section" key={label}>
                            <label>{label}</label><div className="info-box">{value}</div>
                        </div>)}
                        {timeline.length > 0 && <div className="sidebar-section">
                            <label>版本沿革</label>
                            <div className="timeline">
                                {timeline.map(([label, value]) => <div className="timeline-item" key={label}>
                                    <div className="timeline-dot"></div>
                                    <div className="timeline-content">
                                        <div className="timeline-tag">{label}</div>
                                        <div className="timeline-text">{value}</div>
                                    </div>
                                </div>)}
                            </div>
                        </div>}
                    </div>}
                    <div className="modal-main-info">
                        <div className="main-header">
                            <h2>{detail.name}</h2>
                            <div className="header-meta">
                                <span>规范编号：{detail.code}</span>
                                <span className={`status-tag ${statusClass}`}>
                                    {detail.business_conclusion || detail.status_label || statusLabel(status)}
                                </span>
                            </div>
                            <div className="header-badges"><span className="header-match">{note}</span></div>
                        </div>
                        {fields.length > 0 && <div className="info-grid">
                            {fields.map(({ label, value, wide }) => <div className={`info-item${wide ? ' full-width' : ''}`} key={label}>
                                <label>{label}</label><div>{value}</div>
                            </div>)}
                        </div>}
                        {(clause || summary) && <div className="description-section">
                            {clause && <><label>强制性条文</label><p>{clause}。{clauseStatus === 'partially_repealed' && '不代表整本规范废止。'}</p></>}
                            {summary && <><label>简介</label><p>{summary}</p></>}
                        </div>}
                        {isLoading && <p role="status" className="detail-loading">正在读取补充信息…</p>}
                    </div>
                </div>
                <div className="modal-footer">
                    {targetUrl && <a href={targetUrl} target="_blank" rel="noopener noreferrer" className="detail-source-link">
                        {csresUrl ? '查看工标网原页' : '查看来源原页'} &gt;
                    </a>}
                    {fullDetail?.official_detail_url && <a href={fullDetail.official_detail_url} target="_blank"
                        rel="noopener noreferrer" className="detail-source-link">查看发布公告 &gt;</a>}
                    <button className="close-btn" onClick={onClose}>关闭</button>
                </div>
            </div>
        </div>
    );
}
