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
      ind.attribution_strength || ind.highest_confidence || 'High'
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
      is_weak_context: Boolean(rel.is_weak_context),
      evidence: rel.evidence || rel.explanation || 'Recorded in synthetic dataset.',
    };
  });

  const graphNodes = (raw.graph?.nodes || discovered).map((node) => {
    const full = byId.get(node.id);
    return {
      ...node,
      type: normalizeIndicatorType(node.type || full?.type),
      value: node.value || full?.value || node.label,
      label: node.label || node.value || full?.value,
      hop_distance: node.hop_distance ?? full?.hop_distance ?? 0,
      attribution_strength: normalizeConfidenceLevel(
        node.attribution_strength || node.confidence || full?.attribution_strength || 'High'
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
      is_weak_context: Boolean(edge.is_weak_context),
    };
  });

  return {
    ...raw,
    seed_indicator: {
      ...raw.seed_indicator,
      type: normalizeIndicatorType(raw.seed_indicator?.type),
    },
    discovered_indicators: discovered,
    relationships,
    graph: {
      nodes: graphNodes,
      edges: graphEdges,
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

    // 501 / 502 / 503 means backend proxy or endpoint is not wired yet -> local sample fallback
    if (response.status === 501 || response.status === 502 || response.status === 503) {
      return { data: transformFn(fallbackFn()), mode: 'sample', status: response.status };
    }

    // Surface real 400 / 404 / 422 API errors directly to the UI
    const errBody = await response.json().catch(() => ({}));
    const detail =
      typeof errBody.detail === 'string'
        ? errBody.detail
        : errBody.detail?.message || `API request failed (${response.status})`;
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  } catch (err) {
    if (err.status && err.status < 500) {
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
    () => generateSampleCaseFile(investigationResult)
  );
}

export function getWorldOverviewLocal() {
  return getSampleWorldOverview();
}

export function getIndicatorDetailsLocal(idOrValue) {
  return getSampleIndicatorDetails(idOrValue);
}

export function downloadCaseFileJson(caseFile) {
  const blob = new Blob([JSON.stringify(caseFile, null, 2)], {
    type: 'application/json',
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${caseFile.overview.case_id}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function downloadCaseFilePdf(caseFile) {
  try {
    const response = await fetch('/api/case-file/export/pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(caseFile),
    });
    if (response.ok) {
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${caseFile.overview.case_id}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      return { exportedVia: 'backend_pdf' };
    }
  } catch {
    // Fall through to browser print preview in sample mode
  }
  window.print();
  return { exportedVia: 'print_fallback' };
}
