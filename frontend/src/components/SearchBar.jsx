import React, { useState } from 'react';
import { Globe, Phone, Search, Wallet } from 'lucide-react';
import { detectSeedType } from '../utils/indicatorConfig';

const SEED_MODES = [
  { id: 'auto', label: 'Auto-Detect', icon: Search },
  { id: 'domain', label: 'Domain', icon: Globe },
  { id: 'upi_id', label: 'UPI ID', icon: Wallet },
  { id: 'phone', label: 'Phone', icon: Phone },
];

const QUICK_SAMPLES = [
  { label: 'Fake E-Challan Domain', value: 'echallan-pay.example', type: 'domain' },
  { label: 'Challan UPI Handle', value: 'challan.pay@upi.example', type: 'upi_id' },
  { label: 'Fake Bank KYC Domain', value: 'fast-kyc.example', type: 'domain' },
  { label: 'Courier Scam Phone', value: '+91-0000000303', type: 'phone' },
];

export default function SearchBar({
  onInvestigate,
  isLoading = false,
  initialValue = '',
  compact = false,
}) {
  const [query, setQuery] = useState(initialValue);
  const [selectedType, setSelectedType] = useState('auto');
  const [includeWeakContext, setIncludeWeakContext] = useState(true);

  const effectiveType =
    selectedType === 'auto' ? detectSeedType(query) : selectedType;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    onInvestigate({
      indicator: query.trim(),
      indicator_type: selectedType === 'auto' ? null : selectedType,
      max_depth: 4,
      include_weak_context: includeWeakContext,
    });
  };

  const handleSampleClick = (sample) => {
    setQuery(sample.value);
    setSelectedType(sample.type);
    onInvestigate({
      indicator: sample.value,
      indicator_type: sample.type,
      max_depth: 4,
      include_weak_context: includeWeakContext,
    });
  };

  return (
    <div className="space-y-3">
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

          <label className="ml-auto inline-flex items-center gap-2 text-xs text-slate-400 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeWeakContext}
              onChange={(e) => setIncludeWeakContext(e.target.checked)}
              className="rounded border-slate-700 bg-slate-900 text-sky-500 focus:ring-sky-500"
            />
            Show weak hosting decoys (no pivot expansion)
          </label>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter suspicious domain, UPI ID, or phone (e.g. echallan-pay.example)"
              className="w-full pl-10 pr-28 py-3 rounded-xl bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-sky-500 focus:ring-1 focus:ring-sky-500"
            />
            {query.trim() && (
              <span className="absolute right-3 top-1/2 -translate-y-1/2 px-2 py-0.5 rounded text-[11px] font-mono bg-slate-800 text-slate-300 border border-slate-700">
                {effectiveType}
              </span>
            )}
          </div>

          <button
            type="submit"
            disabled={isLoading || !query.trim()}
            className="px-5 py-3 rounded-xl bg-sky-500 hover:bg-sky-400 disabled:bg-slate-800 disabled:text-slate-500 text-slate-950 font-semibold text-sm transition-colors shrink-0"
          >
            {isLoading ? 'Pivoting...' : 'Investigate Indicator'}
          </button>
        </div>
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
