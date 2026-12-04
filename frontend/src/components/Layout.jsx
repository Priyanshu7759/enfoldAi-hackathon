import React from 'react';
import {
  Database,
  FileText,
  GitBranch,
  LayoutDashboard,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Investigation Hub', icon: LayoutDashboard },
  { id: 'dataset', label: 'Sample Indicators', icon: Database },
  { id: 'investigation', label: 'Pivot Graph & Analysis', icon: GitBranch },
  { id: 'case-file', label: 'Automated Case File', icon: FileText },
];

export default function Layout({
  activePage,
  onNavigate,
  apiMode,
  health,
  hasInvestigation,
  hasCaseFile,
  children,
}) {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col lg:flex-row">
      {/* Sidebar */}
      <aside className="no-print w-full lg:w-64 shrink-0 bg-slate-900/90 border-b lg:border-b-0 lg:border-r border-slate-800 flex flex-col">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-sky-500/15 border border-sky-400/30 flex items-center justify-center text-sky-400">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-wide text-slate-100">
              Enfold ThreatLens
            </div>
            <div className="text-[11px] text-slate-400">
              Scam Infrastructure Intel
            </div>
          </div>
        </div>

        <nav className="p-3 flex lg:flex-col gap-1 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activePage === item.id;
            const disabled =
              (item.id === 'investigation' && !hasInvestigation) ||
              (item.id === 'case-file' && !hasCaseFile && !hasInvestigation);

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors whitespace-nowrap text-left ${
                  isActive
                    ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                    : disabled
                    ? 'text-slate-500 hover:text-slate-300 hover:bg-slate-800/40'
                    : 'text-slate-300 hover:text-white hover:bg-slate-800/70'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="mt-auto hidden lg:block p-4 border-t border-slate-800 space-y-3">
          <div className="rounded-lg bg-slate-950/80 border border-slate-800 p-3 text-xs space-y-1.5">
            <div className="flex items-center gap-1.5 text-emerald-400 font-medium">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>Synthetic Guardrails</span>
            </div>
            <p className="text-slate-400 leading-relaxed">
              Operates strictly on fictional infrastructure records. Never probes
              live targets or profiles individuals.
            </p>
          </div>
          <div className="text-[11px] text-slate-500 flex items-center justify-between">
            <span>Answer Key</span>
            <span className="text-emerald-400/80 font-mono">ISOLATED</span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="no-print h-14 px-6 border-b border-slate-800 bg-slate-900/50 backdrop-blur flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 text-xs text-slate-400 truncate">
            <div className="hidden md:flex items-center gap-1.5">
              {[
                { id: 'dashboard', step: '1. Seed Hub' },
                { id: 'investigation', step: '2. Pivot Graph' },
                { id: 'case-file', step: '3. Case File' },
              ].map((crumb, idx) => (
                <React.Fragment key={crumb.id}>
                  <button
                    type="button"
                    onClick={() => onNavigate(crumb.id)}
                    className={`px-2 py-0.5 rounded transition-colors ${
                      activePage === crumb.id
                        ? 'bg-sky-500/15 text-sky-300 font-medium'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {crumb.step}
                  </button>
                  {idx < 2 && <span className="text-slate-600">→</span>}
                </React.Fragment>
              ))}
            </div>
            <span className="md:hidden font-medium text-slate-200">
              {NAV_ITEMS.find((n) => n.id === activePage)?.label}
            </span>
            <span className="hidden xl:inline text-slate-600">•</span>
            <span className="hidden xl:inline text-slate-400">
              {health
                ? `${health.total_indicators} indicators / ${health.total_relationships} relationships indexed`
                : 'Loading dataset status...'}
            </span>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
                apiMode === 'live'
                  ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                  : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
              }`}
              title={
                apiMode === 'live'
                  ? 'Connected to FastAPI backend'
                  : 'Running against local sample dataset while backend engines are being integrated'
              }
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  apiMode === 'live' ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              {apiMode === 'live' ? 'Live FastAPI' : 'Sample Dataset Mode'}
            </span>
          </div>
        </header>

        <main className="flex-1 p-5 lg:p-7 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
