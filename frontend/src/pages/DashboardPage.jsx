import React, { useMemo } from 'react';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Database,
  Eye,
  FileCheck2,
  GitFork,
  Globe,
  Link2,
  Phone,
  ShieldCheck,
  Wallet,
} from 'lucide-react';
import SearchBar from '../components/SearchBar';
import { getWorldOverviewLocal } from '../services/api';
import { INDICATOR_META, formatDatasetDate } from '../utils/indicatorConfig';

export default function DashboardPage({
  health,
  suggestions = [],
  onInvestigate,
  onInspectIndicator,
  isLoading,
  error,
}) {
  const world = useMemo(() => getWorldOverviewLocal(), []);

  const featuredIndicators = useMemo(() => {
    const preferredValues = [
      'echallan-pay-01.example',
      'fast-kyc-01.example',
      'parcel-track-01.example',
      'trafficfine01@upi.example',
      '+91-0000000101',
      'citybookshop.example',
    ];
    const byVal = new Map(world.indicators.map((i) => [i.value.toLowerCase(), i]));
    const picked = preferredValues
      .map((val) => byVal.get(val.toLowerCase()))
      .filter(Boolean);
    return picked.length > 0 ? picked : world.indicators.slice(0, 6);
  }, [world.indicators]);

  const groupedSuggestions = useMemo(() => {
    const pickItems = (typeName) => {
      const fromApi = suggestions.filter((s) => s.type === typeName);
      if (fromApi.length > 0) return fromApi.slice(0, 8);
      return world.indicators
        .filter((i) => i.type === typeName)
        .slice(0, 8);
    };
    return {
      domain: pickItems('domain'),
      upi_id: pickItems('upi_id'),
      phone: pickItems('phone'),
    };
  }, [suggestions, world.indicators]);

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Hero / Search Panel */}
      <section className="rounded-2xl bg-gradient-to-br from-slate-900 via-slate-900 to-sky-950/40 border border-slate-800 p-6 lg:p-8 space-y-5 shadow-xl">
        <div className="max-w-3xl space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-500/10 border border-sky-500/30 text-sky-300 text-xs font-medium">
            <Activity className="w-3.5 h-3.5" />
            Part A Pivot Engine + Part C Automated Case File
          </div>
          <h1 className="text-2xl lg:text-3xl font-bold text-white tracking-tight">
            Uncover Connected Scam Infrastructure From a Single Indicator
          </h1>
          <p className="text-sm text-slate-300 leading-relaxed">
            Enter a suspicious fictional domain, UPI identifier, or phone number
            to trace shared SSL certificates, phishing kits, tracking tags, and
            payment handles while filtering out shared-hosting decoys.
          </p>
        </div>

        <SearchBar onInvestigate={onInvestigate} isLoading={isLoading} />

        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-sm text-rose-200 flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}
      </section>

      {/* Metrics Strip */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Indexed Indicators</span>
            <Database className="w-4 h-4 text-sky-400" />
          </div>
          <div className="text-2xl font-bold text-white">
            {health?.total_indicators ?? '—'}
          </div>
          <div className="text-[11px] text-slate-500">
            Synthetic world dataset loaded
          </div>
        </div>

        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Mapped Relationships</span>
            <GitFork className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-bold text-white">
            {health?.total_relationships ?? '—'}
          </div>
          <div className="text-[11px] text-slate-500">
            Weighted with confidence & evidence
          </div>
        </div>

        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Decoy Protection</span>
            <ShieldCheck className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-bold text-white">4 Types</div>
          <div className="text-[11px] text-slate-500">
            Weak IP/provider links gated
          </div>
        </div>

        <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Case File Export</span>
            <FileCheck2 className="w-4 h-4 text-violet-400" />
          </div>
          <div className="text-2xl font-bold text-white">PDF + JSON</div>
          <div className="text-[11px] text-slate-500">
            Non-technical investigator ready
          </div>
        </div>
      </section>

      {/* Featured Sample Indicators & Details */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">
              Featured Seed Indicators
            </h2>
            <p className="text-xs text-slate-400">
              Preview synthetic indicator metadata, link counts, and observation
              dates from <code className="text-slate-300">world.json</code>.
            </p>
          </div>
          {onInspectIndicator && (
            <button
              type="button"
              onClick={() =>
                onInspectIndicator(featuredIndicators[0]?.id || 'IND-0001')
              }
              className="text-xs font-medium text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
            >
              Browse all {world.indicators.length} indicators
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {featuredIndicators.map((ind) => {
            const meta = INDICATOR_META[ind.type] || INDICATOR_META.domain;
            const isSeedable = ['domain', 'upi_id', 'phone'].includes(ind.type);
            const themeOrContext =
              ind.metadata?.impersonated_theme ||
              ind.metadata?.brand ||
              ind.metadata?.site_category ||
              ind.metadata?.observed_context ||
              ind.metadata?.issuer ||
              (ind.metadata?.psp ? `PSP Handle: ${ind.metadata.psp}` : null) ||
              (ind.metadata?.contact_type
                ? `Channel: ${ind.metadata.contact_type}`
                : null) ||
              'Synthetic indicator';
            const detailNote =
              ind.metadata?.risk_signal ||
              ind.metadata?.note ||
              (ind.metadata?.registrar
                ? `Registrar: ${ind.metadata.registrar}`
                : null) ||
              ind.metadata?.sha256_fingerprint ||
              ind.metadata?.psp_handle ||
              'Traceable dataset record';

            return (
              <div
                key={ind.id}
                className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 flex flex-col justify-between gap-3"
              >
                <div className="space-y-2">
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

                  <div className="font-mono text-sm font-semibold text-white break-all">
                    {ind.value}
                  </div>

                  <div className="text-xs text-slate-300 font-medium">
                    {themeOrContext}
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    {detailNote}
                  </p>
                </div>

                <div className="pt-3 border-t border-slate-800/80 space-y-2.5">
                  <div className="flex items-center justify-between text-[11px] text-slate-400">
                    <span className="inline-flex items-center gap-1">
                      <Link2 className="w-3 h-3 text-sky-400" />
                      {ind.strong_relationship_count} strong /{' '}
                      {ind.relationship_count} total links
                    </span>
                    <span className="font-mono text-slate-500">
                      {formatDatasetDate(ind.first_seen)}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onInspectIndicator?.(ind.id)}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-950 hover:bg-slate-800 border border-slate-700 text-xs text-slate-200 font-medium transition-colors"
                    >
                      <Eye className="w-3.5 h-3.5 text-sky-400" />
                      Details
                    </button>
                    {isSeedable && (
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
                        className="flex-1 inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/30 text-xs text-sky-300 font-semibold transition-colors"
                      >
                        Pivot →
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Quick Seed Directory */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-white">
              Seed Indicator Directory
            </h2>
            <p className="text-xs text-slate-400">
              Inspect details or launch a pivot investigation from any seed.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {[
            {
              key: 'domain',
              title: 'Suspicious & Legitimate Domains',
              icon: Globe,
              items: groupedSuggestions.domain,
            },
            {
              key: 'upi_id',
              title: 'Synthetic UPI Identifiers',
              icon: Wallet,
              items: groupedSuggestions.upi_id,
            },
            {
              key: 'phone',
              title: 'Fictional Contact Numbers',
              icon: Phone,
              items: groupedSuggestions.phone,
            },
          ].map((group) => {
            const Icon = group.icon;
            const meta = INDICATOR_META[group.key];
            return (
              <div
                key={group.key}
                className="rounded-xl bg-slate-900/70 border border-slate-800 p-4 space-y-3"
              >
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                  <Icon className="w-4 h-4 text-sky-400" />
                  <span>{group.title}</span>
                </div>

                <div className="space-y-1.5">
                  {group.items.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-950/80 border border-slate-800/90"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-mono text-slate-200 truncate">
                          {item.value}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {formatDatasetDate(item.first_seen)}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => onInspectIndicator?.(item.id)}
                          className="px-2 py-1 rounded text-[10px] bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-700"
                        >
                          Details
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            onInvestigate({
                              indicator: item.value,
                              indicator_type: item.type,
                              max_depth: 4,
                              include_weak_context: true,
                            })
                          }
                          className={`px-2 py-1 rounded text-[10px] border ${meta.badgeClass}`}
                        >
                          Pivot
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Workflow Overview */}
      <section className="rounded-xl bg-slate-900/50 border border-slate-800 p-5">
        <h3 className="text-sm font-semibold text-slate-200 mb-3">
          Platform Investigation Pipeline
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          {[
            {
              step: '01. Seed Lookup',
              desc: 'Validates domain, UPI ID, or phone strictly as untrusted string data.',
            },
            {
              step: '02. Confidence Pivot',
              desc: 'Traverses strong matches (certs, kits, tracking, UPIs) without expanding weak IPs.',
            },
            {
              step: '03. Visual Graph',
              desc: 'Inspect nodes, hop distances, and record-backed relationship evidence.',
            },
            {
              step: '04. Case File Export',
              desc: 'Generates plain-language summary, timeline, actions, PDF, and JSON.',
            },
          ].map((item, idx) => (
            <div
              key={item.step}
              className="rounded-lg bg-slate-950/70 border border-slate-800 p-3.5 flex flex-col justify-between gap-2"
            >
              <div>
                <div className="text-sky-400 font-semibold flex items-center justify-between">
                  <span>{item.step}</span>
                  {idx < 3 && (
                    <ArrowRight className="w-3.5 h-3.5 text-slate-600 hidden md:inline" />
                  )}
                </div>
                <p className="text-slate-400 mt-1.5 leading-relaxed">
                  {item.desc}
                </p>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
