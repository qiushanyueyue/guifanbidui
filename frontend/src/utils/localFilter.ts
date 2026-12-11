const CODE_SOURCE = String.raw`(?:(?:GBJ?|JGJ?|CJJ|CJ|JTG|TB|JT|JTS|DL|SL|NB|SH|HG|JC|YB|YD|YY|XF|GA|GY|WS|HJ|LY|NY|QB|QC|SC|SN|DBJ?\s?\d{1,4}|DG\/TJ\s?\d{2})(?:\s*\/\s*[TA])?|T\s*\/\s*[A-Z][A-Z0-9]{1,12}|CECS|建标)\s*\d{1,6}(?:[./-]\d{1,6})*(?:[-:]\d{2,4})?|(?:CCCF-CPRZ|CNCA-C)\s*\d{1,4}(?:-\d{1,4})?:\d{4}|交公路发\s*[〔[(]\s*\d{4}\s*[〕\])]\s*\d+\s*号`;

const EDITION_SOURCE = String.raw`[（(]\s*(?:(?:19|20)\d{2}\s*年?\s*(?:修订版|年版|版|修订)|[^（）()\n]{1,20}局部修订)\s*[）)]`;

const BOOK_CITATION_RE = new RegExp(
    String.raw`《[^《》\n]{2,90}》(?:\s*[:：,，]?\s*[（(]?\s*(?:${CODE_SOURCE})\s*[）)]?)?(?:\s*${EDITION_SOURCE})?`,
    'gi',
);

const STANDALONE_CODE_RE = new RegExp(
    String.raw`(?<![A-Za-z0-9/])(?:${CODE_SOURCE})(?![A-Za-z0-9/-])(?:\s*${EDITION_SOURCE})?`,
    'gi',
);

const STANDARD_KEYWORD_RE = /(?:规范|标准|规程|办法|通则|指南|图集|导则|条例|规定|细则|技术条件|技术要求)/;
const GENERIC_HEADING_RE = /^(?:[一二三四五六七八九十\d]+[、.．)\s]*)?(?:设计依据|主要设计依据|采用标准|执行标准|执行规范|主要规范|参考规范|相关规范|适用规范|规范列表)\s*[:：]?$/;

export interface LocalFilterResult {
    filteredText: string;
    candidateCount: number;
    wasTrimmed: boolean;
    originalLength: number;
    filteredLength: number;
}

/**
 * Filters pasted design descriptions locally in the browser so only candidate
 * standard citations are sent to the backend/LLM for extraction.
 */
export function filterStandardCandidatesLocally(rawText: string): LocalFilterResult {
    const normalized = rawText.replace(/\r\n?/g, '\n').trim();
    if (!normalized) {
        return {
            filteredText: '',
            candidateCount: 0,
            wasTrimmed: false,
            originalLength: 0,
            filteredLength: 0,
        };
    }

    const candidates: string[] = [];
    const seen = new Set<string>();
    const pushCandidate = (value: string) => {
        const cleaned = value.trim().replace(/^[,，、;；:：\s]+|[,，、;；:：\s]+$/g, '');
        if (!cleaned) return;
        const key = cleaned.replace(/\s+/g, '').toUpperCase();
        if (seen.has(key)) return;
        seen.add(key);
        candidates.push(cleaned);
    };

    for (const rawLine of normalized.split('\n')) {
        const line = rawLine.trim();
        if (!line || GENERIC_HEADING_RE.test(line)) continue;

        const bookMatches = [...line.matchAll(BOOK_CITATION_RE)];
        if (bookMatches.length > 0) {
            for (const match of bookMatches) {
                pushCandidate(match[0]);
            }
            const remainder = line.replace(BOOK_CITATION_RE, ' ');
            for (const codeMatch of remainder.matchAll(STANDALONE_CODE_RE)) {
                pushCandidate(codeMatch[0]);
            }
            continue;
        }

        const clauses = line.split(/[。；;]/).map(item => item.trim()).filter(Boolean);
        for (const clause of clauses) {
            if (GENERIC_HEADING_RE.test(clause)) continue;

            const codeMatches = [...clause.matchAll(STANDALONE_CODE_RE)];
            if (codeMatches.length > 0) {
                if (clause.length <= 100 && codeMatches.length === 1) {
                    pushCandidate(clause);
                } else {
                    for (const match of codeMatches) {
                        const start = Math.max(0, (match.index ?? 0) - 24);
                        const prefix = clause.slice(start, match.index ?? 0).replace(/^.*?[,，、:：\s]/, '');
                        pushCandidate(`${prefix}${match[0]}`);
                    }
                }
                continue;
            }

            if (STANDARD_KEYWORD_RE.test(clause) && clause.length >= 4 && clause.length <= 60) {
                pushCandidate(clause);
            }
        }
    }

    const filteredText = candidates.join('\n');
    const originalLength = normalized.length;
    const filteredLength = filteredText.length;
    const wasTrimmed = filteredLength > 0 && filteredLength < originalLength * 0.85 && (originalLength - filteredLength) >= 20;

    return {
        filteredText,
        candidateCount: candidates.length,
        wasTrimmed,
        originalLength,
        filteredLength,
    };
}
