import React, { useEffect, useState } from 'react';
import emailjs from '@emailjs/browser';
import './StandardDetailModal.css';

interface FeedbackModalProps {
    isOpen: boolean;
    onClose: () => void;
    identifiedName?: string | null;
    identifiedCode?: string | null;
}

export const FeedbackModal: React.FC<FeedbackModalProps> = ({ isOpen, onClose, identifiedName, identifiedCode }) => {
    const [problemType, setProblemType] = useState('规范提取错误');
    const [description, setDescription] = useState('');
    const [isSending, setIsSending] = useState(false);
    const [sendingStatus, setSendingStatus] = useState<'idle' | 'success' | 'error'>('idle');

    useEffect(() => {
        if (!isOpen) return;
        setSendingStatus('idle');
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') onClose();
        };
        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen, onClose]);

    if (!isOpen) return null;

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsSending(true);
        setSendingStatus('idle');

        const SERVICE_ID = import.meta.env.VITE_EMAILJS_SERVICE_ID;
        const TEMPLATE_ID = import.meta.env.VITE_EMAILJS_TEMPLATE_ID;
        const PUBLIC_KEY = import.meta.env.VITE_EMAILJS_PUBLIC_KEY;

        const templateParams = {
            to_name: 'Admin',
            problem_type: problemType,
            description: description,
            identified_name: identifiedName || 'N/A',
            identified_code: identifiedCode || 'N/A',
            user_agent: navigator.userAgent,
        };

        try {
            if (!SERVICE_ID || !TEMPLATE_ID || !PUBLIC_KEY) {
                setSendingStatus('error');
                return;
            }
            await emailjs.send(SERVICE_ID, TEMPLATE_ID, templateParams, PUBLIC_KEY);
            setSendingStatus('success');
            setTimeout(() => {
                onClose();
                setSendingStatus('idle');
                setDescription('');
            }, 1500);
        } catch (error) {
            console.error('EmailJS Error:', error);
            setSendingStatus('error');
        } finally {
            setIsSending(false);
        }
    };

    return (
        <div className="modal-overlay" onClick={onClose}>
            <div className="modal-content feedback-modal-content" onClick={e => e.stopPropagation()}>
                <div className="modal-header">
                    <h3>问题反馈</h3>
                    <button className="close-button" onClick={onClose} aria-label="关闭">&times;</button>
                </div>

                <form onSubmit={handleSubmit} className="feedback-form">
                    <div className="feedback-modal-body">
                        <div className="feedback-context-card">
                            <div className="feedback-context-label">当前规范信息</div>
                            <div className="feedback-context-name">{identifiedName || '未填写规范名称'}</div>
                            {identifiedCode && (
                                <div className="feedback-context-code">{identifiedCode}</div>
                            )}
                        </div>

                        <div className="feedback-field">
                            <label className="feedback-label">问题类型</label>
                            <div className="feedback-radio-group">
                                {['规范提取错误', '规范名称识别错误', '最新规范检索错误', '规范编号识别错误', '版本沿革错误'].map(type => (
                                    <label key={type} className="feedback-radio-item">
                                        <input
                                            type="radio"
                                            name="problemType"
                                            value={type}
                                            checked={problemType === type}
                                            onChange={e => setProblemType(e.target.value)}
                                        />
                                        <span>{type}</span>
                                    </label>
                                ))}
                            </div>
                        </div>

                        <div className="feedback-field">
                            <label className="feedback-label" htmlFor="feedback-description">详细说明</label>
                            <textarea
                                id="feedback-description"
                                rows={4}
                                value={description}
                                onChange={e => setDescription(e.target.value)}
                                placeholder="例如：正确的规范名称应该是... 或者：这个规范的最新版本是..."
                                className="feedback-textarea"
                            />
                        </div>

                        {sendingStatus === 'success' && <div className="feedback-status feedback-status--success">反馈已发送，感谢您的贡献！</div>}
                        {sendingStatus === 'error' && <div className="feedback-status feedback-status--error">未配置邮件服务或发送失败，请稍后重试或通过 GitHub Issues 提交反馈。</div>}
                    </div>

                    <div className="modal-footer feedback-modal-footer">
                        <button type="button" className="btn-secondary" onClick={onClose}>稍后再说</button>
                        <button
                            type="submit"
                            className="btn-primary"
                            disabled={isSending}
                        >
                            {isSending ? '发送中…' : '提交反馈'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
};
