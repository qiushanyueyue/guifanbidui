import type { StandardInfo } from '../api';

const MAX_FILE = 5 * 1024 * 1024;
const MAX_XML = 12 * 1024 * 1024;
const MAX_TEXT = 1_000_000;
const DOCUMENT_XML = 'word/document.xml';
const WORD_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main';
const STRICT_WORD_NS = 'http://purl.oclc.org/ooxml/wordprocessingml/main';

export function decodePlainText(bytes: Uint8Array): string {
    if ((bytes[0] === 255 && bytes[1] === 254) || (bytes[0] === 254 && bytes[1] === 255)) {
        return new TextDecoder(bytes[0] === 255 ? 'utf-16le' : 'utf-16be', { fatal: true }).decode(bytes);
    }
    try { return new TextDecoder('utf-8', { fatal: true }).decode(bytes); }
    catch { return new TextDecoder('gb18030', { fatal: true }).decode(bytes); }
}

function wordText(xml: string): string {
    if (/<!DOCTYPE|<!ENTITY/i.test(xml)) throw new Error('不支持带自定义实体的 Word 文件。');
    const doc = new DOMParser().parseFromString(xml, 'application/xml');
    if (doc.querySelector('parsererror') || doc.documentElement.localName !== 'document'
        || ![WORD_NS, STRICT_WORD_NS].includes(doc.documentElement.namespaceURI ?? '')) {
        throw new Error('Word 正文无法读取。');
    }
    const ns = doc.documentElement.namespaceURI;
    const root = doc.getElementsByTagNameNS(ns, 'body')[0];
    if (!root) throw new Error('Word 文件没有正文。');
    return Array.from(root.getElementsByTagNameNS(ns, 'p')).map(paragraph => {
        const walker = doc.createTreeWalker(paragraph, NodeFilter.SHOW_ELEMENT);
        let line = '';
        for (let next = walker.nextNode(); next; next = walker.nextNode()) {
            const tag = next as Element;
            if (tag.namespaceURI !== ns || tag.closest('del, moveFrom')) continue;
            if (tag.localName === 't') line += tag.textContent || '';
            if (tag.localName === 'tab') line += '\t';
            if (tag.localName === 'br' || tag.localName === 'cr') line += '\n';
        }
        return line;
    }).join('\n');
}

export async function readLocalDocument(file: File): Promise<string> {
    if (!/\.(?:txt|docx)$/i.test(file.name)) throw new Error('请选择 .txt 或 .docx 文件。');
    if (!file.size || file.size > MAX_FILE) throw new Error('请选择非空且不超过 5 MB 的文件。');
    const bytes = new Uint8Array(await file.arrayBuffer());
    let text: string;
    if (/\.docx$/i.test(file.name)) {
        const { Unzip, UnzipInflate } = await import('fflate');
        let size = 0;
        let complete = false;
        const decoder = new TextDecoder('utf-8', { fatal: true });
        let xml = '';
        const unzip = new Unzip(entry => {
            if (entry.name !== DOCUMENT_XML) return;
            if (entry.originalSize !== undefined && entry.originalSize > MAX_XML) throw new Error('Word 正文过大。');
            entry.ondata = (error, chunk, final) => {
                if (error) throw error;
                size += chunk.length;
                if (size > MAX_XML) throw new Error('Word 正文过大。');
                xml += decoder.decode(chunk, { stream: !final });
                if (final) complete = true;
            };
            entry.start();
        });
        unzip.register(UnzipInflate);
        try {
            // Bound actual decompressed output; do not extract images or other entries.
            for (let off = 0; off < bytes.length && !complete; off += 1024) {
                unzip.push(bytes.subarray(off, off + 1024), off + 1024 >= bytes.length);
            }
            if (!complete) throw new Error('Word 正文不存在或文件已损坏。');
        } catch {
            throw new Error('无法读取 Word 正文：文件损坏、受保护或正文过大。');
        }
        text = wordText(xml);
    } else {
        text = decodePlainText(bytes);
    }
    text = text.replace(/\r\n?/g, '\n').trim();
    if (!text || text.includes('\0')) throw new Error('文件没有可读取的纯文本。');
    if (text.length > MAX_TEXT) throw new Error('正文超过 100 万字符，请拆分文件。');
    return text;
}

// Local-file mode deliberately recognizes structured citations, never falls back
// to sending a paragraph/file to the server. Unknown prose remains in the editor.
export function extractLocalReferences(text: string): StandardInfo[] {
    const source = text.normalize('NFKC').replace(/[‐‑‒–—−]/g, '-');
    const codePattern = /(?<![\w/])((?:(?:GBJ?|JGJ?|CJJ|CJ|JTG|TB|JT|JTS|DL|SL|NB|SH|HG|JC|YB|YD|YY|XF|GA|GY|WS|HJ|LY|NY|QB|QC|SC|SN|DBJ?\s?\d{1,4}|DG\/TJ\s?\d{2})(?:\s*\/\s*[TA])?|T\s*\/\s*[A-Z][A-Z0-9]{1,12}|CECS|建标)\s*\d{1,6}(?:[./-]\d{1,6})*(?:[-:]\d{2,4})|(?:CCCF-CPRZ|CNCA-C)\s*\d{1,4}(?:-\d{1,4})?:\d{4}|交公路发\s*[〔[(]\s*\d{4}\s*[〕\])]\s*\d+\s*号)(?![\w/-])(?:\s*\(\s*((?:19|20)\d{2}\s*年?\s*(?:修订版|年版|版|修订)|.*?局部修订)\s*\))?/gi;
    const found = new Map<string, StandardInfo>();
    for (const line of source.split('\n')) {
        let cursor = 0;
        for (const match of line.matchAll(codePattern)) {
            const raw = match[1].trim();
            const code = raw.replace(/\s*\/\s*/g, '/').replace(/\s+/g, ' ');
            const prefix = line.slice(cursor, match.index);
            const name = /《([^《》\n]{1,90})》\s*[:：,(]*\s*$/.exec(prefix)?.[1]?.trim() || null;
            const edition = match[2]?.trim() || null;
            const key = JSON.stringify([code.replace(/\s/g, '').toUpperCase(), edition]);
            if (!found.has(key) || (!found.get(key)?.name && name)) {
                found.set(key, { code, name, edition, year: /-(\d{4})$/.exec(code)?.[1] ?? null });
            }
            cursor = match.index + match[0].length;
        }
    }
    return [...found.values()];
}
