import { useEffect, useState } from 'react';
import { api, type VerificationCoverage } from '../api';

const number = new Intl.NumberFormat('zh-CN');
const date = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
});

export function CoverageFooter() {
    const [coverage, setCoverage] = useState<VerificationCoverage | null>(null);
    const [unavailable, setUnavailable] = useState(false);
    useEffect(() => {
        const controller = new AbortController();
        api.getVerificationCoverage(controller.signal)
            .then(value => { if (!controller.signal.aborted) setCoverage(value); })
            .catch(() => { if (!controller.signal.aborted) setUnavailable(true); });
        return () => controller.abort();
    }, []);
    if (!coverage) return unavailable ? <footer className="verification-coverage">核验统计暂不可用。</footer> : null;
    return <footer className="verification-coverage" aria-label="规范核验覆盖统计">
        {coverage.sites.map(site => <span key={site.name}>
            {site.name} {number.format(site.count)} 条 · 最近核验 {date.format(new Date(site.last_checked))}
        </span>)}
        <span>有外部核验证据 {number.format(coverage.verified_total)} 条（去重）</span>
        <span>仅后台确认收录 {number.format(coverage.reference_only)} 条，仅供参考</span>
        {coverage.conflicts > 0 && <span>来源冲突 {number.format(coverage.conflicts)} 条</span>}
    </footer>;
}
