import React, { useEffect, useRef, useState } from 'react';
import { Globe, Loader2, Phone, Search, Wallet } from 'lucide-react';
import { fetchSuggestions } from '../services/api';
import { INDICATOR_META, detectSeedType } from '../utils/indicatorConfig';

const SEED_MODES = [
  { id: 'auto', label: 'Auto-Detect', icon: Search },
  { id: 'domain', label: 'Domain', icon: Globe },
  { id: 'upi_id', label: 'UPI ID', icon: Wallet },
  { id: 'phone', label: 'Phone', icon: Phone },
];

const QUICK_SAMPLES = [
  { label: 'Campaign A (E-Challan)', value: 'echallan-pay-01.example', type: 'domain' },
  { label: 'Campaign A (UPI)', value: 'trafficfine01@upi.example', type: 'upi_id' },
  { label: 'Campaign B (Bank KYC)', value: 'fast-kyc-01.example', type: 'domain' },
  { label: 'Campaign C (Courier Phone)', value: '+91-0000000301', type: 'phone' },
];

export default function SearchBar({
  onInvestigate,
  isLoading = false,
  initialValue = '',
  compact = false,
}) {
  const [query, setQuery] = useState(initialValue);
  const [selectedType, setSelectedType] = useState('auto');
  const [maxDepth, setMaxDepth] = useState(4);
  const [algorithm, setAlgorithm] = useState('bfs');
  const [includeWeakContext, setIncludeWeakContext] = useState(true);
  const [suggestions, setSuggestions] = useState([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);
  const [validationError, setValidationError] = useState('');
  const containerRef = useRef(null);

  useEffect(() => {
    setQuery(initialValue);
  }, [initialValue]);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Query backend /api/indicators/suggestions with debounce as user types
  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed || !showDropdown) {
      setSuggestions([]);
      return;
    }

    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoadingSuggestions(true);
      try {
        const res = await fetchSuggestions(
          trimmed,
          selectedType === 'auto' ? null : selectedType
        );
        if (!cancelled) {
          setSuggestions((res.data || []).slice(0, 8));
        }
      } catch {
        if (!cancelled) setSuggestions([]);
      } finally {
        if (!cancelled) setLoadingSuggestions(false);
      }
    }, 180);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, selectedType, showDropdown]);

  const effectiveType =
    selectedType === 'auto' ? detectSeedType(query) : selectedType;

  const submitValue = (indicatorValue, explicitType = null) => {
    setValidationError('');
    setShowDropdown(false);
    onInvestigate({
      indicator: indicatorValue,
      indicator_type: explicitType,
      max_depth: maxDepth,
      include_weak_context: includeWeakContext,
      algorithm,
    });
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!query.trim()) {
      setValidationError('Please enter a domain, UPI ID, or phone number.');
      return;
    }
    submitValue(query.trim(), selectedType === 'auto' ? null : selectedType);
  };

  const handleSampleClick = (sample) => {
    setQuery(sample.value);
    setSelectedType(sample.type);
    submitValue(sample.value, sample.type);
  };

  return (
    <div className="space-y-3" ref={containerRef}>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {SEED_MODES.map((mode) => {
            const Icon = mode.icon;
            const active = selectedType === mode.id;
            return (
              <button
                key={mode.id}
                type="button"
                onClick={() => setSelectedType(mode.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  active
                    ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                    : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {mode.label}
              </button>
            );
          })}

          <div className="ml-auto flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-xs text-slate-400">
              <span>Traversal:</span>
              <select
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value)}
                className="rounded-md bg-slate-900 border border-slate-700 text-slate-200 text-xs px-2 py-1 focus:outline-none focus:border-sky-500"
              >
                <option value="bfs">BFS</option>
                <option value="dfs">DFS</option>
              </select>
            </label>

            <label className="inline-flex items-center gap-1.5 text-xs text-slate-400">
              <span>Max Hops:</span>
              <select
                value={maxDepth}
                onChange={(e) => setMaxDepth(Number(e.target.value))}
                className="rounded-md bg-slate-900 border border-slate-700 text-slate-200 text-xs px-2 py-1 focus:outline-none focus:border-sky-500"
              >
                <option value={2}>2</option>
                <option value={3}>3</option>
                <option value={4}>4</option>
                <option value={6}>6</option>
              </select>
            </label>

            <label className="inline-flex items-center gap-2 text-xs text-slate-400 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={includeWeakContext}
                onChange={(e) => setIncludeWeakContext(e.target.checked)}
                className="rounded border-slate-700 bg-slate-900 text-sky-500 focus:ring-sky-500"
              />
              Show weak hosting decoys (no pivot)
            </label>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5 relative">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={query}
              onFocus={() => setShowDropdown(true)}
              onChange={(e) => {
                setValidationError('');
                setQuery(e.target.value);
                setShowDropdown(true);
              }}
              placeholder="Enter suspicious domain, UPI ID, or phone (e.g. echallan-pay-01.example)"
              className="w-full pl-10 pr-28 py-3 rounded-xl bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500"
            />
            {query.trim() && (
              <span className="absolute right-3 top-1/2 -translate-y-1/2 px-2 py-0.5 rounded text-[11px] font-mono bg-slate-800 text-slate-300 border border-slate-700">
                {effectiveType}
              </span>
            )}

            {/* Live Backend Autocomplete Suggestions */}
            {showDropdown && query.trim().length > 0 && (
              <div className="absolute left-0 right-0 top-full mt-1.5 z-30 rounded-xl bg-slate-900 border border-slate-700 shadow-2xl overflow-hidden">
                {loadingSuggestions ? (
                  <div className="px-3.5 py-2.5 text-xs text-slate-400 flex items-center gap-2">
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-sky-400" />
                    Searching indexed indicators...
                  </div>
                ) : suggestions.length > 0 ? (
                  <div className="divide-y divide-slate-800/80 max-h-60 overflow-y-auto">
                    {suggestions.map((item) => {
                      const meta =
                        INDICATOR_META[item.type] || INDICATOR_META.domain;
                      return (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => {
                            setQuery(item.value);
                            setSelectedType(item.type);
                            submitValue(item.value, item.type);
                          }}
                          className="w-full px-3.5 py-2.5 flex items-center justify-between gap-2 hover:bg-slate-800/80 text-left transition-colors"
                        >
                          <div className="flex items-center gap-2 min-w-0">
                            <span
                              className={`px-1.5 py-0.5 rounded text-[10px] border shrink-0 ${meta.badgeClass}`}
                            >
                              {meta.shortLabel}
                            </span>
                            <span className="font-mono text-xs text-slate-100 truncate">
                              {item.value}
                            </span>
                          </div>
                          <span className="text-[11px] text-slate-500 shrink-0">
                            {item.id}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                ) : (
                  <div className="px-3.5 py-2.5 text-xs text-slate-500">
                    Press Investigate to query backend for &ldquo;{query.trim()}&rdquo;
                  </div>
                )}
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="px-5 py-3 rounded-xl bg-sky-500 hover:bg-sky-400 disabled:bg-slate-800 disabled:text-slate-500 text-slate-950 font-semibold text-sm transition-colors shrink-0 inline-flex items-center justify-center gap-2"
          >
            {isLoading && <Loader2 className="w-4 h-4 animate-spin" />}
            {isLoading ? 'Pivoting...' : 'Investigate Indicator'}
          </button>
        </div>

        {validationError && (
          <p className="text-xs text-rose-300">{validationError}</p>
        )}
      </form>

      {!compact && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs text-slate-500">Quick sample seeds:</span>
          {QUICK_SAMPLES.map((sample) => (
            <button
              key={sample.value}
              type="button"
              onClick={() => handleSampleClick(sample)}
              className="px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs text-slate-300 transition-colors"
            >
              <span className="text-sky-400 font-mono">{sample.value}</span>
              <span className="text-slate-500 ml-1.5">({sample.label})</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
