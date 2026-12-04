import React, { useMemo, useState } from 'react';
import { Calendar, Layers, Search, ShieldAlert } from 'lucide-react';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatDatasetDate,
} from '../utils/indicatorConfig';

export default function DiscoveredIndicatorsList({
  indicators = [],
  selectedNodeId,
  onSelectIndicator,
}) {
  const [searchTerm, setSearchTerm] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [scopeFilter, setScopeFilter] = useState('all');

  const categoryCounts = useMemo(() => {
    const counts = {};
    for (const ind of indicators) {
      counts[ind.type] = (counts[ind.type] || 0) + 1;
    }
    return counts;
  }, [indicators]);

  const filtered = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return indicators.filter((ind) => {
      if (categoryFilter !== 'all' && ind.type !== categoryFilter) return false;
      if (scopeFilter === 'strong' && ind.is_contextual_only) return false;
      if (scopeFilter === 'weak' && !ind.is_contextual_only) return false;
      if (scopeFilter === 'hop1' && ind.hop_distance !== 1) return false;
      if (!q) return true;
      const metaText = JSON.stringify(ind.metadata || {}).toLowerCase();
      return (
        ind.value.toLowerCase().includes(q) ||
        ind.id.toLowerCase().includes(q) ||
        metaText.includes(q)
      );
    });
  }, [indicators, searchTerm, categoryFilter, scopeFilter]);

  return (
    <div className="rounded-xl bg-slate-900/70 border border-slate-800 overflow-hidden">
      <div className="p-4 border-b border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Discovered Infrastructure Indicators ({filtered.length} of{' '}
              {indicators.length})
            </h3>
            <p className="text-xs text-slate-400">
              Click any discovered indicator to inspect its metadata and highlight
              it in the graph.
            </p>
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter discovered indicators..."
              className="w-full pl-8 pr-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-sky-500"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          {[
            { id: 'all', label: `All (${indicators.length})` },
            {
              id: 'strong',
              label: `Strong Attribution (${
                indicators.filter((i) => !i.is_contextual_only).length
              })`,
            },
            {
              id: 'weak',
              label: `Context Only (${
                indicators.filter((i) => i.is_contextual_only).length
              })`,
            },
            {
              id: 'hop1',
              label: `Direct Hop 1 (${
                indicators.filter((i) => i.hop_distance === 1).length
              })`,
            },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setScopeFilter(tab.id)}
              className={`px-2.5 py-1 rounded-md border transition-colors ${
                scopeFilter === tab.id
                  ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                  : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-[11px] pt-1 border-t border-slate-800/80">
          <span className="text-slate-500 inline-flex items-center gap-1 mr-1">
            <Layers className="w-3 h-3" />
            Type:
          </span>
          <button
            type="button"
            onClick={() => setCategoryFilter('all')}
            className={`px-2 py-0.5 rounded-full border ${
              categoryFilter === 'all'
                ? 'bg-slate-100 text-slate-950 border-slate-100 font-semibold'
                : 'bg-slate-950 text-slate-400 border-slate-800'
            }`}
          >
            All
          </button>
          {Object.entries(categoryCounts).map(([cat, count]) => {
            const meta = INDICATOR_META[cat] || INDICATOR_META.domain;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`px-2 py-0.5 rounded-full border ${
                  categoryFilter === cat
                    ? `${meta.badgeClass} font-semibold`
                    : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                {meta.label} ({count})
              </button>
            );
          })}
        </div>
      </div>

      <div className="p-4 grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
        {filtered.map((ind) => {
          const meta = INDICATOR_META[ind.type] || INDICATOR_META.domain;
          const conf =
            CONFIDENCE_META[ind.attribution_strength] || CONFIDENCE_META.Low;
          const isSelected = ind.id === selectedNodeId;
          const summaryMeta =
            ind.metadata?.impersonated_theme ||
            ind.metadata?.observed_context ||
            ind.metadata?.template_family ||
            ind.metadata?.site_category ||
            ind.metadata?.ip_range ||
            ind.metadata?.issuer ||
            'Discovered infrastructure indicator';

          return (
            <button
              key={ind.id}
              type="button"
              onClick={() => onSelectIndicator?.(ind)}
              className={`text-left rounded-xl p-3.5 border transition-all space-y-2 ${
                isSelected
                  ? 'bg-sky-950/40 border-sky-400 ring-1 ring-sky-400/40'
                  : 'bg-slate-950/80 border-slate-800 hover:border-slate-700 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${meta.badgeClass}`}
                >
                  {meta.label}
                </span>
                <div className="flex items-center gap-1.5">
                  <span className="text-[10px] font-mono text-slate-400">
                    {ind.hop_distance === 0
                      ? 'SEED'
                      : `HOP ${ind.hop_distance}`}
                  </span>
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] font-medium border ${conf.badgeClass}`}
                  >
                    {ind.attribution_strength}
                  </span>
                </div>
              </div>

              <div className="font-mono text-xs font-semibold text-white truncate">
                {ind.value}
              </div>

              <div className="text-[11px] text-slate-400 line-clamp-1">
                {summaryMeta}
              </div>

              <div className="pt-1.5 border-t border-slate-800/80 flex items-center justify-between text-[10px] text-slate-500">
                <span className="inline-flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  {formatDatasetDate(ind.first_seen)}
                </span>
                {ind.is_contextual_only ? (
                  <span className="inline-flex items-center gap-1 text-amber-400">
                    <ShieldAlert className="w-3 h-3" />
                    Context Only
                  </span>
                ) : (
                  <span className="font-mono text-slate-500">{ind.id}</span>
                )}
              </div>
            </button>
          );
        })}

        {filtered.length === 0 && (
          <div className="md:col-span-2 xl:col-span-3 py-8 text-center text-xs text-slate-500">
            No discovered indicators match the current filter.
          </div>
        )}
      </div>
    </div>
  );
}
