import {
  generateSampleCaseFile,
  getSampleHealth,
  getSampleIndicatorDetails,
  getSampleSuggestions,
  getSampleWorldOverview,
  runSampleInvestigation,
} from './sampleDataClient';
import {
  defaultConfidenceScore,
  normalizeConfidenceLevel,
  normalizeIndicatorType,
} from '../utils/indicatorConfig';

function normalizeInvestigationPayload(raw) {
  if (!raw) return raw;

  const discovered = (raw.discovered_indicators || []).map((ind) => ({
    ...ind,
    type: normalizeIndicatorType(ind.type || ind.category),
    label: ind.label || ind.value,
    hop_distance: ind.hop_distance ?? 0,
    attribution_strength: normalizeConfidenceLevel(
      ind.attribution_strength || ind.highest_confidence || ind.max_path_confidence || 'High'
    ),
    is_contextual_only:
      typeof ind.is_contextual_only === 'boolean'
        ? ind.is_contextual_only
        : ind.connection_role === 'weak_context',
  }));

  const byId = new Map(discovered.map((i) => [i.id, i]));

  const relationships = (raw.relationships || []).map((rel) => {
    const sourceId = rel.source_id || rel.source;
    const targetId = rel.target_id || rel.target;
    const confLevel = normalizeConfidenceLevel(
      rel.confidence_level || rel.confidence || 'Low'
    );
    return {
      ...rel,
      source_id: sourceId,
      target_id: targetId,
      source_value: rel.source_value || byId.get(sourceId)?.value || sourceId,
      target_value: rel.target_value || byId.get(targetId)?.value || targetId,
      relationship_type: rel.relationship_type || rel.type || 'related_to',
      confidence_level: confLevel,
      confidence_score:
        typeof rel.confidence_score === 'number'
          ? rel.confidence_score
          : defaultConfidenceScore(confLevel),
      is_weak_context:
        typeof rel.is_weak_context === 'boolean'
          ? rel.is_weak_context
          : rel.pivot_followed === false,
      evidence: rel.evidence || rel.explanation || 'Recorded in synthetic dataset.',
    };
  });

  const graphNodes = (raw.graph?.nodes || discovered).map((node) => {
    const full = byId.get(node.id);
    return {
      ...node,
      type: normalizeIndicatorType(node.type || node.category || full?.type),
      value: node.value || full?.value || node.label,
      label: node.label || node.value || full?.value,
      hop_distance: node.hop_distance ?? full?.hop_distance ?? 0,
      attribution_strength: normalizeConfidenceLevel(
        node.attribution_strength ||
          node.confidence ||
          node.confidence_level ||
          full?.attribution_strength ||
          'High'
      ),
      is_contextual_only:
        typeof node.is_contextual_only === 'boolean'
          ? node.is_contextual_only
          : Boolean(full?.is_contextual_only),
    };
  });

  const graphEdges = (raw.graph?.edges || relationships).map((edge) => {
    const confLevel = normalizeConfidenceLevel(
      edge.confidence_level || edge.confidence || 'Low'
    );
    return {
      ...edge,
      source: edge.source || edge.source_id,
      target: edge.target || edge.target_id,
      relationship_type: edge.relationship_type || edge.type || 'related_to',
      confidence_level: confLevel,
      confidence_score:
        typeof edge.confidence_score === 'number'
          ? edge.confidence_score
          : defaultConfidenceScore(confLevel),
      is_weak_context:
        typeof edge.is_weak_context === 'boolean'
          ? edge.is_weak_context
          : edge.pivot_followed === false,
    };
  });

  return {
    ...raw,
    seed_indicator: {
      ...raw.seed_indicator,
      type: normalizeIndicatorType(raw.seed_indicator?.type || raw.seed_indicator?.category),
    },
    discovered_indicators: discovered,
    relationships,
    graph: {
      nodes: graphNodes,
      edges: graphEdges,
    },
  };
}

