import {
  generateSampleCaseFile,
  getSampleHealth,
  getSampleIndicatorDetails,
  getSampleSuggestions,
  getSampleWorldOverview,
  runSampleInvestigation,
} from './sampleDataClient';

async function fetchJsonWithFallback(url, options, fallbackFn) {
  try {
    const response = await fetch(url, options);
    if (response.ok) {
      const data = await response.json();
      return { data, mode: 'live' };
    }
    // 501 means backend scaffold is running, endpoints not yet wired by team
    if (response.status === 501 || response.status === 502 || response.status === 404) {
      if (response.status === 404 && url.includes('/investigate')) {
        const errBody = await response.json().catch(() => ({}));
        if (errBody.detail && errBody.detail.includes('not found')) {
          const err = new Error(errBody.detail);
          err.status = 404;
          throw err;
        }
      }
      return { data: fallbackFn(), mode: 'sample' };
    }
    const errBody = await response.json().catch(() => ({}));
    const err = new Error(errBody.detail || `Request failed (${response.status})`);
    err.status = response.status;
    throw err;
  } catch (err) {
    if (err.status === 404 || err.status === 400) {
      throw err;
    }
    return { data: fallbackFn(), mode: 'sample' };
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
    () => runSampleInvestigation(payload)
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
