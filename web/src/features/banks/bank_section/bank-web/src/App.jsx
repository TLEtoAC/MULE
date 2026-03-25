import { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Accounts from './pages/Accounts';
import AccountProfile from './pages/AccountProfile';
import AlertQueue from './pages/AlertQueue';
import Cases from './pages/Cases';
import NetworkGraph from './pages/NetworkGraph';
import Rules from './pages/Rules';
import AuditLog from './pages/AuditLog';
import AIChat from './pages/AIChat';
import Branches from './pages/Branches';
import Transactions from './pages/Transactions';
import RBIDirectives from './pages/RBIDirectives';
import './index.css';

function ProtectedRoute({ children }) {
  const token = localStorage.getItem('bank_token');
  return token ? children : <Navigate to="/" replace />;
}

export default function App() {
  const [isAuth, setIsAuth] = useState(!!localStorage.getItem('bank_token'));

  useEffect(() => {
    const check = () => setIsAuth(!!localStorage.getItem('bank_token'));
    window.addEventListener('storage', check);
    return () => window.removeEventListener('storage', check);
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Login onLogin={() => setIsAuth(true)} />} />
        <Route path="/app" element={<ProtectedRoute><Layout /></ProtectedRoute>}>
          <Route index element={<Dashboard />} />
          <Route path="accounts" element={<Accounts />} />
          <Route path="accounts/:accountId" element={<AccountProfile />} />
          <Route path="alerts" element={<AlertQueue />} />
          <Route path="cases" element={<Cases />} />
          <Route path="network" element={<NetworkGraph />} />
          <Route path="network/:accountId" element={<NetworkGraph />} />
          <Route path="rules" element={<Rules />} />
          <Route path="branches" element={<Branches />} />
          <Route path="transactions" element={<Transactions />} />
          <Route path="ai-chat" element={<AIChat />} />
          <Route path="audit" element={<AuditLog />} />
          <Route path="rbi-directives" element={<RBIDirectives />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