function normalizeCaseFilePayload(raw) {
  if (!raw) return raw;
  // Already canonical (backend/main.py & sampleDataClient.js format)
  if (raw.overview && typeof raw.executive_summary === 'string') {
    return raw;
  }

  // Normalize Part C nested CaseFileReport schema if received from /api/case-file/generate
  const cf = raw.case_file || raw;
  const ov = cf.investigation_overview || {};
  const es = cf.executive_summary || {};
  const ra = cf.relationship_analysis || {};
  const lim = cf.limitations_and_confidence || {};

  const categories = Array.isArray(ov.infrastructure_categories)
    ? ov.infrastructure_categories
    : Object.keys(ov.infrastructure_categories || {});

  const relStrings = Array.isArray(ra)
    ? ra
    : [
        ...(ra.narrative ? [ra.narrative] : []),
        ...(ra.pivot_chains || []).map(
          (step) =>
            `[${normalizeConfidenceLevel(step.confidence_level)}] ${step.plain_language_explanation || step.evidence}`
        ),
        ...(ra.weak_contextual_links_summary ? [ra.weak_contextual_links_summary] : []),
      ];

  return {
    overview: {
      case_id: ov.case_id || raw.case_id || 'CASE-001',
      investigation_id: ov.investigation_id || raw.investigation_id || 'INV-001',
      seed_indicator: ov.seed_indicator || '',
      seed_category: normalizeIndicatorType(ov.seed_category),
      generated_at: raw.generated_at || ov.investigation_datetime || new Date().toISOString(),
      total_discovered_indicators: ov.total_discovered_indicators || 0,
      total_discovered_relationships: ov.total_discovered_relationships || 0,
      infrastructure_categories: categories,
    },
    executive_summary:
      typeof es === 'string'
        ? es
        : [es.headline, es.plain_language_summary, es.overall_assessment, es.key_limitation_note]
            .filter(Boolean)
            .join(' '),
    evidence_table: (cf.evidence_table || []).map((row) => ({
      indicator_id: row.indicator_id,
      indicator_value: row.indicator_value,
      indicator_type: normalizeIndicatorType(row.indicator_type || row.category),
      relationship_summary: row.relationship_summary || String(row.relationship_type || '').replace(/_/g, ' '),
      supporting_evidence: row.supporting_evidence || row.evidence_summary,
      confidence_level: normalizeConfidenceLevel(row.confidence_level),
      is_weak_context: Boolean(row.is_weak_context),
    })),
    relationship_analysis: relStrings,
    graph_snapshot: cf.graph_snapshot || cf.investigation_graph?.graph || { nodes: [], edges: [] },
    timeline: (cf.timeline || []).map((evt) => ({
      date: evt.date || evt.event_date || 'Date not available in dataset',
      indicator_id: evt.indicator_id,
      indicator_value: evt.indicator_value,
      event_description: evt.event_description,
      source_record_id: evt.source_record_id || evt.supporting_record_id,
    })),
    recommended_actions: (cf.recommended_actions || []).map((act) => ({
      action_id: act.action_id,
      title: act.title || act.recommended_action,
      recipient: act.recipient || act.suggested_recipient,
      rationale: act.rationale || act.finding_basis,
      supporting_indicators: act.supporting_indicators || act.supporting_indicator_ids || [],
      priority: act.priority || 'Medium',
    })),
    limitations_and_confidence: {
      strong_evidence_summary: Array.isArray(lim.strong_evidence_summary)
        ? lim.strong_evidence_summary
        : lim.strong_evidence_summary
        ? [lim.strong_evidence_summary]
        : [],
      weak_evidence_summary: Array.isArray(lim.weak_evidence_summary)
        ? lim.weak_evidence_summary
        : lim.weak_evidence_summary
        ? [lim.weak_evidence_summary]
        : [],
      unverified_items: lim.unverified_items || lim.unverified_information || [],
      cannot_conclude: lim.cannot_conclude || lim.non_attributable_conclusions || [],
    },
  };
}

