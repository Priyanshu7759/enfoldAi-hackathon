import React from 'react';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Database,
  FileCheck2,
  GitFork,
  Globe,
  Phone,
  ShieldCheck,
  Wallet,
} from 'lucide-react';
import SearchBar from '../components/SearchBar';
import { INDICATOR_META } from '../utils/indicatorConfig';

export default function DashboardPage({
  health,
  suggestions = [],
  onInvestigate,
  isLoading,
  error,
}) {
  const groupedSuggestions = {
    domain: suggestions.filter((s) => s.type === 'domain'),
    upi_id: suggestions.filter((s) => s.type === 'upi_id'),
    phone: suggestions.filter((s) => s.type === 'phone'),
  };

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
            Fictional sample world loaded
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
          <div className="text-2xl font-bold text-white">3 Types</div>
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

      {/* Quick Seed Directory */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-white">
              Available Sample Seed Indicators
            </h2>
            <p className="text-xs text-slate-400">
              Click any supported seed indicator to launch a pivot investigation.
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
                    <button
                      key={item.id}
                      type="button"
                      onClick={() =>
                        onInvestigate({
                          indicator: item.value,
                          indicator_type: item.type,
                          max_depth: 4,
                          include_weak_context: true,
                        })
                      }
                      className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-950/80 hover:bg-slate-800 border border-slate-800/90 text-left transition-colors group"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-mono text-slate-200 truncate group-hover:text-sky-300">
                          {item.value}
                        </div>
                        {item.first_seen && (
                          <div className="text-[11px] text-slate-500">
                            First seen {item.first_seen}
                          </div>
                        )}
                      </div>
                      <span
                        className={`shrink-0 px-1.5 py-0.5 rounded text-[10px] border ${meta.badgeClass}`}
                      >
                        Pivot
                      </span>
                    </button>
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
