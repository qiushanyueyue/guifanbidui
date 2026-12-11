import { EXAMPLE_MISS_CODE, EXAMPLE_MISS_NAME } from '../utils/exampleMiss';
import React, { useState } from 'react';

interface InputSectionProps {
    onExtract: (text: string) => void;
    onCheckAll: () => void;
    isLoading: boolean;
    hasStandards: boolean;
}

export const InputSection: React.FC<InputSectionProps> = ({ onExtract, onCheckAll, isLoading, hasStandards }) => {
    const [text, setText] = useState('');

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
    };

    return (
        <div className="input-section card">
            <div className="input-heading">
                <h2>1. 规范输入</h2>
                <button
                    type="button"
                    className="example-button"
                    onClick={handleExampleClick}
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
                placeholder="粘贴可公开的规范名称和编号，支持多行"
            />
            <p className="import-message">浏览器先筛选疑似规范片段，再发送到服务端解析与查新，不调用大模型。</p>
            <p className="privacy-note">自动筛选可能保留规范前后的文字。请只粘贴可公开的规范清单，不要粘贴内部设计说明或涉密内容。</p>

            <div className="button-group">
                <button
                    className="btn-primary"
                    onClick={() => onExtract(text)}
                    disabled={isLoading || !text.trim()}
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
