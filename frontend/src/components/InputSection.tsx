import { EXAMPLE_MISS_CODE, EXAMPLE_MISS_NAME } from '../utils/exampleMiss';
import React, { useState, useRef } from 'react';

import { readLocalDocument } from '../utils/localDocument';

interface InputSectionProps {
    onExtract: (text: string, localOnly: boolean) => void;
    onCheckAll: () => void;
    isLoading: boolean;
    hasStandards: boolean;
}

export const InputSection: React.FC<InputSectionProps> = ({ onExtract, onCheckAll, isLoading, hasStandards }) => {
    const [text, setText] = useState('');
    const [fromFile, setFromFile] = useState(false);
    const [importing, setImporting] = useState(false);
    const [importMessage, setImportMessage] = useState('');
    const [dragging, setDragging] = useState(false);
    const fileInput = useRef<HTMLInputElement>(null);
    const importFile = async (files: FileList | null) => {
        if (!files?.length || importing) return;
        if (files.length !== 1) { setImportMessage('请一次导入一个文件。'); return; }
        setImporting(true);
        setImportMessage('');
        try {
            const localText = await readLocalDocument(files[0]);
            setText(localText);
            setFromFile(true);
            setImportMessage('已读取本地纯文本到上方输入框（未上传原文）；点击「提取并查新」后，浏览器本地正则提取编号，仅发送规范名称、编号和版次进行查新。');
        } catch (error) {
            setImportMessage(error instanceof Error ? error.message : '读取失败，请检查文件格式。');
        } finally { setImporting(false); }
    };

    const EXAMPLE_TEXT = `设计依据：
(1)《民用建筑设计统一标准》GB 50352-2019
(2)《建筑设计防火规范》GB 50016-2014
(3)《无障碍设计规范》GB 50763-2012
(4)《汽车库、修车库、停车场设计防火规范》GB 50067-2014
(5)《办公建筑设计标准》JGJ 67-2019
(6)《地铁设计规范》（GB 50157-2003）
(7)《公路工程基本建设项目设计文件编制办法》
(8)《${EXAMPLE_MISS_NAME}》${EXAMPLE_MISS_CODE}`;

    const handleExampleClick = () => {
        setText(EXAMPLE_TEXT);
        setFromFile(false);
        setImportMessage('');
    };

    return (
        <div className={`input-section card${dragging ? ' input-drop-active' : ''}`}
            onDragOver={event => {
                if (!event.dataTransfer.types.includes('Files')) return;
                event.preventDefault();
                setDragging(true);
            }}
            onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }}
            onDrop={event => {
                if (!event.dataTransfer.files.length) return;
                event.preventDefault();
                setDragging(false);
                if (!isLoading) void importFile(event.dataTransfer.files);
            }}>
            <div className="input-heading">
                <h2>1. 规范输入</h2>
                <button
                    type="button"
                    className="example-button"
                    onClick={handleExampleClick}
                    disabled={importing}
                    title="点击填入示例"
                >
                    填入示例
                </button>
            </div>
            <label className="sr-only" htmlFor="standards-input">待查规范文本</label>
            <textarea
                id="standards-input"
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="请输入需要进行查新的规范名称与编号..."
            />

            {importMessage && <p className="import-message" role="status">{importMessage}</p>}
            {!fromFile && <p className="import-message">直接粘贴文本会发送到网站提取规范；若含敏感内容，可点击或拖入 .txt / .docx 文件（≤5 MB，非 OCR），浏览器本地按正则提取编号，仅上传规范名称、编号和版次查新。</p>}
            <div className="button-group">
                <input type="file" ref={fileInput} accept=".txt,.docx" hidden
                    onChange={event => {
                        void importFile(event.currentTarget.files);
                        event.currentTarget.value = '';
                    }} />
                <button type="button" className="btn-secondary" disabled={isLoading || importing}
                    title="可选择或拖入 .txt / .docx 文件" onClick={() => fileInput.current?.click()}>
                    {importing ? '正在读取…' : '导入文件'}
                </button>
                <button
                    className="btn-primary"
                    onClick={() => onExtract(text, fromFile)}
                    disabled={isLoading || importing || !text.trim()}
                >
                    {isLoading ? '正在查新…' : '提取并查新'}
                </button>
                <button
                    className="btn-secondary"
                    onClick={onCheckAll}
                    disabled={!hasStandards || isLoading}
                >
                    重新查新
                </button>
            </div>
        </div>
    );
};
