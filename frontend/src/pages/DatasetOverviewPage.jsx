import React, { useMemo, useState } from 'react';
import { Database, Lock, Server } from 'lucide-react';
import { getWorldOverviewLocal } from '../services/api';
import { INDICATOR_META } from '../utils/indicatorConfig';

export default function DatasetOverviewPage({ onInvestigate }) {
  const world = useMemo(() => getWorldOverviewLocal(), []);
  const [typeFilter, setTypeFilter] = useState('all');

  const filteredIndicators = useMemo(() => {
    if (typeFilter === 'all') return world.indicators;
    return world.indicators.filter((i) => i.type === typeFilter);
  }, [world.indicators, typeFilter]);

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="rounded-2xl bg-slate-900/70 border border-slate-800 p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs text-sky-400 font-medium">
            <Database className="w-3.5 h-3.5" />
            Dataset Version: {world.dataset_version}
          </div>
          <h1 className="text-xl font-bold text-white">
            Synthetic Sample Dataset & API Endpoints
          </h1>
          <p className="text-xs text-slate-400 max-w-2xl">
            {world.description} Strictly uses .example domains, RFC-5737 IPs,
            placeholder phone numbers, and synthetic @upi.example handles.
          </p>
        </div>

        <div className="rounded-xl bg-slate-950 border border-slate-800 px-4 py-3 text-xs space-y-1">
          <div className="flex items-center gap-1.5 text-emerald-400 font-semibold">
            <Lock className="w-3.5 h-3.5" />
            Answer Key Isolated
          </div>
          <div className="text-slate-400">
            evaluation/answer_key.json is never accessed by UI or API.
          </div>
        </div>
      </div>

      {/* API Endpoints Reference */}
      <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <Server className="w-4 h-4 text-sky-400" />
          Finalized REST API Contract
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

      {/* Indicator Inventory */}
      <div className="rounded-xl bg-slate-900/70 border border-slate-800 overflow-hidden">
        <div className="p-4 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div className="text-sm font-semibold text-white">
            Sample Indicators ({filteredIndicators.length})
          </div>
          <div className="flex flex-wrap gap-1.5 text-xs">
            <button
              type="button"
              onClick={() => setTypeFilter('all')}
              className={`px-2.5 py-1 rounded-md border ${
                typeFilter === 'all'
                  ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                  : 'bg-slate-950 text-slate-400 border-slate-800'
              }`}
            >
              All
            </button>
            {Object.entries(INDICATOR_META).map(([typeKey, meta]) => (
              <button
                key={typeKey}
                type="button"
                onClick={() => setTypeFilter(typeKey)}
                className={`px-2.5 py-1 rounded-md border ${
                  typeFilter === typeKey
                    ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                    : 'bg-slate-950 text-slate-400 border-slate-800'
                }`}
              >
                {meta.label}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-4 py-2.5">ID</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">Fictional Value</th>
                <th className="px-4 py-2.5">First Seen</th>
                <th className="px-4 py-2.5">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {filteredIndicators.map((ind) => {
                const meta = INDICATOR_META[ind.type] || INDICATOR_META.domain;
                const isSeedable = ['domain', 'upi_id', 'phone'].includes(
                  ind.type
                );
                return (
                  <tr key={ind.id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono text-slate-400">
                      {ind.id}
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] border ${meta.badgeClass}`}
                      >
                        {meta.label}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-200">
                      {ind.value}
                    </td>
                    <td className="px-4 py-2.5 text-slate-400">
                      {ind.first_seen || 'N/A'}
                    </td>
                    <td className="px-4 py-2.5">
                      {isSeedable ? (
                        <button
                          type="button"
                          onClick={() =>
                            onInvestigate({
                              indicator: ind.value,
                              indicator_type: ind.type,
                              max_depth: 4,
                              include_weak_context: true,
                            })
                          }
                          className="text-sky-400 hover:text-sky-300 font-medium"
                        >
                          Investigate →
                        </button>
                      ) : (
                        <span className="text-slate-600">Pivot Target</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
