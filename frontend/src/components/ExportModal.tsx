import { isExampleMiss } from '../utils/exampleMiss';
import React, { useState, useEffect, useRef } from 'react';
import './StandardDetailModal.css'; // Reuse modal styles or create new one

import { api, isInactiveStatus, isMatchedResult, STATUS_NOT_TRANSFERABLE, type LookupState, type SearchResult, type StandardInfo } from '../api';

import { checkStandardsConcurrently } from '../utils/checkStandards';
import { explicitReplacement, recommendationParts, resultForCitation, withEdition } from '../utils/citationActions';

interface ExportModalProps {
    isOpen: boolean;
    onClose: () => void;
    standards: StandardInfo[];
    resultsMap: Record<string, LookupState>;
    getResultKey: (standard: StandardInfo) => string;
}

export const ExportModal: React.FC<ExportModalProps> = ({ isOpen, onClose, standards, resultsMap, getResultKey }) => {
    const [showIndex, setShowIndex] = useState(true);
    const [wrapName, setWrapName] = useState(true);
    const [wrapCode, setWrapCode] = useState(true);
    const [replaceObsolete, setReplaceObsolete] = useState(false);
    const [resolved, setResolved] = useState<{ results: typeof resultsMap; replacements: Record<string, SearchResult> }>();
    const replacements = replaceObsolete && resolved?.results === resultsMap ? resolved.replacements : {};
    const isResolving = replaceObsolete && resolved?.results !== resultsMap;
    const [copyMessage, setCopyMessage] = useState('');
    const previewRef = useRef<HTMLTextAreaElement>(null);
    const [isExporting, setIsExporting] = useState(false);
    const [exportError, setExportError] = useState<string | null>(null);

    useEffect(() => {
        if (!isOpen) return;
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') {
                setReplaceObsolete(false); setResolved(undefined); setCopyMessage(''); setExportError(null); onClose();
            }
        };
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen, onClose]);

    useEffect(() => {
        if (!isOpen || !replaceObsolete) return;
        const controller = new AbortController();
        const codes = new Set<string>();
        for (const result of Object.values(resultsMap)) {
            const target = isMatchedResult(result) && explicitReplacement(result);
            if (target) codes.add(target);
        }
        const found: Record<string, SearchResult> = {};
        void checkStandardsConcurrently([...codes].map(code => ({ code, name: null, year: null })), async ({ code }) => {
            try {
                found[code] = await api.getStandardDetail(undefined, code, undefined, controller.signal);
            } catch { /* An unconfirmed successor is excluded, never guessed. */ }
        }, () => !controller.signal.aborted).then(() => {
            if (!controller.signal.aborted) setResolved({ results: resultsMap, replacements: found });
        });
        return () => controller.abort();
    }, [isOpen, replaceObsolete, resultsMap]);

    const previewLines: string[] = [];
    for (const std of standards) {
        const record = resultForCitation(resultsMap[getResultKey(std)], replacements);
        if (!record) continue;
        const { name, code, edition } = recommendationParts(record);
        const fullCode = withEdition(code, edition);
        previewLines.push(`${showIndex ? `${previewLines.length + 1}. ` : ''}${wrapName ? `《${name}》` : name}${fullCode ? ` ${wrapCode ? `（${fullCode}）` : fullCode}` : ''}`);
    }
    const previewText = previewLines.join('\n');

    const handleCopy = async () => {
        if (!previewText) return;
        try {
            await navigator.clipboard.writeText(previewText);
            setCopyMessage('已复制到剪贴板');
        } catch {
            previewRef.current?.focus();
            previewRef.current?.select();
            setCopyMessage('未能自动复制，已选中文本，请手动复制。');
        }
    };

    const handleExcelExport = async () => {
        const exportable = standards.filter(standard => !isExampleMiss(standard.code, standard.name));
        if (!exportable.length) return;
        setIsExporting(true);
        setExportError(null);
        try {
            const blob = await api.exportStandards(exportable, replaceObsolete);
            const url = URL.createObjectURL(blob);
            const anchor = document.createElement('a');
            anchor.href = url;
            anchor.download = '规范查新结果.xlsx';
            anchor.click();
            URL.revokeObjectURL(url);
        } catch (error) {
            const message = error instanceof Error ? error.message : '未知错误';
            setExportError(`导出 Excel 失败：${message}`);
        } finally {
            setIsExporting(false);
        }
    };

    const close = () => {
        setReplaceObsolete(false);
        setResolved(undefined);
        setCopyMessage('');
        setExportError(null);
        onClose();
    };
    if (!isOpen) return null;

    return (
        <div className="modal-overlay export-modal-overlay" onClick={close}>
            <div className="modal-content export-modal-content" onClick={e => e.stopPropagation()}>
                <div className="modal-header">
                    <h3>导出规范引用</h3>
                    <button className="close-btn" onClick={close}>&times;</button>
                </div>

                <div className="modal-body export-modal-body">
                    {/* Left Panel: Options & List */}
                    <div className="export-modal-left">
                        <div className="options-panel export-options-panel">
                            <h4>格式选项</h4>
                            <div className="export-options">
                                <label>
                                    <input type="checkbox" checked={showIndex} onChange={e => setShowIndex(e.target.checked)} />
                                    <span>显示序号</span>
                                </label>
                                <label>
                                    <input type="checkbox" checked={wrapName} onChange={e => setWrapName(e.target.checked)} />
                                    <span>包裹规范名称 《》</span>
                                </label>
                                <label>
                                    <input type="checkbox" checked={wrapCode} onChange={e => setWrapCode(e.target.checked)} />
                                    <span>包裹规范编号 （）</span>
                                </label>
                                <label>
                                    <input type="checkbox" checked={replaceObsolete} onChange={e => {
                                        setReplaceObsolete(e.target.checked);
                                        setResolved(undefined);
                                        setCopyMessage('');
                                    }} />
                                    <span>已废止规范自动替换为替代标准（仅当存在明确替代关系）</span>
                                </label>
                            </div>
                            {replaceObsolete && <p className="import-message">仅采用库内可确认现行的单一替代标准。Excel 保留原审查记录，另附新版引用清单。</p>}
                        </div>

                        <div className="standard-list export-standard-list">
                            <table className="export-standard-table">
                                <thead>
                                    <tr>
                                        <th>#</th>
                                        <th>输入规范 (源)</th>
                                        <th>匹配规范 (校正)</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {standards.map((std, i) => {
                                        const result = resultsMap[getResultKey(std)];
                                        const hasMatch = isMatchedResult(result);
                                        const selectedReplacement = hasMatch && isInactiveStatus(result.status)
                                            ? resultForCitation(result, replacements) : undefined;

                                        const isAbolished = hasMatch && isInactiveStatus(result.status);
                                        const isUnverified = hasMatch && (
                                            ['unknown', 'conflict'].includes(result.status)
                                            || STATUS_NOT_TRANSFERABLE.includes(result.match_type ?? 'unknown')
                                        );
                                        const isExcluded = isAbolished || isUnverified;

                                        const isCodeDifferent = hasMatch && !isExcluded && (std.code.replace(/\s/g, '').toUpperCase() !== result.code.replace(/\s/g, '').toUpperCase());
                                        const isNameDifferent = hasMatch && !isExcluded && (std.name?.trim() !== result.name.trim());
                                        const isDifferent = isCodeDifferent || isNameDifferent;

                                        return (
                                            <tr key={getResultKey(std)}>
                                                <td className="export-index-cell">{i + 1}</td>
                                                <td>
                                                    <div className={isNameDifferent && !isExcluded ? 'export-value export-value-different' : 'export-value'}>
                                                        {std.name}
                                                    </div>
                                                    <div className={isCodeDifferent && !isExcluded ? 'export-code export-code-different' : 'export-code'}>
                                                        {std.code}
                                                    </div>
                                                </td>
                                                <td className={isDifferent || isExcluded ? 'export-match-cell is-different' : 'export-match-cell'}>
                                                    {hasMatch ? (
                                                        isAbolished ? (
                                                            <div className="export-abolished-value">
                                                                [已废止] {result.code}
                                                                <div className="export-subtle-text">
                                                                    {selectedReplacement ? `已采用 ${selectedReplacement.name} ${selectedReplacement.code}` : result.replaced_by ? `替代关系：${result.replaced_by}（未替换）` : '不建议引用'}
                                                                </div>
                                                            </div>
                                                        ) : isUnverified ? (
                                                            <div className="export-abolished-value">
                                                                [暂无法确认] {result.code}
                                                                <div className="export-subtle-text">未列入右侧引用</div>
                                                            </div>
                                                        ) : (
                                                            <>
                                                                <div className={isNameDifferent ? 'export-match-name is-different' : 'export-match-name'}>{result.name}</div>
                                                                <div className={isCodeDifferent ? 'export-match-code is-different' : 'export-match-code'}>{result.code}</div>
                                                            </>
                                                        )
                                                    ) : (
                                                        <span className="export-unmatched">未匹配</span>
                                                    )}
                                                </td>
                                            </tr>
                                        );
                                    })}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    {/* Right Panel: Preview */}
                    <div className="export-modal-preview">
                        <h4 className="export-preview-heading">
                            预览文本
                            <span>{isResolving ? '正在核对替代标准…' : '仅包含可确认的现行/修订规范'}</span>
                        </h4>
                        <textarea
                            className="export-preview-text"
                            ref={previewRef}
                            readOnly
                            value={previewText}
                        />
                    </div>
                </div>
                <div className="modal-footer export-modal-footer">
                    {exportError && <span className="export-feedback-error">{exportError}</span>}
                    <button className="btn-secondary" onClick={close}>关闭</button>
                    <button className="btn-secondary" onClick={handleExcelExport} disabled={isExporting}>
                        {isExporting ? '正在导出…' : '导出 Excel'}
                    </button>
                    <button className="btn-primary" onClick={handleCopy} disabled={!previewText || isResolving}>
                        复制文本
                    </button>
                    {copyMessage && <span role="status">{copyMessage}</span>}
                </div>
            </div>
        </div>
    );
};
