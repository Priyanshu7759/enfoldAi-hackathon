import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUp,
  Calendar,
  CheckCircle2,
  Code2,
  Download,
  FileJson,
  FileText,
  GitBranch,
  Printer,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import InvestigationGraph from '../components/InvestigationGraph';
import {
  downloadCaseFileJson,
  downloadCaseFilePdf,
} from '../services/api';
import { CONFIDENCE_META, INDICATOR_META } from '../utils/indicatorConfig';

const REPORT_SECTIONS = [
  { id: 'sec-a', label: 'A. Summary' },
  { id: 'sec-b', label: 'B. Overview' },
  { id: 'sec-c', label: 'C. Evidence' },
  { id: 'sec-d', label: 'D. Relationships' },
  { id: 'sec-e', label: 'E. Graph' },
  { id: 'sec-f', label: 'F. Timeline' },
  { id: 'sec-g', label: 'G. Actions' },
  { id: 'sec-h', label: 'H. Limitations' },
];

const QUICK_CASE_SEEDS = [
  { label: 'Campaign A (E-Challan)', value: 'echallan-pay-01.example', type: 'domain' },
  { label: 'Campaign B (Bank KYC)', value: 'fast-kyc-01.example', type: 'domain' },
  { label: 'Campaign C (Courier)', value: 'parcel-track-01.example', type: 'domain' },
  { label: 'Campaign A (UPI Handle)', value: 'trafficfine01@upi.example', type: 'upi_id' },
];

