import React, { useMemo, useState } from 'react';
import {
  AlertCircle,
  Clock,
  FileText,
  GitBranch,
  Layers,
  Network,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import DiscoveredIndicatorsList from '../components/DiscoveredIndicatorsList';
import EvidenceTable from '../components/EvidenceTable';
import IndicatorInspector from '../components/IndicatorInspector';
import InvestigationGraph from '../components/InvestigationGraph';
import SearchBar from '../components/SearchBar';
import {
  CONFIDENCE_META,
  INDICATOR_META,
  formatRelationshipLabel,
} from '../utils/indicatorConfig';

export default function InvestigationPage({
  investigation,
  onInvestigate,
  onGenerateCaseFile,
  isLoading,
  error,
}) {
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [activeTab, setActiveTab] = useState('indicators');

  const confidenceCounts = useMemo(() => {
    const counts = { High: 0, Medium: 0, Low: 0, 'Very Low': 0 };
    for (const rel of investigation?.relationships || []) {
      counts[rel.confidence_level] = (counts[rel.confidence_level] || 0) + 1;
    }
    return counts;
  }, [investigation]);

  const relationshipTypeCounts = useMemo(() => {
    const counts = {};
    for (const rel of investigation?.relationships || []) {
      counts[rel.relationship_type] = (counts[rel.relationship_type] || 0) + 1;
    }
    return counts;
  }, [investigation]);

  if (!investigation) {
    return (
      <div className="max-w-3xl mx-auto rounded-2xl bg-slate-900/70 border border-slate-800 p-8 text-center space-y-4">
        <GitBranch className="w-10 h-10 text-sky-400 mx-auto" />
        <h2 className="text-lg font-semibold text-white">
          No Active Investigation Yet
        </h2>
        <p className="text-sm text-slate-400">
          Run an investigation from the hub or enter a suspicious seed indicator
          below to explore its connected infrastructure graph.
        </p>
        <SearchBar onInvestigate={onInvestigate} isLoading={isLoading} compact />
        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-xs text-rose-200 flex items-center justify-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>
    );
  }

  const {
    investigation_id,
    elapsed_ms,
    seed_indicator,
    summary_stats,
    discovered_indicators,
    relationships,
    graph,
    connection_chains,
  } = investigation;

  const seedMeta =
    INDICATOR_META[seed_indicator.type] || INDICATOR_META.domain;

  const handleSelectNode = (node) => {
    setSelectedEdge(null);
    setSelectedNode(node);
  };

  const handleSelectEdge = (edge) => {
    setSelectedNode(null);
    setSelectedEdge(edge);
  };

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      {/* Top Action & Search Bar */}
      <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-mono text-slate-400">
                {investigation_id}
              </span>
              <span
                className={`px-2 py-0.5 rounded text-[11px] font-medium border ${seedMeta.badgeClass}`}
              >
                {seedMeta.label}
              </span>
              <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                <Clock className="w-3.5 h-3.5" />
                {elapsed_ms} ms
              </span>
            </div>
            <h1 className="text-xl font-bold text-white font-mono">
              {seed_indicator.value}
            </h1>
          </div>

          <button
            type="button"
            onClick={() => onGenerateCaseFile(investigation)}
            disabled={isLoading}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm transition-colors"
          >
            <FileText className="w-4 h-4" />
            Generate Case File
          </button>
        </div>

        <SearchBar
          onInvestigate={onInvestigate}
          isLoading={isLoading}
          initialValue={seed_indicator.value}
          compact
        />

        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-2.5 text-xs text-rose-200 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {investigation.warnings && investigation.warnings.length > 0 && (
          <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 px-4 py-2.5 text-xs text-amber-200 space-y-1">
            <div className="font-semibold text-amber-300 flex items-center gap-1.5">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
              Pivot Boundary & Decoy Safeguards
            </div>
            <ul className="list-disc pl-4 space-y-0.5 text-amber-100/90">
              {investigation.warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
          <div className="text-xs text-slate-400">Discovered Indicators</div>
          <div className="text-xl font-bold text-white mt-0.5">
            {summary_stats.total_indicators}
          </div>
        </div>
        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
          <div className="text-xs text-slate-400">Relationships Found</div>
          <div className="text-xl font-bold text-white mt-0.5">
            {summary_stats.total_relationships}
          </div>
        </div>
        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
          <div className="text-xs text-slate-400">Strong Technical Links</div>
          <div className="text-xl font-bold text-emerald-400 mt-0.5">
            {summary_stats.strong_connections}
          </div>
        </div>
        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
          <div className="text-xs text-slate-400">Weak Context Links</div>
          <div className="text-xl font-bold text-amber-400 mt-0.5">
            {summary_stats.weak_connections}
          </div>
        </div>
      </div>

      {/* Category & Confidence / Relationship Breakdown */}
      <div className="rounded-xl bg-slate-900/50 border border-slate-800 p-3.5 space-y-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-400 flex items-center gap-1.5 mr-1">
            <Layers className="w-3.5 h-3.5" />
            Indicator Types:
          </span>
          {Object.entries(summary_stats.category_counts).map(([cat, count]) => {
            const meta = INDICATOR_META[cat] || INDICATOR_META.domain;
            return (
              <span
                key={cat}
                className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${meta.badgeClass}`}
              >
                {meta.label}: {count}
              </span>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800/80">
          <span className="text-xs text-slate-400 flex items-center gap-1.5 mr-1">
            <Network className="w-3.5 h-3.5" />
            Confidence & Relations:
          </span>
          {Object.entries(confidenceCounts).map(([level, count]) => {
            if (count === 0) return null;
            const conf = CONFIDENCE_META[level] || CONFIDENCE_META.Low;
            return (
              <span
                key={level}
                className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${conf.badgeClass}`}
              >
                {level}: {count}
              </span>
            );
          })}
          <span className="text-slate-700 hidden sm:inline">|</span>
          {Object.entries(relationshipTypeCounts).map(([relType, count]) => (
            <span
              key={relType}
              className="px-2 py-0.5 rounded bg-slate-950 border border-slate-800 text-[11px] text-slate-300"
            >
              {formatRelationshipLabel(relType)} ({count})
            </span>
          ))}
        </div>
      </div>

      {/* Interactive Graph + Inspector Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8">
          <InvestigationGraph
            graph={graph}
            relationships={relationships}
            selectedNodeId={selectedNode?.id || null}
            selectedEdgeId={selectedEdge?.id || null}
            onSelectNode={handleSelectNode}
            onSelectEdge={handleSelectEdge}
          />
        </div>
        <div className="lg:col-span-4">
          <IndicatorInspector
            selectedNode={selectedNode}
            selectedEdge={selectedEdge}
            relationships={relationships}
            onPivotSeed={(node) =>
              onInvestigate({
                indicator: node.value,
                indicator_type: node.type,
                max_depth: 4,
                include_weak_context: true,
              })
            }
          />
        </div>
      </div>

      {/* Discovered Indicators, Relationships & Confidence, Explainable Chains */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-800 pb-2">
          <button
            type="button"
            onClick={() => setActiveTab('indicators')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              activeTab === 'indicators'
                ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Discovered Indicators ({discovered_indicators.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('evidence')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              activeTab === 'evidence'
                ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Relationships & Confidence ({relationships.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('chains')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors inline-flex items-center gap-1.5 ${
              activeTab === 'chains'
                ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Sparkles className="w-3.5 h-3.5" />
            Explainable Chains ({connection_chains.length})
          </button>
        </div>

        {activeTab === 'indicators' && (
          <DiscoveredIndicatorsList
            indicators={discovered_indicators}
            selectedNodeId={selectedNode?.id || null}
            onSelectIndicator={(ind) =>
              handleSelectNode({
                ...ind,
                is_seed: ind.id === seed_indicator.id,
              })
            }
          />
        )}

        {activeTab === 'evidence' && (
          <EvidenceTable
            indicators={discovered_indicators}
            relationships={relationships}
            onSelectIndicator={(ind) =>
              handleSelectNode({
                ...ind,
                is_seed: ind.id === seed_indicator.id,
              })
            }
            onSelectEdge={(rel) => handleSelectEdge(rel)}
          />
        )}

        {activeTab === 'chains' && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {connection_chains.map((chain) => {
              const conf =
                CONFIDENCE_META[chain.confidence_level] || CONFIDENCE_META.High;
              return (
                <div
                  key={chain.chain_id}
                  className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono text-slate-400">
                      {chain.chain_id}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${conf.badgeClass}`}
                    >
                      {chain.confidence_level}
                    </span>
                  </div>
                  <div className="text-sm font-medium text-slate-100">
                    {chain.summary}
                  </div>
                  <ul className="space-y-1 text-xs text-slate-400 list-disc pl-4">
                    {chain.steps.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ul>
                </div>
              );
            })}
            {connection_chains.length === 0 && (
              <div className="col-span-2 rounded-xl bg-slate-900/60 border border-slate-800 p-6 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
                <ShieldAlert className="w-5 h-5 text-slate-500" />
                No high-confidence multi-step chains available for this seed.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
