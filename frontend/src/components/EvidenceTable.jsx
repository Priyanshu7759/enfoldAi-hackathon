import React, { useMemo, useState } from 'react';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatDatasetDate,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

export default function EvidenceTable({
  indicators = [],
  relationships = [],
  onSelectIndicator,
  onSelectEdge,
}) {
  const [filterMode, setFilterMode] = useState('all');
  const [confidenceFilter, setConfidenceFilter] = useState('all');
  const [relTypeFilter, setRelTypeFilter] = useState('all');

  const availableRelTypes = useMemo(
    () => Array.from(new Set(relationships.map((r) => r.relationship_type))).sort(),
    [relationships]
  );

  const rows = useMemo(() => {
    const indMap = new Map(indicators.map((i) => [i.id, i]));
    return relationships
      .filter((rel) => {
        if (filterMode === 'strong' && rel.is_weak_context) return false;
        if (filterMode === 'weak' && !rel.is_weak_context) return false;
        if (
          confidenceFilter !== 'all' &&
          rel.confidence_level !== confidenceFilter
        ) {
          return false;
        }
        if (
          relTypeFilter !== 'all' &&
          rel.relationship_type !== relTypeFilter
        ) {
          return false;
        }
        return true;
      })
      .map((rel) => ({
        rel,
        source: indMap.get(rel.source_id),
        target: indMap.get(rel.target_id),
      }));
  }, [indicators, relationships, filterMode, confidenceFilter, relTypeFilter]);

  return (
    <div className="rounded-xl bg-slate-900/70 border border-slate-800 overflow-hidden">
      <div className="px-4 py-3.5 border-b border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Relationship Types, Confidence & Evidence ({rows.length} of{' '}
              {relationships.length})
            </h3>
            <p className="text-xs text-slate-400">
              Every connection displays its relationship type, confidence tier,
              numeric score, and supporting dataset record.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={relTypeFilter}
              onChange={(e) => setRelTypeFilter(e.target.value)}
              className="rounded-md bg-slate-950 border border-slate-700 text-slate-200 px-2.5 py-1 text-xs focus:outline-none focus:border-sky-500"
            >
              <option value="all">All Relationship Types</option>
              {availableRelTypes.map((rt) => (
                <option key={rt} value={rt}>
                  {formatRelationshipLabel(rt)}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-1.5">
            {[
              { id: 'all', label: `All (${relationships.length})` },
              {
                id: 'strong',
                label: `Strong Pivot (${
                  relationships.filter((r) => !r.is_weak_context).length
                })`,
              },
              {
                id: 'weak',
                label: `Weak Context (${
                  relationships.filter((r) => r.is_weak_context).length
                })`,
              },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilterMode(tab.id)}
                className={`px-2.5 py-1 rounded-md border transition-colors ${
                  filterMode === tab.id
                    ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                    : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-1">
            {['all', 'High', 'Medium', 'Low', 'Very Low'].map((level) => (
              <button
                key={level}
                type="button"
                onClick={() => setConfidenceFilter(level)}
                className={`px-2 py-0.5 rounded-full text-[11px] border transition-colors ${
                  confidenceFilter === level
                    ? 'bg-slate-100 text-slate-950 border-slate-100 font-semibold'
                    : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                {level === 'all' ? 'All Confidence' : level}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/70 text-slate-400 border-b border-slate-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Source Indicator</th>
              <th className="px-4 py-2.5 font-medium">Relationship Type</th>
              <th className="px-4 py-2.5 font-medium">Target Indicator</th>
              <th className="px-4 py-2.5 font-medium">Confidence</th>
              <th className="px-4 py-2.5 font-medium">Observed</th>
              <th className="px-4 py-2.5 font-medium">Supporting Evidence</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {rows.map(({ rel, source, target }) => {
              const conf =
                CONFIDENCE_META[rel.confidence_level] || CONFIDENCE_META.Low;
              const srcMeta =
                INDICATOR_META[source?.type] || INDICATOR_META.domain;
              const tgtMeta =
                INDICATOR_META[target?.type] || INDICATOR_META.domain;
              const pct = Math.round((rel.confidence_score ?? 0.5) * 100);

              return (
                <tr
                  key={rel.id}
                  onClick={() => onSelectEdge?.(rel)}
                  className="hover:bg-slate-800/40 transition-colors cursor-pointer"
                >
                  <td className="px-4 py-3 font-mono text-slate-200 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        source && onSelectIndicator?.(source);
                      }}
                      className="hover:text-sky-300 text-left"
                    >
                      <span
                        className={`inline-block mr-1.5 px-1.5 py-0.5 rounded text-[10px] border ${srcMeta.badgeClass}`}
                      >
                        {srcMeta.shortLabel}
                      </span>
                      {rel.source_value}
                    </button>
                  </td>
                  <td className="px-4 py-3 text-slate-200 whitespace-nowrap font-medium">
                    {formatRelationshipLabel(rel.relationship_type)}
                    {rel.is_weak_context && (
                      <span className="ml-1.5 text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                        Weak
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        target && onSelectIndicator?.(target);
                      }}
                      className="hover:text-sky-300 text-left"
                    >
                      <span
                        className={`inline-block mr-1.5 px-1.5 py-0.5 rounded text-[10px] border ${tgtMeta.badgeClass}`}
                      >
                        {tgtMeta.shortLabel}
                      </span>
                      {rel.target_value}
                    </button>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${conf.badgeClass}`}
                      >
                        {rel.confidence_level}
                      </span>
                      <span className="font-mono text-[11px] text-slate-400">
                        {pct}%
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-400 whitespace-nowrap font-mono text-[11px]">
                    {formatDatasetDate(rel.observed_at)}
                  </td>
                  <td className="px-4 py-3 text-slate-300 min-w-[260px]">
                    {rel.evidence}
                  </td>
                </tr>
              );
            })}
            {rows.length === 0 && (
              <tr>
                <td
                  colSpan={6}
                  className="px-4 py-6 text-center text-slate-500"
                >
                  No relationships match the selected filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
