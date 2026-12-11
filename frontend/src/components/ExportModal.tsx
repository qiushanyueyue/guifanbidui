import { isExampleMiss } from '../utils/exampleMiss';
import React, { useState, useEffect, useRef } from 'react';
import './StandardDetailModal.css'; // Reuse modal styles or create new one

import { api, isInactiveStatus, isMatchedResult, STATUS_NOT_TRANSFERABLE, type LookupState, type StandardInfo } from '../api';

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
    const [previewText, setPreviewText] = useState('');
    const [copyMessage, setCopyMessage] = useState('');
    const previewRef = useRef<HTMLTextAreaElement>(null);
    const [isExporting, setIsExporting] = useState(false);
    const [exportError, setExportError] = useState<string | null>(null);

    useEffect(() => {
        if (!isOpen) return;
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') onClose();
        };
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen, onClose]);

    useEffect(() => {
        if (!isOpen) return;
        setExportError(null);
        generatePreview();
        setCopyMessage('');
    // generatePreview is local and intentionally recreated with modal props.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isOpen, showIndex, wrapName, wrapCode, standards, resultsMap]);

    const generatePreview = () => {
        const validLines: string[] = [];
        let validIndex = 1;

        standards.forEach((std) => {
            const result = resultsMap[getResultKey(std)];
            const hasMatch = isMatchedResult(result);

            const isInactive = hasMatch && isInactiveStatus(result.status);
            const isUnverified = hasMatch && (
                ['unknown', 'conflict'].includes(result.status)
                || STATUS_NOT_TRANSFERABLE.includes(result.match_type ?? 'unknown')
            );
            const isUnmatched = !hasMatch || isInactive || isUnverified;

            if (isUnmatched) {
                return;
            }

            const finalName = result.name;
            const finalCode = result.code;

            let line = '';
            if (showIndex) {
                line += `${validIndex}. `;
                validIndex++;
            }

            if (result.recommended_citation && wrapName && wrapCode) {
                validLines.push(line + result.recommended_citation);
                return;
            }

            if (wrapName) {
                line += `《${finalName}》`;
            } else {
                line += finalName;
            }

            if (finalCode) {
                line += ' ';
                if (wrapCode) {
                    line += `（${finalCode}）`;
                } else {
                    line += finalCode;
                }
            }
            validLines.push(line);
        });
        setPreviewText(validLines.join('\n'));
    };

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
            const blob = await api.exportStandards(exportable);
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

    if (!isOpen) return null;

    return (
        <div className="modal-overlay export-modal-overlay" onClick={onClose}>
            <div className="modal-content export-modal-content" onClick={e => e.stopPropagation()}>
                <div className="modal-header">
                    <h3>导出规范引用</h3>
                    <button className="close-btn" onClick={onClose}>&times;</button>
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
                            </div>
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
                                                                    {result.replaced_by ? `建议采用 ${result.replaced_by}` : '不建议引用'}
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
                            <span>仅包含可确认的现行/修订规范</span>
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
                    <button className="btn-secondary" onClick={onClose}>关闭</button>
                    <button className="btn-secondary" onClick={handleExcelExport} disabled={isExporting}>
                        {isExporting ? '正在导出…' : '导出 Excel'}
                    </button>
                    <button className="btn-primary" onClick={handleCopy} disabled={!previewText}>
                        复制文本
                    </button>
                    {copyMessage && <span role="status">{copyMessage}</span>}
                </div>
            </div>
        </div>
    );
};
