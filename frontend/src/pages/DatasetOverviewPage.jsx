import React, { useEffect, useMemo, useState } from 'react';
import {
  Database,
  LayoutGrid,
  Link2,
  Lock,
  Search,
  Server,
  Table as TableIcon,
} from 'lucide-react';
import IndicatorDetailPanel from '../components/IndicatorDetailPanel';
import {
  getIndicatorDetailsLocal,
  getWorldOverviewLocal,
} from '../services/api';
import { INDICATOR_META, formatDatasetDate } from '../utils/indicatorConfig';

const ROLE_TABS = [
  { id: 'all', label: 'All Indicators' },
  { id: 'seeds', label: 'Seed Inputs (Domain / UPI / Phone)' },
  { id: 'artifacts', label: 'Technical Artifacts (Cert / Kit / Track)' },
  { id: 'infra', label: 'Hosting & Context' },
];

export default function DatasetOverviewPage({
  selectedIndicatorId,
  onSelectIndicatorId,
  onInvestigate,
}) {
  const world = useMemo(() => getWorldOverviewLocal(), []);
  const [searchQuery, setSearchQuery] = useState('');
  const [typeFilter, setTypeFilter] = useState('all');
  const [roleFilter, setRoleFilter] = useState('all');
  const [viewMode, setViewMode] = useState('cards');
  const [visibleLimit, setVisibleLimit] = useState(48);

  useEffect(() => {
    setVisibleLimit(48);
  }, [searchQuery, typeFilter, roleFilter]);

  // Auto-select first indicator so details are immediately visible
  useEffect(() => {
    if (!selectedIndicatorId && world.indicators.length > 0) {
      onSelectIndicatorId?.(world.indicators[0].id);
    }
  }, [selectedIndicatorId, world.indicators, onSelectIndicatorId]);

  const typeCounts = useMemo(() => {
    const counts = {};
    for (const ind of world.indicators) {
      counts[ind.type] = (counts[ind.type] || 0) + 1;
    }
    return counts;
  }, [world.indicators]);

  const filteredIndicators = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return world.indicators.filter((ind) => {
      if (typeFilter !== 'all' && ind.type !== typeFilter) return false;

      if (roleFilter === 'seeds' && !['domain', 'upi_id', 'phone'].includes(ind.type)) {
        return false;
      }
      if (
        roleFilter === 'artifacts' &&
        !['ssl_cert', 'phishing_kit', 'tracking_id', 'email'].includes(ind.type)
      ) {
        return false;
      }
      if (
        roleFilter === 'infra' &&
        !['ip_address', 'hosting_provider'].includes(ind.type)
      ) {
        return false;
      }

      if (!q) return true;
      const metadataStr = JSON.stringify(ind.metadata || {}).toLowerCase();
      return (
        ind.id.toLowerCase().includes(q) ||
        ind.value.toLowerCase().includes(q) ||
        (ind.label || '').toLowerCase().includes(q) ||
        metadataStr.includes(q)
      );
    });
  }, [world.indicators, searchQuery, typeFilter, roleFilter]);

  const selectedDetails = useMemo(
    () => getIndicatorDetailsLocal(selectedIndicatorId),
    [selectedIndicatorId]
  );

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl bg-slate-900/70 border border-slate-800 p-5 lg:p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs text-sky-400 font-medium">
            <Database className="w-3.5 h-3.5" />
            Dataset Version: {world.dataset_version} • {world.indicators.length}{' '}
            Indicators • {world.relationships.length} Relationships
          </div>
          <h1 className="text-xl font-bold text-white">
            Dataset Explorer & Infrastructure Details
          </h1>
          <p className="text-xs text-slate-400 max-w-2xl">
            Browse every fictional indicator in the agreed{' '}
            <code className="text-slate-300">world.json</code> and{' '}
            <code className="text-slate-300">relationships.json</code>{' '}
            structure, inspect metadata and confidence-scored evidence, or pivot
            directly into the graph.
          </p>
        </div>

        <div className="rounded-xl bg-slate-950 border border-slate-800 px-4 py-3 text-xs space-y-1">
          <div className="flex items-center gap-1.5 text-emerald-400 font-semibold">
            <Lock className="w-3.5 h-3.5" />
            Answer Key Isolated
          </div>
          <div className="text-slate-400">
            evaluation/answer_key.json is never loaded by the UI.
          </div>
        </div>
      </div>

      {/* Filters & Search Controls */}
      <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-3">
        <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
          <div className="relative flex-1 max-w-xl">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by ID, value, theme, IP range, or metadata..."
              className="w-full pl-10 pr-4 py-2 rounded-xl bg-slate-950 border border-slate-700 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-sky-500"
            />
          </div>

          <div className="flex items-center gap-2">
            <div className="flex items-center rounded-lg bg-slate-950 border border-slate-800 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode('cards')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md transition-colors ${
                  viewMode === 'cards'
                    ? 'bg-sky-500/20 text-sky-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <LayoutGrid className="w-3.5 h-3.5" />
                Cards
              </button>
              <button
                type="button"
                onClick={() => setViewMode('table')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md transition-colors ${
                  viewMode === 'table'
                    ? 'bg-sky-500/20 text-sky-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <TableIcon className="w-3.5 h-3.5" />
                Table
              </button>
            </div>
          </div>
        </div>

        {/* Role Tabs */}
        <div className="flex flex-wrap gap-1.5 text-xs">
          {ROLE_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setRoleFilter(tab.id)}
              className={`px-3 py-1 rounded-lg border transition-colors ${
                roleFilter === tab.id
                  ? 'bg-sky-500/15 text-sky-300 border-sky-500/40 font-medium'
                  : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Type Pills */}
        <div className="flex flex-wrap gap-1.5 text-[11px] pt-1 border-t border-slate-800/80">
          <button
            type="button"
            onClick={() => setTypeFilter('all')}
            className={`px-2.5 py-1 rounded-full border ${
              typeFilter === 'all'
                ? 'bg-slate-100 text-slate-950 border-slate-100 font-semibold'
                : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
            }`}
          >
            All Types ({world.indicators.length})
          </button>
          {Object.entries(INDICATOR_META).map(([typeKey, meta]) => {
            const count = typeCounts[typeKey] || 0;
            if (count === 0) return null;
            return (
              <button
                key={typeKey}
                type="button"
                onClick={() => setTypeFilter(typeKey)}
                className={`px-2.5 py-1 rounded-full border transition-colors ${
                  typeFilter === typeKey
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

      {/* Main Two-Column Explorer: Indicators List + Selected Indicator Detail Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-7 space-y-3">
          {viewMode === 'cards' ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {filteredIndicators.slice(0, visibleLimit).map((ind) => {
                const meta = INDICATOR_META[ind.type] || INDICATOR_META.domain;
                const isSelected = ind.id === selectedIndicatorId;
                const previewMeta =
                  ind.metadata?.impersonated_theme ||
                  ind.metadata?.brand ||
                  ind.metadata?.template_family ||
                  ind.metadata?.observed_context ||
                  ind.metadata?.provider_type ||
                  ind.metadata?.site_category ||
                  ind.metadata?.psp ||
                  ind.metadata?.contact_type ||
                  ind.metadata?.issuer ||
                  ind.metadata?.vendor ||
                  ind.metadata?.asn ||
                  ind.metadata?.subnet ||
                  ind.metadata?.note ||
                  'Synthetic indicator record';

                return (
                  <button
                    key={ind.id}
                    type="button"
                    onClick={() => onSelectIndicatorId?.(ind.id)}
                    className={`text-left rounded-xl p-4 border transition-all space-y-2.5 ${
                      isSelected
                        ? 'bg-sky-950/40 border-sky-400 ring-1 ring-sky-400/40'
                        : 'bg-slate-900/70 border-slate-800 hover:border-slate-700 hover:bg-slate-900'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${meta.badgeClass}`}
                      >
                        {meta.label}
                      </span>
                      <span className="text-[11px] font-mono text-slate-500">
                        {ind.id}
                      </span>
                    </div>

                    <div className="font-mono text-sm font-semibold text-white truncate">
                      {ind.value}
                    </div>

                    <p className="text-xs text-slate-400 line-clamp-2 min-h-[2rem]">
                      {previewMeta}
                    </p>

                    <div className="pt-2 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400">
                      <span className="inline-flex items-center gap-1">
                        <Link2 className="w-3 h-3 text-sky-400" />
                        {ind.relationship_count} link(s)
                      </span>
                      <span className="font-mono text-slate-500">
                        {ind.first_seen || 'No date'}
                      </span>
                    </div>
                  </button>
                );
              })}

              {filteredIndicators.length === 0 && (
                <div className="sm:col-span-2 rounded-xl bg-slate-900/60 border border-slate-800 p-8 text-center text-xs text-slate-400">
                  No sample indicators match your search or filter criteria.
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-xl bg-slate-900/70 border border-slate-800 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="px-3.5 py-2.5">ID</th>
                      <th className="px-3.5 py-2.5">Type</th>
                      <th className="px-3.5 py-2.5">Fictional Value</th>
                      <th className="px-3.5 py-2.5">Links</th>
                      <th className="px-3.5 py-2.5">First Seen</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80">
                    {filteredIndicators.slice(0, visibleLimit).map((ind) => {
                      const meta =
                        INDICATOR_META[ind.type] || INDICATOR_META.domain;
                      const isSelected = ind.id === selectedIndicatorId;
                      return (
                        <tr
                          key={ind.id}
                          onClick={() => onSelectIndicatorId?.(ind.id)}
                          className={`cursor-pointer transition-colors ${
                            isSelected
                              ? 'bg-sky-500/15'
                              : 'hover:bg-slate-800/40'
                          }`}
                        >
                          <td className="px-3.5 py-2.5 font-mono text-slate-400">
                            {ind.id}
                          </td>
                          <td className="px-3.5 py-2.5">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] border ${meta.badgeClass}`}
                            >
                              {meta.shortLabel}
                            </span>
                          </td>
                          <td className="px-3.5 py-2.5 font-mono text-slate-200">
                            {ind.value}
                          </td>
                          <td className="px-3.5 py-2.5 text-slate-300">
                            {ind.relationship_count}
                          </td>
                          <td className="px-3.5 py-2.5 text-slate-400 whitespace-nowrap">
                            {formatDatasetDate(ind.first_seen)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {filteredIndicators.length > visibleLimit && (
            <div className="pt-2 flex items-center justify-between text-xs text-slate-400">
              <span>
                Showing {visibleLimit} of {filteredIndicators.length} matching
                indicators
              </span>
              <button
                type="button"
                onClick={() => setVisibleLimit((v) => v + 48)}
                className="px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-sky-300 font-medium"
              >
                Load more indicators
              </button>
            </div>
          )}
        </div>

        {/* Sticky Detail Inspector */}
        <div className="lg:col-span-5 lg:sticky lg:top-5">
          <IndicatorDetailPanel
            details={selectedDetails}
            onSelectIndicator={(id) => onSelectIndicatorId?.(id)}
            onInvestigate={onInvestigate}
          />
        </div>
      </div>

      {/* API Endpoints Reference */}
      <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Server className="w-4 h-4 text-sky-400" />
          Agreed REST API Contract Endpoints
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs">
          {[
            { method: 'GET', path: '/api/health', desc: 'Dataset counts & API health' },
            { method: 'GET', path: '/api/indicators/suggestions', desc: 'Searchable seed indicators' },
            { method: 'POST', path: '/api/investigate', desc: 'Run Part A Pivot Engine traversal' },
            { method: 'POST', path: '/api/case-file', desc: 'Build Part C structured case file' },
            { method: 'POST', path: '/api/case-file/export/json', desc: 'Download JSON evidence package' },
            { method: 'POST', path: '/api/case-file/export/pdf', desc: 'Download ReportLab PDF report' },
          ].map((ep) => (
            <div
              key={ep.path}
              className="rounded-lg bg-slate-950 border border-slate-800 px-3 py-2.5 flex items-center justify-between gap-2"
            >
              <div className="font-mono text-slate-200">
                <span className="text-sky-400 font-semibold mr-2">
                  {ep.method}
                </span>
                {ep.path}
              </div>
              <span className="text-slate-400 text-right">{ep.desc}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
