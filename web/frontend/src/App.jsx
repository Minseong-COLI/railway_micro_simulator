import { Routes, Route, Navigate } from 'react-router-dom';
import AppShell from './components/layout/AppShell';
import ErrorBoundary from './components/ErrorBoundary';
import TrainGraph from './components/tg/TrainGraph';
import LineSchematic from './components/ls/LineSchematic';
import ResultsPage from './components/results/ResultsPage';

function Page({ children }) {
  return <ErrorBoundary>{children}</ErrorBoundary>;
}

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<Navigate to="/tg" replace />} />
        <Route path="/tg" element={<Page><TrainGraph /></Page>} />
        <Route path="/ls" element={<Page><LineSchematic /></Page>} />
        <Route path="/results" element={<Page><ResultsPage /></Page>} />
      </Routes>
    </AppShell>
  );
}
