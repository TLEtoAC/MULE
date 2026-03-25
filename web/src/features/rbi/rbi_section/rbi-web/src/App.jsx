import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import MuleCloud from './pages/MuleCloud';
import RiskHeatmap from './pages/RiskHeatmap';
import ComplianceHub from './pages/ComplianceHub';
import PolicyManager from './pages/PolicyManager';
import BankAudit from './pages/BankAudit';
import STRBuilder from './pages/STRBuilder';
import AIChat from './pages/AIChat';
import ClusterView from './pages/ClusterView';
import DirectiveInbox from './pages/DirectiveInbox';
import EscalationTracker from './pages/EscalationTracker';
import TrendAnalysis from './pages/TrendAnalysis';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<Navigate to="/rbi/dashboard" replace />} />
        <Route path="/rbi" element={<Layout />}>
          <Route path="dashboard"   element={<Dashboard />} />
          <Route path="mule-cloud"  element={<MuleCloud />} />
          <Route path="heatmap"     element={<RiskHeatmap />} />
          <Route path="compliance"  element={<ComplianceHub />} />
          <Route path="policies"    element={<PolicyManager />} />
          <Route path="audit"       element={<BankAudit />} />
          <Route path="str-builder" element={<STRBuilder />} />
          <Route path="ai-chat"     element={<AIChat />} />
          <Route path="clusters"    element={<ClusterView />} />
          <Route path="directives"  element={<DirectiveInbox />} />
          <Route path="escalations" element={<EscalationTracker />} />
          <Route path="trends"      element={<TrendAnalysis />} />
        </Route>
      </Routes>
    </Router>
  );
}

export default App;
