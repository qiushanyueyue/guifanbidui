import type { LookupState, SearchResult, StandardInfo } from '../api';

const updates = new Set(['revision_missing', 'code_type_mismatch', 'code_incomplete', 'name_mismatch']);
const inactive = new Set(['abolished', 'replaced']);
const usable = new Set(['current', 'partially_amended']);
const nonTransferable = new Set(['code_mismatch', 'version_unconfirmed', 'source_conflict']);
export const citationKey = (code: string) => code.normalize('NFKC').toUpperCase().replace(/\s/g, '').replace(/[‐‑‒–—−]/g, '-');

export function recommendationParts(result: SearchResult) {
    const code = result.normalized_code?.trim() || result.code.trim();
    const name = result.name.trim();
    const citation = result.recommended_citation?.trim() || '';
    const remainder = citation.startsWith(`《${name}》`) ? citation.slice(name.length + 2).trim() : citation;
    // The backend may recommend both an edition and an amendment, in order.
    const suffix = remainder.startsWith(code) ? /^\s*[（(](.+)[）)]\s*$/.exec(remainder.slice(code.length))?.[1] : null;
    const edition = suffix || [...new Set([result.edition, result.amendment].filter(
        (value): value is string => !!value?.trim() && value.trim().toLowerCase() !== 'unknown'
    ))].join('+') || null;
    return { name, code, edition };
}

export function acceptedCitation(result: SearchResult): StandardInfo | null {
    if (!updates.has(result.match_type || '') || !result.recommended_citation?.trim()
        || inactive.has(result.status) || result.source_conflict || result.status === 'conflict') return null;
    const { name, code, edition } = recommendationParts(result);
    if (!name || !code) return null;
    return { name, code, edition, year: /-(\d{4})$/.exec(code)?.[1] ?? null,
        revision_year: result.revision_year ?? null, amendment: result.amendment ?? null };
}

export function explicitReplacement(result: SearchResult): string | null {
    if (!inactive.has(result.status) || result.source_conflict || nonTransferable.has(result.match_type ?? '')) return null;
    const candidate = result.replaced_by?.trim();
    // Never choose between multiple successors or infer one from a year/title.
    if (!candidate || !/^[A-Z][A-Z0-9/ .-]*\d{1,6}[-:]\d{2,4}$/i.test(candidate)
        || citationKey(candidate) === citationKey(result.code)) return null;
    return candidate;
}

export function matchedReplacement(original: SearchResult, target?: SearchResult): SearchResult | undefined {
    const replacement = explicitReplacement(original);
    return replacement && target && target.name?.trim() && citationKey(replacement) === citationKey(target.code)
        && usable.has(target.status) && !target.source_conflict && target.verification_level !== 'conflict'
        ? target : undefined;
}

export function resultForCitation(result: LookupState | undefined, replacements: Record<string, SearchResult>): SearchResult | undefined {
    if (!result || typeof result !== 'object' || 'unresolved' in result || result.source_conflict) return undefined;
    if (inactive.has(result.status)) {
        const code = explicitReplacement(result);
        return code ? matchedReplacement(result, replacements[code]) : undefined;
    }
    return usable.has(result.status) && !nonTransferable.has(result.match_type ?? '') ? result : undefined;
}

export const withEdition = (code: string, edition?: string | null) =>
    code && edition && !code.includes(edition) ? `${code}（${edition}）` : code;
