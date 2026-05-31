import { useEffect, useState } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import Header from './components/Header.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import StemsModulePage from './pages/StemsModulePage.jsx';
import SearchPage from './pages/SearchPage.jsx';
import RulesPage from './pages/RulesPage.jsx';
import CorpusPage from './pages/CorpusPage.jsx';
import { detectApi } from './api.js';

export default function App() {
  const [apiBase,  setApiBase]  = useState(null);
  const [apiReady, setApiReady] = useState(false);

  useEffect(() => {
    (async () => {
      const base = await detectApi();
      if (base !== null) {
        setApiBase(base);
        setApiReady(true);
      }
    })();
  }, []);

  return (
    <div className="shell">
      <Header />
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/stems" element={<StemsModulePage apiBase={apiBase} apiReady={apiReady} />} />
        <Route path="/search" element={<SearchPage apiBase={apiBase} apiReady={apiReady} />} />
        <Route path="/corpus" element={<CorpusPage apiBase={apiBase} apiReady={apiReady} />} />
        <Route path="/rules" element={<RulesPage apiBase={apiBase} apiReady={apiReady} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}
