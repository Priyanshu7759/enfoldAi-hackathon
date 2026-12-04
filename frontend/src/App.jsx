import React, { useEffect, useState } from 'react';
import Layout from './components/Layout';
import CaseFilePage from './pages/CaseFilePage';
import DashboardPage from './pages/DashboardPage';
import DatasetOverviewPage from './pages/DatasetOverviewPage';
import InvestigationPage from './pages/InvestigationPage';
import {
  fetchHealth,
  fetchSuggestions,
  generateCaseFile,
  investigateIndicator,
} from './services/api';

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');
  const [apiMode, setApiMode] = useState('sample');
  const [health, setHealth] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [investigation, setInvestigation] = useState(null);
  const [caseFile, setCaseFile] = useState(null);
  const [selectedIndicatorId, setSelectedIndicatorId] = useState('IND-0001');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let mounted = true;
    async function init() {
      const [healthRes, suggRes] = await Promise.all([
        fetchHealth(),
        fetchSuggestions(),
      ]);
      if (!mounted) return;
      setHealth(healthRes.data);
      setApiMode(healthRes.mode);
      setSuggestions(suggRes.data || []);
    }
    init();
    return () => {
      mounted = false;
    };
  }, []);

  const handleInvestigate = async (payload) => {
    setError('');
    setIsLoading(true);
    try {
      const res = await investigateIndicator(payload);
      setInvestigation(res.data);
      setCaseFile(null);
      setApiMode(res.mode);
      setActivePage('investigation');
    } catch (err) {
      setError(err.message || 'Investigation failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleGenerateCaseFile = async (invResult) => {
    setError('');
    setIsLoading(true);
    try {
      const res = await generateCaseFile(invResult);
      setCaseFile(res.data);
      setActivePage('case-file');
    } catch (err) {
      setError(err.message || 'Failed to generate case file.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleQuickGenerateFromSeed = async (seed) => {
    setError('');
    setIsLoading(true);
    try {
      const invRes = await investigateIndicator({
        indicator: seed.value,
        indicator_type: seed.type,
        max_depth: 4,
        include_weak_context: true,
      });
      setInvestigation(invRes.data);
      setApiMode(invRes.mode);
      const caseRes = await generateCaseFile(invRes.data);
      setCaseFile(caseRes.data);
      setActivePage('case-file');
    } catch (err) {
      setError(err.message || 'Failed to generate case file.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleInspectIndicator = (indicatorId) => {
    setSelectedIndicatorId(indicatorId);
    setActivePage('dataset');
  };

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      apiMode={apiMode}
      health={health}
      hasInvestigation={Boolean(investigation)}
      hasCaseFile={Boolean(caseFile)}
    >
      {activePage === 'dashboard' && (
        <DashboardPage
          health={health}
          suggestions={suggestions}
          onInvestigate={handleInvestigate}
          onInspectIndicator={handleInspectIndicator}
          isLoading={isLoading}
          error={error}
        />
      )}

      {activePage === 'investigation' && (
        <InvestigationPage
          investigation={investigation}
          onInvestigate={handleInvestigate}
          onGenerateCaseFile={handleGenerateCaseFile}
          isLoading={isLoading}
          error={error}
        />
      )}

      {activePage === 'case-file' && (
        <CaseFilePage
          caseFile={caseFile}
          investigation={investigation}
          onGenerateCaseFile={handleGenerateCaseFile}
          onQuickGenerateFromSeed={handleQuickGenerateFromSeed}
          onBackToGraph={() => setActivePage('investigation')}
          onStartNewSearch={() => setActivePage('dashboard')}
          isLoading={isLoading}
        />
      )}

      {activePage === 'dataset' && (
        <DatasetOverviewPage
          selectedIndicatorId={selectedIndicatorId}
          onSelectIndicatorId={setSelectedIndicatorId}
          onInvestigate={handleInvestigate}
        />
      )}
    </Layout>
  );
}
