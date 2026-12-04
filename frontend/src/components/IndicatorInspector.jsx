import React from 'react';
import { AlertTriangle, ArrowRight, Calendar, Info, Link2, Shield } from 'lucide-react';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

export default function IndicatorInspector({
  selectedNode,
  selectedEdge,
  relationships = [],
  onPivotSeed,
}) {
  if (!selectedNode && !selectedEdge) {
    return (
      <div className="h-full rounded-xl bg-slate-900/70 border border-slate-800 p-5 flex flex-col items-center justify-center text-center text-slate-400">
        <Info className="w-8 h-8 text-slate-600 mb-2" />
        <p className="text-sm font-medium text-slate-300">
          Select a node or connection
        </p>
        <p className="text-xs text-slate-500 mt-1 max-w-xs">
          Click any indicator or edge in the investigation graph to inspect its
          metadata, confidence score, and supporting evidence.
        </p>
      </div>
    );
  }

  if (selectedEdge) {
    const conf = CONFIDENCE_META[selectedEdge.confidence_level] || CONFIDENCE_META.Low;
    return (
      <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-5 space-y-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Relationship Evidence
            </span>
            <h3 className="text-base font-semibold text-white mt-0.5">
              {formatRelationshipLabel(selectedEdge.relationship_type)}
            </h3>
          </div>
          <span
            className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${conf.badgeClass}`}
          >
            {selectedEdge.confidence_level} ({Math.round(selectedEdge.confidence_score * 100)}%)
          </span>
        </div>

        <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs font-mono text-slate-300 flex items-center gap-2 flex-wrap">
          <span>{selectedEdge.source_value || selectedEdge.source}</span>
          <ArrowRight className="w-3.5 h-3.5 text-sky-400" />
          <span>{selectedEdge.target_value || selectedEdge.target}</span>
        </div>

        <div className="space-y-1.5">
          <div className="text-xs font-medium text-slate-400">
            Supporting Record
          </div>
          <p className="text-sm text-slate-200 leading-relaxed bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
            {selectedEdge.evidence}
          </p>
        </div>

        {selectedEdge.is_weak_context && (
          <div className="rounded-lg bg-amber-500/10 border border-amber-500/30 p-3 text-xs text-amber-200 flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            <span>
              Marked as <strong>weak contextual link</strong>. The Pivot Engine
              does not expand campaign attribution through this edge.
            </span>
          </div>
        )}

        {selectedEdge.observed_at && (
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Calendar className="w-3.5 h-3.5" />
            <span>Observed: {selectedEdge.observed_at}</span>
          </div>
        )}
      </div>
    );
  }

  const meta = INDICATOR_META[selectedNode.type] || INDICATOR_META.domain;
  const conf =
    CONFIDENCE_META[selectedNode.attribution_strength] || CONFIDENCE_META.High;
  const connectedRels = relationships.filter(
    (r) => r.source_id === selectedNode.id || r.target_id === selectedNode.id
  );
  const canPivot = ['domain', 'upi_id', 'phone'].includes(selectedNode.type);

  return (
    <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-5 space-y-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-medium border ${meta.badgeClass}`}
            >
              {meta.label}
            </span>
            {selectedNode.is_seed && (
              <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-sky-500/20 text-sky-300 border border-sky-500/30">
                Seed Indicator
              </span>
            )}
            {selectedNode.is_contextual_only && (
              <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-slate-700/60 text-slate-300 border border-slate-600">
                Context Only
              </span>
            )}
          </div>
          <h3 className="text-base font-semibold text-white mt-2 break-all font-mono">
            {selectedNode.value}
          </h3>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-lg bg-slate-950 border border-slate-800 p-2.5">
          <div className="text-slate-500">Pivot Distance</div>
          <div className="text-slate-200 font-semibold mt-0.5">
            {selectedNode.hop_distance === 0
              ? '0 (Seed)'
              : `${selectedNode.hop_distance} hop(s)`}
          </div>
        </div>
        <div className="rounded-lg bg-slate-950 border border-slate-800 p-2.5">
          <div className="text-slate-500">Attribution</div>
          <div className="mt-0.5">
            <span
              className={`inline-block px-2 py-0.5 rounded text-[11px] font-medium border ${conf.badgeClass}`}
            >
              {selectedNode.attribution_strength}
            </span>
          </div>
        </div>
      </div>

      {selectedNode.first_seen && (
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <Calendar className="w-3.5 h-3.5 text-slate-500" />
          <span>First recorded: {selectedNode.first_seen}</span>
        </div>
      )}

      {selectedNode.metadata && Object.keys(selectedNode.metadata).length > 0 && (
        <div className="space-y-1.5">
          <div className="text-xs font-medium text-slate-400 flex items-center gap-1.5">
            <Shield className="w-3.5 h-3.5" />
            Indicator Metadata
          </div>
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3 space-y-1.5 text-xs">
            {Object.entries(selectedNode.metadata).map(([key, val]) => (
              <div key={key} className="flex justify-between gap-3">
                <span className="text-slate-500 capitalize">
                  {key.replace(/_/g, ' ')}:
                </span>
                <span className="text-slate-200 text-right">{String(val)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-2">
        <div className="text-xs font-medium text-slate-400 flex items-center gap-1.5">
          <Link2 className="w-3.5 h-3.5" />
          Connected Evidence ({connectedRels.length})
        </div>
        <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
          {connectedRels.map((rel) => (
            <div
              key={rel.id}
              className="p-2.5 rounded-lg bg-slate-950/70 border border-slate-800 text-xs space-y-1"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-slate-200">
                  {formatRelationshipLabel(rel.relationship_type)}
                </span>
                <span
                  className={`px-1.5 py-0.5 rounded text-[10px] border ${
                    (CONFIDENCE_META[rel.confidence_level] || CONFIDENCE_META.Low)
                      .badgeClass
                  }`}
                >
                  {rel.confidence_level}
                </span>
              </div>
              <p className="text-slate-400 leading-snug">{rel.evidence}</p>
            </div>
          ))}
        </div>
      </div>

      {canPivot && !selectedNode.is_seed && onPivotSeed && (
        <button
          type="button"
          onClick={() => onPivotSeed(selectedNode)}
          className="w-full py-2 px-3 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 text-xs font-semibold transition-colors"
        >
          Re-pivot from {selectedNode.value}
        </button>
      )}
    </div>
  );
}