async function fetchJsonWithFallback(url, options, fallbackFn, transformFn = (d) => d) {
  try {
    const response = await fetch(url, options);
    if (response.ok) {
      const data = await response.json();
      return { data: transformFn(data), mode: 'live', status: response.status };
    }

    // 501 / 502 / 504 means backend proxy is not running or endpoint unimplemented -> offline sample fallback
    if (response.status === 501 || response.status === 502 || response.status === 504) {
      return { data: transformFn(fallbackFn()), mode: 'sample', status: response.status };
    }

    const errBody = await response.json().catch(() => ({}));
    const detail =
      typeof errBody.detail === 'string'
        ? errBody.detail
        : errBody.detail?.message || `API request failed (${response.status})`;
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  } catch (err) {
    if (err.status) {
      throw err;
    }
    return { data: transformFn(fallbackFn()), mode: 'sample', status: 0 };
  }
}

export async function fetchHealth() {
  return fetchJsonWithFallback('/api/health', { method: 'GET' }, getSampleHealth);
}

export async function fetchSuggestions(query = '', type = null) {
  const params = new URLSearchParams();
  if (query) params.set('q', query);
  if (type) params.set('type', type);
  return fetchJsonWithFallback(
    `/api/indicators/suggestions?${params.toString()}`,
    { method: 'GET' },
    () => getSampleSuggestions(query, type)
  );
}

export async function investigateIndicator(payload) {
  return fetchJsonWithFallback(
    '/api/investigate',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    () => runSampleInvestigation(payload),
    normalizeInvestigationPayload
  );
}

export async function generateCaseFile(investigationResult) {
  return fetchJsonWithFallback(
    '/api/case-file',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        investigation_id: investigationResult.investigation_id,
        indicator: investigationResult.seed_indicator.value,
        investigation_result: investigationResult,
      }),
    },
    () => generateSampleCaseFile(investigationResult),
    normalizeCaseFilePayload
  );
}

export function getWorldOverviewLocal() {
  return getSampleWorldOverview();
}

export function getIndicatorDetailsLocal(idOrValue) {
  return getSampleIndicatorDetails(idOrValue);
}

function triggerBlobDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function downloadCaseFileJson(caseFile) {
  const filename = `${caseFile.overview.case_id}.json`;
  try {
    const response = await fetch('/api/case-file/export/json', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(caseFile),
    });
    if (response.ok) {
      const blob = await response.blob();
      triggerBlobDownload(blob, filename);
      return { exportedVia: 'backend_json', filename };
    }
  } catch {
    // Fallback to browser JSON generation
  }

  const blob = new Blob([JSON.stringify(caseFile, null, 2)], {
    type: 'application/json',
  });
  triggerBlobDownload(blob, filename);
  return { exportedVia: 'browser_json', filename };
}

function wrapTextLines(text, maxWidth = 86) {
  const words = String(text || '').split(/\s+/).filter(Boolean);
  if (words.length === 0) return [''];
  const lines = [];
  let current = words[0];
  for (let i = 1; i < words.length; i += 1) {
    if (`${current} ${words[i]}`.length <= maxWidth) {
      current = `${current} ${words[i]}`;
    } else {
      lines.push(current);
      current = words[i];
    }
  }
  lines.push(current);
  return lines;
}

