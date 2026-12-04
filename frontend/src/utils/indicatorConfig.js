export const INDICATOR_META = {
  domain: {
    label: 'Domain',
    shortLabel: 'DOM',
    badgeClass: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
    nodeBg: '#0c2340',
    nodeBorder: '#38bdf8',
    accent: '#38bdf8',
  },
  ip_address: {
    label: 'IP Address',
    shortLabel: 'IP',
    badgeClass: 'bg-slate-500/20 text-slate-300 border-slate-500/40',
    nodeBg: '#1e293b',
    nodeBorder: '#94a3b8',
    accent: '#94a3b8',
  },
  upi_id: {
    label: 'UPI ID',
    shortLabel: 'UPI',
    badgeClass: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    nodeBg: '#2e1d06',
    nodeBorder: '#fbbf24',
    accent: '#fbbf24',
  },
  phone: {
    label: 'Phone Number',
    shortLabel: 'TEL',
    badgeClass: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
    nodeBg: '#22153d',
    nodeBorder: '#a78bfa',
    accent: '#a78bfa',
  },
  ssl_cert: {
    label: 'SSL Certificate',
    shortLabel: 'CERT',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    nodeBg: '#092a22',
    nodeBorder: '#34d399',
    accent: '#34d399',
  },
  tracking_id: {
    label: 'Tracking ID',
    shortLabel: 'TRK',
    badgeClass: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
    nodeBg: '#082732',
    nodeBorder: '#22d3ee',
    accent: '#22d3ee',
  },
  phishing_kit: {
    label: 'Phishing Kit',
    shortLabel: 'KIT',
    badgeClass: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    nodeBg: '#310d1b',
    nodeBorder: '#fb7185',
    accent: '#fb7185',
  },
  email: {
    label: 'Email',
    shortLabel: 'MAIL',
    badgeClass: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
    nodeBg: '#161b3d',
    nodeBorder: '#818cf8',
    accent: '#818cf8',
  },
  hosting_provider: {
    label: 'Hosting Provider',
    shortLabel: 'HOST',
    badgeClass: 'bg-zinc-500/20 text-zinc-300 border-zinc-500/40',
    nodeBg: '#18181b',
    nodeBorder: '#71717a',
    accent: '#71717a',
  },
};

export const CONFIDENCE_META = {
  High: {
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    edgeColor: '#34d399',
    description: 'Strong technical fingerprint or direct payment/contact match',
  },
  Medium: {
    badgeClass: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    edgeColor: '#fbbf24',
    description: 'Shared tooling or moderate signal; requires corroboration',
  },
  Low: {
    badgeClass: 'bg-slate-500/20 text-slate-300 border-slate-500/40',
    edgeColor: '#64748b',
    description: 'Weak contextual similarity (e.g., shared hosting IP)',
  },
  'Very Low': {
    badgeClass: 'bg-zinc-500/20 text-zinc-400 border-zinc-500/40',
    edgeColor: '#52525b',
    description: 'Common infrastructure provider; insufficient for attribution',
  },
};

export function normalizeSeedInput(rawValue) {
  if (typeof rawValue !== 'string') return '';
  const trimmed = rawValue.trim();
  // Strip URL scheme/path if user pastes https://echallan-pay.example/pay
  return trimmed
    .replace(/^https?:\/\//i, '')
    .split('/')[0]
    .trim();
}

export function detectSeedType(value) {
  const cleaned = normalizeSeedInput(value);
  if (!cleaned) return 'domain';
  if (cleaned.includes('@')) return 'upi_id';
  if (/^\+?\d[\d\s-]{6,}$/.test(cleaned)) return 'phone';
  return 'domain';
}

export function formatRelationshipLabel(relType) {
  return String(relType || '')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function normalizeIndicatorType(rawType) {
  const val = String(rawType || 'domain').toLowerCase();
  if (val === 'phone_number') return 'phone';
  return val;
}

export function normalizeConfidenceLevel(rawLevel) {
  const val = String(rawLevel || 'Low').toLowerCase().replace(/\s+/g, '_');
  if (val === 'high') return 'High';
  if (val === 'medium') return 'Medium';
  if (val === 'very_low') return 'Very Low';
  return 'Low';
}

export function defaultConfidenceScore(level) {
  switch (normalizeConfidenceLevel(level)) {
    case 'High':
      return 0.92;
    case 'Medium':
      return 0.65;
    case 'Very Low':
      return 0.15;
    default:
      return 0.3;
  }
}

export function formatDatasetDate(value) {
  if (!value) return 'Date not available in dataset';
  return String(value);
}
