import React, { useMemo, useState } from 'react';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

export default function EvidenceTable({
  indicators = [],
  relationships = [],
  onSelectIndicator,
}) {
  const [filterMode, setFilterMode] = useState('all');

  const rows = useMemo(() => {
    const indMap = new Map(indicators.map((i) => [i.id, i]));
    return relationships
      .filter((rel) => {
        if (filterMode === 'strong') return !rel.is_weak_context;
        if (filterMode === 'weak') return rel.is_weak_context;
        return true;
      })
      .map((rel) => ({
        rel,
        source: indMap.get(rel.source_id),
        target: indMap.get(rel.target_id),
      }));
  }, [indicators, relationships, filterMode]);

  return (
    <div className="rounded-xl bg-slate-900/70 border border-slate-800 overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">
            Relationship & Evidence Ledger
          </h3>
          <p className="text-xs text-slate-400">
            Every connection is backed by a traceable synthetic dataset record.
          </p>
        </div>

        <div className="flex items-center gap-1.5 text-xs">
          {[
            { id: 'all', label: `All (${relationships.length})` },
            {
              id: 'strong',
              label: `Strong (${relationships.filter((r) => !r.is_weak_context).length})`,
            },
            {
              id: 'weak',
              label: `Weak Context (${relationships.filter((r) => r.is_weak_context).length})`,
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
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/70 text-slate-400 border-b border-slate-800">
            <tr>
              <th className="px-4 py-2.5 font-medium">Source Indicator</th>
              <th className="px-4 py-2.5 font-medium">Relationship</th>
              <th className="px-4 py-2.5 font-medium">Target Indicator</th>
              <th className="px-4 py-2.5 font-medium">Confidence</th>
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

              return (
                <tr
                  key={rel.id}
                  className="hover:bg-slate-800/40 transition-colors"
                >
                  <td className="px-4 py-3 font-mono text-slate-200 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => source && onSelectIndicator?.(source)}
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
                  <td className="px-4 py-3 text-slate-300 whitespace-nowrap">
                    {formatRelationshipLabel(rel.relationship_type)}
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => target && onSelectIndicator?.(target)}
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
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${conf.badgeClass}`}
                    >
                      {rel.confidence_level}
                    </span>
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
                  colSpan={5}
                  className="px-4 py-6 text-center text-slate-500"
                >
                  No relationships match the selected filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
