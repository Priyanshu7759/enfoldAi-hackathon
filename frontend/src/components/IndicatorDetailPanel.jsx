import React from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  ExternalLink,
  GitBranch,
  Link2,
  Shield,
  Tag,
} from 'lucide-react';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatDatasetDate,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

const SEED_TYPES = new Set(['domain', 'upi_id', 'phone']);

export default function IndicatorDetailPanel({
  details,
  onSelectIndicator,
  onInvestigate,
}) {
  if (!details || !details.indicator) {
    return (
      <div className="rounded-2xl bg-slate-900/70 border border-slate-800 p-8 text-center flex flex-col items-center justify-center min-h-[420px]">
        <Tag className="w-9 h-9 text-slate-600 mb-3" />
        <h3 className="text-sm font-semibold text-slate-200">
          Select a Sample Indicator
        </h3>
        <p className="text-xs text-slate-400 mt-1.5 max-w-xs leading-relaxed">
          Choose any domain, UPI ID, phone number, SSL certificate, phishing
          kit, tracking code, or hosting IP to inspect its synthetic metadata
          and evidence-backed relationships.
        </p>
      </div>
    );
  }

  const { indicator, connections, strong_count, weak_count } = details;
  const meta = INDICATOR_META[indicator.type] || INDICATOR_META.domain;
  const isSeedable = SEED_TYPES.has(indicator.type);
  const metadataEntries = Object.entries(indicator.metadata || {});

  const connectedSeeds = connections
    .map((c) => c.peer)
    .filter((p) => p && SEED_TYPES.has(p.type))
    .filter(
      (peer, idx, arr) => arr.findIndex((x) => x.id === peer.id) === idx
    );

  return (
    <div className="rounded-2xl bg-slate-900/80 border border-slate-800 p-5 space-y-5">
      {/* Header */}
      <div className="space-y-3 border-b border-slate-800 pb-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2 py-0.5 rounded bg-slate-950 border border-slate-700 font-mono text-[11px] text-slate-300">
              {indicator.id}
            </span>
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-medium border ${meta.badgeClass}`}
            >
              {meta.label}
            </span>
            {isSeedable ? (
              <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-sky-500/15 text-sky-300 border border-sky-500/30">
                Supported Seed
              </span>
            ) : (
              <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-slate-800 text-slate-400 border border-slate-700">
                Pivot Artifact
              </span>
            )}
          </div>
        </div>

        <div>
          <h2 className="text-lg font-bold font-mono text-white break-all">
            {indicator.value}
          </h2>
          {indicator.label && indicator.label !== indicator.value && (
            <p className="text-xs text-slate-400 mt-0.5">{indicator.label}</p>
          )}
        </div>

        {/* Action CTA */}
        {isSeedable ? (
          <button
            type="button"
            onClick={() =>
              onInvestigate?.({
                indicator: indicator.value,
                indicator_type: indicator.type,
                max_depth: 4,
                include_weak_context: true,
              })
            }
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-xs transition-colors"
          >
            <GitBranch className="w-4 h-4" />
            Run Pivot Investigation from This Seed
          </button>
        ) : (
          connectedSeeds.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-[11px] text-slate-400">
                Pivot via connected seed indicator:
              </div>
              <div className="flex flex-wrap gap-1.5">
                {connectedSeeds.slice(0, 3).map((seedPeer) => (
                  <button
                    key={seedPeer.id}
                    type="button"
                    onClick={() =>
                      onInvestigate?.({
                        indicator: seedPeer.value,
                        indicator_type: seedPeer.type,
                        max_depth: 4,
                        include_weak_context: true,
                      })
                    }
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 text-[11px] font-mono transition-colors"
                  >
                    <ExternalLink className="w-3 h-3" />
                    {seedPeer.value}
                  </button>
                ))}
              </div>
            </div>
          )
        )}
      </div>

      {/* Observation Dates & Connection Summary */}
      <div className="grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-xl bg-slate-950 border border-slate-800 p-3 space-y-1">
          <div className="text-slate-500 flex items-center gap-1.5">
            <Calendar className="w-3.5 h-3.5" />
            First Seen
          </div>
          <div className="font-mono text-slate-200">
            {formatDatasetDate(indicator.first_seen)}
          </div>
        </div>
        <div className="rounded-xl bg-slate-950 border border-slate-800 p-3 space-y-1">
          <div className="text-slate-500 flex items-center gap-1.5">
            <Link2 className="w-3.5 h-3.5" />
            Relationships
          </div>
          <div className="text-slate-200 font-semibold">
            <span className="text-emerald-400">{strong_count} strong</span>
            <span className="text-slate-600 mx-1.5">/</span>
            <span className="text-amber-400">{weak_count} weak</span>
          </div>
        </div>
      </div>

      {indicator.last_seen && (
        <div className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs flex items-center justify-between">
          <span className="text-slate-500">Last Seen in Dataset</span>
          <span className="font-mono text-slate-200">{indicator.last_seen}</span>
        </div>
      )}

      {/* Metadata Attributes */}
      <div className="space-y-2">
        <div className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
          <Shield className="w-3.5 h-3.5 text-sky-400" />
          Indicator Metadata
        </div>
        {metadataEntries.length > 0 ? (
          <div className="rounded-xl bg-slate-950 border border-slate-800 divide-y divide-slate-800/80 text-xs">
            {metadataEntries.map(([key, val]) => (
              <div
                key={key}
                className="px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1"
              >
                <span className="text-slate-500 capitalize">
                  {key.replace(/_/g, ' ')}
                </span>
                <span className="text-slate-200 font-medium sm:text-right break-words">
                  {String(val)}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3 text-xs text-slate-500">
            No extra metadata fields recorded for this indicator.
          </div>
        )}
      </div>

      {/* Connected Relationships & Evidence */}
      <div className="space-y-2.5">
        <div className="text-xs font-semibold text-slate-300 flex items-center justify-between">
          <span>Connected Relationships ({connections.length})</span>
          <span className="text-[11px] font-normal text-slate-500">
            Click peer to inspect
          </span>
        </div>

        <div className="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
          {connections.map(({ relationship, direction, peer }) => {
            const conf =
              CONFIDENCE_META[relationship.confidence_level] ||
              CONFIDENCE_META.Low;
            const peerMeta =
              INDICATOR_META[peer.type] || INDICATOR_META.domain;

            return (
              <div
                key={relationship.id}
                className="rounded-xl bg-slate-950/90 border border-slate-800 p-3.5 space-y-2 text-xs"
              >
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="font-mono text-[11px] text-slate-500">
                    {relationship.id} •{' '}
                    {formatRelationshipLabel(relationship.relationship_type)}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {relationship.is_weak_context && (
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30 text-[10px]">
                        <AlertTriangle className="w-3 h-3" />
                        Weak Context
                      </span>
                    )}
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-medium border ${conf.badgeClass}`}
                    >
                      {relationship.confidence_level} (
                      {Math.round(relationship.confidence_score * 100)}%)
                    </span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => onSelectIndicator?.(peer.id)}
                  className="w-full flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800 text-left transition-colors group"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {direction === 'outgoing' ? (
                      <ArrowRight className="w-3.5 h-3.5 text-sky-400 shrink-0" />
                    ) : (
                      <ArrowLeft className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                    )}
                    <span
                      className={`px-1.5 py-0.5 rounded text-[10px] border shrink-0 ${peerMeta.badgeClass}`}
                    >
                      {peerMeta.shortLabel}
                    </span>
                    <span className="font-mono text-slate-200 truncate group-hover:text-sky-300">
                      {peer.value}
                    </span>
                  </div>
                  <span className="text-[10px] text-slate-500 shrink-0">
                    Inspect →
                  </span>
                </button>

                <p className="text-slate-300 leading-relaxed">
                  {relationship.evidence}
                </p>

                <div className="text-[11px] text-slate-500">
                  Observed: {formatDatasetDate(relationship.observed_at)}
                </div>
              </div>
            );
          })}

          {connections.length === 0 && (
            <div className="rounded-xl bg-slate-950 border border-slate-800 p-4 text-xs text-slate-500 text-center">
              No relationships recorded for this indicator.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