export default function CaseFilePage({
  caseFile,
  investigation,
  onGenerateCaseFile,
  onQuickGenerateFromSeed,
  onBackToGraph,
  onStartNewSearch,
  isLoading = false,
}) {
  const [exportNotice, setExportNotice] = useState('');
  const [evidenceFilter, setEvidenceFilter] = useState('all');
  const [showRawJson, setShowRawJson] = useState(false);

  const filteredEvidence = useMemo(() => {
    const rows = caseFile?.evidence_table || [];
    if (evidenceFilter === 'strong') return rows.filter((r) => !r.is_weak_context);
    if (evidenceFilter === 'weak') return rows.filter((r) => r.is_weak_context);
    return rows;
  }, [caseFile, evidenceFilter]);

  const jumpToSection = (sectionId) => {
    const el = document.getElementById(sectionId);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  if (!caseFile) {
    return (
      <div className="max-w-3xl mx-auto rounded-2xl bg-slate-900/70 border border-slate-800 p-8 text-center space-y-5">
        <FileText className="w-11 h-11 text-emerald-400 mx-auto" />
        <div className="space-y-1.5">
          <h2 className="text-xl font-semibold text-white">
            Automated Investigation Case File
          </h2>
          <p className="text-sm text-slate-400 max-w-xl mx-auto leading-relaxed">
            {investigation
              ? `Investigation ${investigation.investigation_id} for ${investigation.seed_indicator.value} is ready. Generate a structured PDF & JSON case file for non-technical investigators.`
              : 'Generate an evidence-backed case file from an active investigation, or pick a sample seed below to preview a full report immediately.'}
          </p>
        </div>

        {investigation ? (
          <div className="flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => onGenerateCaseFile(investigation)}
              disabled={isLoading}
              className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm transition-colors"
            >
              {isLoading ? 'Generating Case File...' : 'Generate Case File Now'}
            </button>
            {onBackToGraph && (
              <button
                type="button"
                onClick={onBackToGraph}
                className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium transition-colors"
              >
                Return to Pivot Graph
              </button>
            )}
          </div>
        ) : (
          <div className="pt-2 space-y-2.5">
            <div className="text-xs text-slate-500">
              Quick-generate a sample case file:
            </div>
            <div className="flex flex-wrap items-center justify-center gap-2">
              {QUICK_CASE_SEEDS.map((seed) => (
                <button
                  key={seed.value}
                  type="button"
                  disabled={isLoading}
                  onClick={() => onQuickGenerateFromSeed?.(seed)}
                  className="px-3 py-2 rounded-xl bg-slate-950 hover:bg-slate-800 border border-slate-800 text-xs text-slate-200 transition-colors"
                >
                  <span className="text-emerald-400 font-semibold mr-1.5">
                    {seed.label}:
                  </span>
                  <span className="font-mono text-sky-300">{seed.value}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  const {
    overview,
    executive_summary,
    evidence_table,
    relationship_analysis,
    graph_snapshot,
    timeline,
    recommended_actions,
    limitations_and_confidence,
  } = caseFile;

  const handleJsonExport = async () => {
    const res = await downloadCaseFileJson(caseFile);
    setExportNotice(
      `Downloaded ${res.filename} (${
        res.exportedVia === 'backend_json' ? 'FastAPI JSON export' : 'client JSON package'
      }).`
    );
  };

  const handlePdfExport = async () => {
    const res = await downloadCaseFilePdf(caseFile);
    setExportNotice(
      `Downloaded ${res.filename} (${
        res.exportedVia === 'backend_pdf' ? 'FastAPI PDF export' : 'generated PDF document'
      }).`
    );
  };

  const strongCount = evidence_table.filter((r) => !r.is_weak_context).length;
  const weakCount = evidence_table.filter((r) => r.is_weak_context).length;

  return (
    <div id="case-top" className="max-w-5xl mx-auto space-y-5">
      {/* Top Action & Export Toolbar */}
      <div className="no-print rounded-2xl bg-slate-900/90 border border-slate-800 p-4 lg:p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap text-xs">
              <span className="px-2 py-0.5 rounded bg-slate-950 border border-slate-700 font-mono text-sky-300">
                {overview.case_id}
              </span>
              <span className="text-slate-400">
                Generated {new Date(overview.generated_at).toLocaleString()}
              </span>
            </div>
            <h1 className="text-xl font-bold text-white">
              Investigation Case File:{' '}
              <span className="font-mono text-sky-300">
                {overview.seed_indicator}
              </span>
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handlePdfExport}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold transition-colors shadow"
            >
              <Download className="w-4 h-4" />
              Download PDF
            </button>
            <button
              type="button"
              onClick={handleJsonExport}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 text-xs font-semibold transition-colors"
            >
              <FileJson className="w-4 h-4" />
              Download JSON
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-colors"
              title="Open browser print dialog"
            >
              <Printer className="w-3.5 h-3.5" />
              Print
            </button>
            <button
              type="button"
              onClick={() => setShowRawJson((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-medium transition-colors ${
                showRawJson
                  ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                  : 'bg-slate-950 text-slate-300 border-slate-700 hover:bg-slate-800'
              }`}
            >
              <Code2 className="w-3.5 h-3.5" />
              {showRawJson ? 'Hide JSON' : 'Preview JSON'}
            </button>
          </div>
        </div>

        {/* Sub-navigation & Section Jump Bar */}
        <div className="pt-3 border-t border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1">
            {REPORT_SECTIONS.map((sec) => (
              <button
                key={sec.id}
                type="button"
                onClick={() => jumpToSection(sec.id)}
                className="px-2.5 py-1 rounded-lg bg-slate-950 hover:bg-slate-800 border border-slate-800 text-[11px] text-slate-300 hover:text-sky-300 transition-colors"
              >
                {sec.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 text-xs">
            {onBackToGraph && (
              <button
                type="button"
                onClick={onBackToGraph}
                className="inline-flex items-center gap-1 text-slate-300 hover:text-white px-2 py-1 rounded-md hover:bg-slate-800"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                Pivot Graph
              </button>
            )}
            {onStartNewSearch && (
              <button
                type="button"
                onClick={onStartNewSearch}
                className="inline-flex items-center gap-1 text-sky-400 hover:text-sky-300 px-2 py-1 rounded-md hover:bg-slate-800"
              >
                <GitBranch className="w-3.5 h-3.5" />
                New Investigation
              </button>
            )}
          </div>
        </div>
      </div>

      {exportNotice && (
        <div className="no-print rounded-xl bg-emerald-500/10 border border-emerald-500/30 px-4 py-2.5 text-xs text-emerald-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          <span>{exportNotice}</span>
        </div>
      )}

      {showRawJson && (
        <div className="no-print rounded-xl bg-slate-950 border border-slate-800 p-4 space-y-2">
          <div className="text-xs font-semibold text-sky-300">
            Structured JSON Evidence Package Preview ({overview.case_id}.json)
          </div>
          <pre className="text-[11px] font-mono text-slate-300 overflow-x-auto max-h-80 p-3 rounded-lg bg-slate-900 border border-slate-800">
            {JSON.stringify(caseFile, null, 2)}
          </pre>
        </div>
      )}

      {/* Synthetic Guardrail Banner */}
      <div className="rounded-xl bg-slate-900/50 border border-slate-800 px-4 py-3 text-xs text-slate-300 flex items-center gap-2.5">
        <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
        <span>
          <strong>Synthetic Investigation Notice:</strong> Generated strictly
          from fictional dataset records. Maps technical infrastructure only and
          never identifies individuals.
        </span>
      </div>

      {/* A. Executive Summary */}
      <section
        id="sec-a"
        className="scroll-mt-4 rounded-2xl bg-gradient-to-br from-slate-900 via-slate-900 to-sky-950/30 border border-slate-800 p-6 space-y-3"
      >
        <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
          A. Executive Summary (Plain-Language Briefing)
        </h2>
        <p className="text-sm lg:text-base text-slate-100 leading-relaxed">
          {executive_summary}
        </p>
        <div className="flex flex-wrap gap-3 pt-2 text-xs">
          <span className="px-3 py-1 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
            {strongCount} Strong Technical Connections
          </span>
          <span className="px-3 py-1 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
            {weakCount} Weak Contextual Links (Excluded from Attribution)
          </span>
          <span className="px-3 py-1 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/30">
            {recommended_actions.length} Recommended Action(s)
          </span>
        </div>
      </section>

      {/* B. Investigation Overview */}
      <section
        id="sec-b"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-4"
      >
        <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
          B. Investigation Overview
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5">
            <div className="text-slate-500">Case ID</div>
            <div className="text-slate-100 font-mono font-semibold mt-0.5">
              {overview.case_id}
            </div>
          </div>
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5">
            <div className="text-slate-500">Seed Indicator</div>
            <div className="text-slate-100 font-mono font-semibold mt-0.5 break-all">
              {overview.seed_indicator}
            </div>
          </div>
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5">
            <div className="text-slate-500">Seed Category</div>
            <div className="text-slate-100 font-semibold mt-0.5">
              {(INDICATOR_META[overview.seed_category] || INDICATOR_META.domain).label}
            </div>
          </div>
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5">
            <div className="text-slate-500">Discovered Indicators</div>
            <div className="text-lg text-white font-bold mt-0.5">
              {overview.total_discovered_indicators}
            </div>
          </div>
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5">
            <div className="text-slate-500">Discovered Relationships</div>
            <div className="text-lg text-white font-bold mt-0.5">
              {overview.total_discovered_relationships}
            </div>
          </div>
          <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5">
            <div className="text-slate-500">Infrastructure Categories</div>
            <div className="flex flex-wrap gap-1 mt-1">
              {overview.infrastructure_categories.map((cat) => {
                const meta = INDICATOR_META[cat] || INDICATOR_META.domain;
                return (
                  <span
                    key={cat}
                    className={`px-1.5 py-0.5 rounded text-[10px] border ${meta.badgeClass}`}
                  >
                    {meta.label}
                  </span>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* C. Evidence & Indicator Table */}
      <section
        id="sec-c"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
              C. Evidence and Indicator Table
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Traceable findings distinguishing strong technical matches from
              weak shared-hosting overlap.
            </p>
          </div>
          <div className="no-print flex items-center gap-1.5 text-xs">
            {[
              { id: 'all', label: `All (${evidence_table.length})` },
              { id: 'strong', label: `Strong (${strongCount})` },
              { id: 'weak', label: `Weak Context (${weakCount})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setEvidenceFilter(tab.id)}
                className={`px-2.5 py-1 rounded-md border ${
                  evidenceFilter === tab.id
                    ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
                    : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-3.5 py-2.5">Indicators Linked</th>
                <th className="px-3.5 py-2.5">Relationship</th>
                <th className="px-3.5 py-2.5">Confidence</th>
                <th className="px-3.5 py-2.5">Classification</th>
                <th className="px-3.5 py-2.5">Supporting Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {filteredEvidence.map((row, idx) => {
                const conf =
                  CONFIDENCE_META[row.confidence_level] || CONFIDENCE_META.Low;
                return (
                  <tr key={`${row.indicator_id}-${idx}`}>
                    <td className="px-3.5 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                      {row.indicator_value}
                    </td>
                    <td className="px-3.5 py-2.5 text-slate-300 capitalize whitespace-nowrap">
                      {row.relationship_summary}
                    </td>
                    <td className="px-3.5 py-2.5 whitespace-nowrap">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] border ${conf.badgeClass}`}
                      >
                        {row.confidence_level}
                      </span>
                    </td>
                    <td className="px-3.5 py-2.5 whitespace-nowrap">
                      {row.is_weak_context ? (
                        <span className="text-amber-300">Weak Context</span>
                      ) : (
                        <span className="text-emerald-300">
                          Technical Match
                        </span>
                      )}
                    </td>
                    <td className="px-3.5 py-2.5 text-slate-300">
                      {row.supporting_evidence}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* D. Infrastructure Relationship Analysis */}
      <section
        id="sec-d"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-3"
      >
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
            D. Infrastructure Relationship Analysis
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Plain-language breakdown explaining how the seed connects to other
            discovered indicators.
          </p>
        </div>
        <ol className="space-y-2 text-xs text-slate-200">
          {relationship_analysis.map((item, idx) => (
            <li
              key={idx}
              className="flex items-start gap-3 rounded-xl bg-slate-950/75 border border-slate-800 px-4 py-3"
            >
              <span className="h-5 w-5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/30 flex items-center justify-center font-mono text-[10px] shrink-0 mt-0.5">
                {idx + 1}
              </span>
              <span className="leading-relaxed">{item}</span>
            </li>
          ))}
        </ol>
      </section>

      {/* E. Visual Investigation Graph */}
      <section
        id="sec-e"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-3"
      >
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
            E. Investigation Infrastructure Graph
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Visual network of the seed indicator, technical fingerprints,
            payment identifiers, and contextual hosting nodes.
          </p>
        </div>
        <InvestigationGraph
          graph={graph_snapshot}
          relationships={investigation?.relationships || []}
          readOnly
        />
      </section>

      {/* F. Chronological Timeline */}
      <section
        id="sec-f"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-4"
      >
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
            F. Dataset-Backed Chronological Timeline
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Ordered strictly using observation dates recorded in the synthetic
            dataset (no dates are fabricated).
          </p>
        </div>

        <div className="relative pl-5 border-l border-slate-700 space-y-3">
          {timeline.map((evt, idx) => (
            <div
              key={`${evt.source_record_id}-${idx}`}
              className="relative rounded-xl bg-slate-950/80 border border-slate-800 p-3.5 text-xs"
            >
              <span className="absolute -left-[25px] top-4 h-2.5 w-2.5 rounded-full bg-sky-400 ring-4 ring-slate-900" />
              <div className="flex flex-wrap items-center gap-2 mb-1">
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30 font-mono font-semibold">
                  <Calendar className="w-3 h-3" />
                  {evt.date || 'Date not available in dataset'}
                </span>
                <span className="font-mono text-slate-500">
                  Record {evt.source_record_id}
                </span>
              </div>
              <div className="text-slate-200 leading-relaxed">
                {evt.event_description}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* G. Recommended Actions */}
      <section
        id="sec-g"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-4"
      >
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
            G. Recommended Evidence-Based Actions
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Next steps aligned directly with discovered technical, payment, and
            hosting indicators.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {recommended_actions.map((act, idx) => (
            <div
              key={act.action_id}
              className="rounded-xl bg-slate-950/85 border border-slate-800 p-4 space-y-2.5 text-xs flex flex-col justify-between"
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <span className="font-semibold text-white text-sm">
                    {idx + 1}. {act.title}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold border shrink-0 ${
                      act.priority === 'High'
                        ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                        : 'bg-sky-500/15 text-sky-300 border-sky-500/30'
                    }`}
                  >
                    {act.priority} Priority
                  </span>
                </div>
                <div className="text-emerald-300 font-medium">
                  Suggested Recipient: {act.recipient}
                </div>
                <p className="text-slate-300 leading-relaxed">{act.rationale}</p>
              </div>

              <div className="pt-2 border-t border-slate-800 flex flex-wrap gap-1.5">
                {act.supporting_indicators.map((indVal) => (
                  <span
                    key={indVal}
                    className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 font-mono text-[11px] text-slate-200"
                  >
                    {indVal}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* H. Evidence Limitations & Confidence */}
      <section
        id="sec-h"
        className="scroll-mt-4 rounded-2xl bg-slate-900/70 border border-slate-800 p-6 space-y-4"
      >
        <h2 className="text-xs font-semibold uppercase tracking-wider text-sky-400">
          H. Evidence Limitations and Confidence
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="rounded-xl bg-emerald-500/5 border border-emerald-500/20 p-4 space-y-2">
            <div className="font-semibold text-emerald-300 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4" />
              What Strong Evidence Supports
            </div>
            <ul className="list-disc pl-4 space-y-1.5 text-slate-300">
              {limitations_and_confidence.strong_evidence_summary.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl bg-amber-500/5 border border-amber-500/20 p-4 space-y-2">
            <div className="font-semibold text-amber-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" />
              Weak Contextual Relationships
            </div>
            <ul className="list-disc pl-4 space-y-1.5 text-slate-300">
              {limitations_and_confidence.weak_evidence_summary.length > 0 ? (
                limitations_and_confidence.weak_evidence_summary.map((w, i) => (
                  <li key={i}>{w}</li>
                ))
              ) : (
                <li>No weak hosting or provider links in this investigation.</li>
              )}
            </ul>
          </div>
        </div>

        <div className="rounded-xl bg-slate-950 border border-slate-800 p-4 space-y-2 text-xs">
          <div className="font-semibold text-slate-200 flex items-center gap-1.5">
            <ShieldAlert className="w-4 h-4 text-sky-400" />
            Unverified Items & Attribution Boundaries
          </div>
          <ul className="list-disc pl-4 space-y-1.5 text-slate-400">
            {limitations_and_confidence.unverified_items.map((u, i) => (
              <li key={`u-${i}`}>{u}</li>
            ))}
            {limitations_and_confidence.cannot_conclude.map((c, i) => (
              <li key={`c-${i}`}>{c}</li>
            ))}
          </ul>
        </div>
      </section>

      {/* Footer Back-to-Top Navigation */}
      <div className="no-print flex items-center justify-between pt-1 pb-4 text-xs">
        <button
          type="button"
          onClick={() => jumpToSection('case-top')}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-300"
        >
          <ArrowUp className="w-3.5 h-3.5" />
          Back to Top
        </button>
        <span className="text-slate-500">
          {overview.case_id} • Exported consistently via JSON & PDF
        </span>
      </div>
    </div>
  );
}
