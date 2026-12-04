import React, { useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Download,
  FileJson,
  FileText,
  Printer,
  ShieldAlert,
} from 'lucide-react';
import InvestigationGraph from '../components/InvestigationGraph';
import {
  downloadCaseFileJson,
  downloadCaseFilePdf,
} from '../services/api';
import { CONFIDENCE_META, INDICATOR_META } from '../utils/indicatorConfig';

export default function CaseFilePage({
  caseFile,
  investigation,
  onGenerateCaseFile,
  onBackToGraph,
}) {
  const [exportNotice, setExportNotice] = useState('');

  if (!caseFile) {
    return (
      <div className="max-w-3xl mx-auto rounded-2xl bg-slate-900/70 border border-slate-800 p-8 text-center space-y-4">
        <FileText className="w-10 h-10 text-emerald-400 mx-auto" />
        <h2 className="text-lg font-semibold text-white">
          Automated Case File Not Generated Yet
        </h2>
        <p className="text-sm text-slate-400">
          {investigation
            ? `Investigation ${investigation.investigation_id} is ready. Generate a structured PDF & JSON case file from its findings.`
            : 'Run a pivot investigation first to generate an evidence-backed case file.'}
        </p>
        {investigation && (
          <button
            type="button"
            onClick={() => onGenerateCaseFile(investigation)}
            className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm transition-colors"
          >
            Generate Case File Now
          </button>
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

  const handleJsonExport = () => {
    downloadCaseFileJson(caseFile);
    setExportNotice(`Downloaded ${overview.case_id}.json`);
  };

  const handlePdfExport = async () => {
    const res = await downloadCaseFilePdf(caseFile);
    if (res.exportedVia === 'backend_pdf') {
      setExportNotice(`Downloaded ${overview.case_id}.pdf from backend.`);
    } else {
      setExportNotice(
        'Backend PDF service not connected yet — opened browser Print-to-PDF dialog.'
      );
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Top Export Controls */}
      <div className="no-print rounded-xl bg-slate-900/80 border border-slate-800 p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-xs font-mono text-slate-400">
            {overview.case_id} • Generated {new Date(overview.generated_at).toLocaleString()}
          </div>
          <h1 className="text-lg font-bold text-white">
            Investigation Case File: {overview.seed_indicator}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {onBackToGraph && (
            <button
              type="button"
              onClick={onBackToGraph}
              className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-colors"
            >
              Back to Interactive Graph
            </button>
          )}
          <button
            type="button"
            onClick={handleJsonExport}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 text-xs font-semibold transition-colors"
          >
            <FileJson className="w-4 h-4" />
            Download JSON
          </button>
          <button
            type="button"
            onClick={handlePdfExport}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold transition-colors"
          >
            <Download className="w-4 h-4" />
            Download PDF
          </button>
        </div>
      </div>

      {exportNotice && (
        <div className="no-print rounded-lg bg-emerald-500/10 border border-emerald-500/30 px-4 py-2.5 text-xs text-emerald-200 flex items-center gap-2">
          <Printer className="w-4 h-4 text-emerald-400" />
          <span>{exportNotice}</span>
        </div>
      )}

      {/* A. Executive Summary */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-2">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          A. Executive Summary
        </h2>
        <p className="text-sm text-slate-200 leading-relaxed">
          {executive_summary}
        </p>
      </section>

      {/* B. Investigation Overview */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          B. Investigation Overview
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3">
            <div className="text-slate-500">Case ID</div>
            <div className="text-slate-100 font-mono font-semibold mt-0.5">
              {overview.case_id}
            </div>
          </div>
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3">
            <div className="text-slate-500">Seed Indicator</div>
            <div className="text-slate-100 font-mono font-semibold mt-0.5 break-all">
              {overview.seed_indicator}
            </div>
          </div>
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3">
            <div className="text-slate-500">Seed Category</div>
            <div className="text-slate-100 font-semibold mt-0.5">
              {(INDICATOR_META[overview.seed_category] || INDICATOR_META.domain).label}
            </div>
          </div>
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3">
            <div className="text-slate-500">Discovered Indicators</div>
            <div className="text-slate-100 font-semibold mt-0.5">
              {overview.total_discovered_indicators}
            </div>
          </div>
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3">
            <div className="text-slate-500">Discovered Relationships</div>
            <div className="text-slate-100 font-semibold mt-0.5">
              {overview.total_discovered_relationships}
            </div>
          </div>
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3">
            <div className="text-slate-500">Categories Covered</div>
            <div className="text-slate-100 font-semibold mt-0.5">
              {overview.infrastructure_categories.join(', ')}
            </div>
          </div>
        </div>
      </section>

      {/* C. Evidence & Indicator Table */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          C. Evidence and Indicator Table
        </h2>
        <div className="overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th className="px-3 py-2.5">Connection</th>
                <th className="px-3 py-2.5">Relationship</th>
                <th className="px-3 py-2.5">Confidence</th>
                <th className="px-3 py-2.5">Supporting Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {evidence_table.map((row, idx) => {
                const conf =
                  CONFIDENCE_META[row.confidence_level] || CONFIDENCE_META.Low;
                return (
                  <tr key={`${row.indicator_id}-${idx}`}>
                    <td className="px-3 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                      {row.indicator_value}
                    </td>
                    <td className="px-3 py-2.5 text-slate-300 capitalize whitespace-nowrap">
                      {row.relationship_summary}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] border ${conf.badgeClass}`}
                      >
                        {row.confidence_level}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-slate-300">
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
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          D. Infrastructure Relationship Analysis
        </h2>
        <ul className="space-y-2 text-xs text-slate-300">
          {relationship_analysis.map((item, idx) => (
            <li
              key={idx}
              className="rounded-lg bg-slate-950/70 border border-slate-800 px-3.5 py-2.5"
            >
              {item}
            </li>
          ))}
        </ul>
      </section>

      {/* E. Visual Investigation Graph */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          E. Investigation Infrastructure Graph
        </h2>
        <InvestigationGraph
          graph={graph_snapshot}
          relationships={investigation?.relationships || []}
          readOnly
        />
      </section>

      {/* F. Chronological Timeline */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          F. Dataset-Backed Chronological Timeline
        </h2>
        <div className="space-y-2.5">
          {timeline.map((evt, idx) => (
            <div
              key={`${evt.source_record_id}-${idx}`}
              className="flex items-start gap-3 rounded-lg bg-slate-950/70 border border-slate-800 p-3 text-xs"
            >
              <Calendar className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <div className="font-mono font-semibold text-slate-200">
                  {evt.date}{' '}
                  <span className="text-slate-500 font-normal">
                    ({evt.source_record_id})
                  </span>
                </div>
                <div className="text-slate-300">{evt.event_description}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* G. Recommended Actions */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          G. Recommended Evidence-Based Actions
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {recommended_actions.map((act) => (
            <div
              key={act.action_id}
              className="rounded-xl bg-slate-950/80 border border-slate-800 p-4 space-y-2 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-white">{act.title}</span>
                <span className="px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30 text-[10px]">
                  {act.priority}
                </span>
              </div>
              <div className="text-emerald-300 font-medium">
                Recipient: {act.recipient}
              </div>
              <p className="text-slate-400 leading-relaxed">{act.rationale}</p>
              <div className="text-[11px] font-mono text-slate-300 pt-1">
                Indicators: {act.supporting_indicators.join(', ')}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* H. Evidence Limitations & Confidence */}
      <section className="rounded-xl bg-slate-900/70 border border-slate-800 p-6 space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-sky-400">
          H. Evidence Limitations and Confidence
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="rounded-lg bg-emerald-500/5 border border-emerald-500/20 p-4 space-y-2">
            <div className="font-semibold text-emerald-300 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4" />
              Strong Technical Matches
            </div>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
              {limitations_and_confidence.strong_evidence_summary.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg bg-amber-500/5 border border-amber-500/20 p-4 space-y-2">
            <div className="font-semibold text-amber-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" />
              Weak Contextual Relationships
            </div>
            <ul className="list-disc pl-4 space-y-1 text-slate-300">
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

        <div className="rounded-lg bg-slate-950 border border-slate-800 p-4 space-y-2 text-xs">
          <div className="font-semibold text-slate-200 flex items-center gap-1.5">
            <ShieldAlert className="w-4 h-4 text-sky-400" />
            What Cannot Be Concluded
          </div>
          <ul className="list-disc pl-4 space-y-1 text-slate-400">
            {limitations_and_confidence.unverified_items.map((u, i) => (
              <li key={`u-${i}`}>{u}</li>
            ))}
            {limitations_and_confidence.cannot_conclude.map((c, i) => (
              <li key={`c-${i}`}>{c}</li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
