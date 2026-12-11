import { isExampleMiss } from './utils/exampleMiss';
import { CoverageFooter } from './components/CoverageFooter';
import { useState, useEffect, useCallback, useRef } from 'react';
import { api, type LookupState, type SearchResult, type StandardInfo, type Stats } from './api';
import { InputSection } from './components/InputSection';
import { ComparisonTable } from './components/ComparisonTable';
import { ExportModal } from './components/ExportModal';
import { checkStandardsConcurrently } from './utils/checkStandards';
import { acceptedCitation, withEdition } from './utils/citationActions';
import { extractLocalReferences } from './utils/localDocument';
import './App.css';

function App() {
  const [standards, setStandards] = useState<StandardInfo[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isExportOpen, setIsExportOpen] = useState(false);
  const [notice, setNotice] = useState<{ type: 'warning' | 'error'; text: string } | null>(null);

  // Results Map for comparison
  const [resultsMap, setResultsMap] = useState<Record<string, LookupState>>({});
  const [stats, setStats] = useState<Stats>({ count: 0, last_updated: null, current: 0, upcoming: 0, abolished: 0, replaced: 0, partially_amended: 0, unknown: 0, conflict: 0 });
  const resultKeys = useRef(new WeakMap<StandardInfo, string>());
  const nextResultKey = useRef(0);
  const rowRequests = useRef(new Map<string, symbol>());
  // Each extract/check-all/clear starts a new run; older responses are aborted and ignored.
  const lookupRun = useRef({ id: 0, controller: new AbortController() });

  const startLookupRun = useCallback(() => {
    lookupRun.current.controller.abort();
    lookupRun.current = { id: lookupRun.current.id + 1, controller: new AbortController() };
    return lookupRun.current;
  }, []);

  const getResultKey = useCallback((standard: StandardInfo): string => {
    const existing = resultKeys.current.get(standard);
    if (existing) return existing;
    const key = `row-${nextResultKey.current++}`;
    resultKeys.current.set(standard, key);
    return key;
  }, []);

  const checkStandard = useCallback(async (code: string, name?: string, edition?: string | null, resultKey?: string) => {
    // Should check if either code OR name exists
    if (!code && !name) return;

    // Keep a row-specific key so duplicate codes and editions cannot overwrite each other.
    const key = resultKey || code || name || 'unknown';
    const run = lookupRun.current;
    const { signal } = run.controller;
    const request = Symbol(key);
    rowRequests.current.set(key, request);
    const updateResult = (value: LookupState) => {
      if (lookupRun.current !== run || rowRequests.current.get(key) !== request) return;
      setResultsMap(prev => ({
        ...prev,
        [key]: value,
      }));
    };

    if (isExampleMiss(code, name)) {
      updateResult('demo_not_found');
      return;
    }

    updateResult('loading');
    try {
      // verify already falls back to a name lookup server-side and attaches a match
      // decision; a second client-side fuzzy search would show a result without one.
      const inputCode = withEdition(code, edition);
      const verified = await api.verifyStandard(inputCode, name, signal);
      if (verified.result) {
        updateResult(verified.result);
      } else if (verified.match_type === 'source_unavailable' || verified.match_type === 'ambiguous') {
        // A source failure or several candidates is not "no such standard".
        updateResult({ unresolved: true, match_type: verified.match_type, message: verified.message, candidates: verified.candidates ?? [] });
      } else {
        updateResult('not_found');
      }
    } catch {
      updateResult('error');
    }
  }, []);

  const checkStandards = useCallback(async (items: StandardInfo[]) => {
    const run = lookupRun.current;
    await checkStandardsConcurrently(
      items,
      std => checkStandard(std.code, std.name || undefined, std.edition || std.revision_year, getResultKey(std)),
      () => lookupRun.current === run,
    );
  }, [checkStandard, getResultKey]);

  useEffect(() => {
    api.getDatabaseStats().then(data => setStats(data)).catch(console.error);
  }, []);

  const handleExtract = async (text: string, localOnly: boolean) => {
    const run = startLookupRun();
    setNotice(null);
    setIsLoading(true);
    try {
      const extracted = localOnly ? extractLocalReferences(text) : await api.extractStandards(text);
      if (lookupRun.current !== run) return;
      const nonEmptyStandards = extracted.filter((standard) => (
        Boolean(standard.code?.trim()) || Boolean(standard.name?.trim())
      ));
      setResultsMap({}); // Clear previous results to avoid flickering or stale data
      setStandards(nonEmptyStandards);
      if (nonEmptyStandards.length === 0) {
        setNotice({ type: 'warning', text: localOnly ? '本机未识别出标准编号；可补全编号或在下方手动添加。原文未发送。' : '未提取到规范信息，请检查输入格式，或在下方表格手动添加规范名称和编号。' });
        return;
      }
      await checkStandards(nonEmptyStandards);
    } catch (error: unknown) {
      console.error('Error extracting standards:', error);
      const errorMsg = error instanceof Error ? error.message : '未知错误';
      setNotice({ type: 'error', text: `提取失败: ${errorMsg}。请检查网络连接后重试；如持续失败，可能是查新服务暂时不可用。` });
    } finally {
      if (lookupRun.current === run) setIsLoading(false);
    }
  };

  const handleClear = () => {
    startLookupRun();
    rowRequests.current.clear();
    setIsLoading(false);
    setNotice(null);
    setStandards([]);
    setResultsMap({});
  };

  const handleAddStandard = () => {
    setStandards((previous) => [...previous, { code: '', name: '', year: '' }]);
  };

  const handleRemoveStandard = (index: number) => {
    const newStandards = [...standards];
    newStandards.splice(index, 1);
    setStandards(newStandards);
  };

  const handleUpdateStandard = (index: number, field: keyof StandardInfo, value: string) => {
    const item = standards[index];
    if (item && item[field] !== value) {
      const key = getResultKey(item);
      rowRequests.current.delete(key);
      setResultsMap(previous => {
        if (!previous[key]) return previous;
        const next = { ...previous };
        delete next[key];
        return next;
      });
    }
    setStandards((previous) => {
      const newStandards = [...previous];
      while (newStandards.length <= index) {
        newStandards.push({ code: '', name: '', year: '' });
      }
      const oldItem = newStandards[index];
      const existingKey = resultKeys.current.get(oldItem);
      const updated = { ...oldItem, [field]: value };
      if (field === 'code' && value !== oldItem.code) {
        Object.assign(updated, { edition: null, revision_year: null, amendment: null, base_code: null, normalized_code: null });
      }
      if (existingKey) {
        resultKeys.current.set(updated, existingKey);
      }
      newStandards[index] = updated;
      return newStandards;
    });
  };

  const applyReference = (index: number, citation: StandardInfo) => {
    const current = standards[index];
    if (!current) return;
    const key = getResultKey(current);
    const updated = { ...current, ...citation, base_code: citation.code, normalized_code: citation.code };
    resultKeys.current.set(updated, key);
    setStandards(previous => previous.map(item => getResultKey(item) === key ? updated : item));
    void checkStandard(updated.code, updated.name || undefined, updated.edition, key);
  };
  const handleSelectCandidate = (index: number, candidate: SearchResult) => {
    applyReference(index, { code: candidate.code, name: candidate.name,
      edition: candidate.edition ?? null, revision_year: candidate.revision_year ?? null,
      amendment: candidate.amendment ?? null, year: /-(\d{4})$/.exec(candidate.code)?.[1] ?? null });
  };
  const handleAdoptCitation = (index: number, result: SearchResult) => {
    const citation = acceptedCitation(result);
    if (citation) applyReference(index, citation);
  };

  const handleCheckAll = async () => {
    if (standards.length === 0) return;
    const run = startLookupRun();
    setNotice(null);
    setIsLoading(true);
    setResultsMap({});
    try {
      await checkStandards(standards);
    } finally {
      if (lookupRun.current === run) setIsLoading(false);
    }
  };

  return (
    <div className="app-container">
      <header className="app-header">
        <span className="app-mark" aria-hidden="true">规</span>
        <h1>规范名称校验工具</h1>
      </header>

      <main className="app-content">
        <InputSection
          onExtract={handleExtract}
          onCheckAll={handleCheckAll}
          isLoading={isLoading}
          hasStandards={standards.length > 0}
        />

        {notice && (
          <div className={`app-notice app-notice--${notice.type}`} role="alert">
            <span>{notice.text}</span>
            <button type="button" className="app-notice-close" onClick={() => setNotice(null)} aria-label="关闭提示">&times;</button>
          </div>
        )}

        <ComparisonTable
          standards={standards}
          resultsMap={resultsMap}
          onCheckSingle={checkStandard}
          onSelectCandidate={handleSelectCandidate}
          onAdoptCitation={handleAdoptCitation}
          onOpenExport={() => setIsExportOpen(true)}
          getResultKey={getResultKey}
          onClear={handleClear}
          onAdd={handleAddStandard}
          onRemove={handleRemoveStandard}
          onUpdate={handleUpdateStandard}
          stats={stats}
        />

        {/* Footer & Export Row */}
        {standards.length > 0 && (
          <div className="export-actions-bar">
              <button
                className="btn-primary export-open-button"
                onClick={() => setIsExportOpen(true)}
              >
                导出规范引用
              </button>
          </div>
        )}
      </main>

      <CoverageFooter />

      <ExportModal
        isOpen={isExportOpen}
        onClose={() => setIsExportOpen(false)}
        standards={standards}
        resultsMap={resultsMap}
        getResultKey={getResultKey}
      />
    </div>
  );
}

export default App;