function buildClientPdfBlob(caseFile) {
  const escapePdf = (str) =>
    String(str)
      .replace(/[^\x20-\x7E]/g, '?')
      .replace(/\\/g, '\\\\')
      .replace(/\(/g, '\\(')
      .replace(/\)/g, '\\)');

  const lines = [];
  const pushHeading = (title) => {
    lines.push({ text: '', heading: false });
    lines.push({ text: title, heading: true });
  };
  const pushText = (text) => {
    for (const w of wrapTextLines(text, 86)) {
      lines.push({ text: w, heading: false });
    }
  };

  const ov = caseFile.overview;
  lines.push({ text: `SCAM INTELLIGENCE CASE FILE: ${ov.case_id}`, heading: true });
  pushText(`Seed Indicator: ${ov.seed_indicator} (${ov.seed_category})`);
  pushText(`Generated: ${ov.generated_at} | Investigation: ${ov.investigation_id}`);

  pushHeading('A. EXECUTIVE SUMMARY');
  pushText(caseFile.executive_summary);

  pushHeading('B. INVESTIGATION OVERVIEW');
  pushText(
    `Discovered Indicators: ${ov.total_discovered_indicators} | Relationships: ${ov.total_discovered_relationships}`
  );
  pushText(`Categories: ${(ov.infrastructure_categories || []).join(', ')}`);

  pushHeading('C. EVIDENCE AND INDICATOR TABLE');
  for (const row of caseFile.evidence_table || []) {
    pushText(
      `[${row.confidence_level}${row.is_weak_context ? ' | WEAK' : ''}] ${row.indicator_value} (${row.relationship_summary})`
    );
    pushText(`  Evidence: ${row.supporting_evidence}`);
  }

  pushHeading('D. INFRASTRUCTURE RELATIONSHIP ANALYSIS');
  for (const item of caseFile.relationship_analysis || []) {
    pushText(`- ${item}`);
  }

  pushHeading('F. CHRONOLOGICAL TIMELINE');
  for (const evt of caseFile.timeline || []) {
    pushText(`${evt.date} [${evt.source_record_id}]: ${evt.event_description}`);
  }

  pushHeading('G. RECOMMENDED ACTIONS');
  for (const act of caseFile.recommended_actions || []) {
    pushText(`[${act.priority}] ${act.title} -> ${act.recipient}`);
    pushText(`  Rationale: ${act.rationale}`);
  }

  pushHeading('H. EVIDENCE LIMITATIONS AND CONFIDENCE');
  for (const w of caseFile.limitations_and_confidence?.weak_evidence_summary || []) {
    pushText(`- Weak Context: ${w}`);
  }
  for (const c of caseFile.limitations_and_confidence?.cannot_conclude || []) {
    pushText(`- Limitation: ${c}`);
  }

  const linesPerPage = 46;
  const pages = [];
  for (let i = 0; i < lines.length; i += linesPerPage) {
    pages.push(lines.slice(i, i + linesPerPage));
  }
  if (pages.length === 0) pages.push([{ text: ov.case_id, heading: true }]);

  const pageIds = pages.map((_, idx) => 5 + idx * 2);
  const objects = [
    '1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
    `2 0 obj\n<< /Type /Pages /Kids [${pageIds.map((id) => `${id} 0 R`).join(' ')}] /Count ${pages.length} >>\nendobj\n`,
    '3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
    '4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n',
  ];

  pages.forEach((chunk, idx) => {
    const pageObjId = 5 + idx * 2;
    const contentObjId = 6 + idx * 2;
    const cmds = ['BT'];
    let y = 755;
    for (const line of chunk) {
      cmds.push(line.heading ? '/F2 11 Tf' : '/F1 9.5 Tf');
      cmds.push(`1 0 0 1 46 ${y} Tm (${escapePdf(line.text)}) Tj`);
      y -= 15;
    }
    cmds.push(`/F1 8 Tf 1 0 0 1 46 28 Tm (Page ${idx + 1} of ${pages.length} | Synthetic World Evidence Only) Tj`);
    cmds.push('ET');
    const stream = cmds.join('\n');
    objects.push(
      `${pageObjId} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${contentObjId} 0 R >>\nendobj\n`
    );
    objects.push(
      `${contentObjId} 0 obj\n<< /Length ${stream.length} >>\nstream\n${stream}\nendstream\nendobj\n`
    );
  });

  let pdf = '%PDF-1.4\n';
  const offsets = [0];
  for (const obj of objects) {
    offsets.push(pdf.length);
    pdf += obj;
  }
  const xrefPos = pdf.length;
  pdf += `xref\n0 ${offsets.length}\n0000000000 65535 f \n`;
  for (let i = 1; i < offsets.length; i += 1) {
    pdf += `${String(offsets[i]).padStart(10, '0')} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF\n`;
  return new Blob([pdf], { type: 'application/pdf' });
}

export async function downloadCaseFilePdf(caseFile) {
  const filename = `${caseFile.overview.case_id}.pdf`;
  try {
    const response = await fetch('/api/case-file/export/pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(caseFile),
    });
    if (response.ok) {
      const blob = await response.blob();
      triggerBlobDownload(blob, filename);
      return { exportedVia: 'backend_pdf', filename };
    }
  } catch {
    // Fall back to browser PDF generation
  }

  const blob = buildClientPdfBlob(caseFile);
  triggerBlobDownload(blob, filename);
  return { exportedVia: 'browser_pdf', filename };
}
