import React, { Suspense } from 'react';
import Navbar from './components/layout/Navbar';
import Hero from './components/sections/Hero';
import SystemOverview from './components/sections/SystemOverview';
import CustomCursor from './components/ui/CustomCursor';
import Preloader from './components/ui/Preloader';
import { AnimatePresence } from 'framer-motion';
import { useAudioSystem } from './hooks/useAudioSystem';
import SonarRipple from './components/ui/SonarRipple';
import BiometricGate from './components/ui/BiometricGate';
import ErrorBoundary from './features/transaction-analysis/components/ErrorBoundary';
import GlobalChatbot from './components/ui/GlobalChatbot';

const TransactionAnalysis = React.lazy(() => import('./features/transaction-analysis/components/TransactionAnalysis'));
const SARInvestigation = React.lazy(() => import('./features/sar/SARInvestigation'));
const RBIBrain = React.lazy(() => import('./features/rbi/RBIBrain'));
const Banks = React.lazy(() => import('./features/banks/Banks'));
const VerificationPortal = React.lazy(() => import('./features/verification/VerificationPortal'));
const About = React.lazy(() => import('./features/about/About'));
const SpiralTracker = React.lazy(() => import('./features/spiral/SpiralTracker'));
const SankeyDiagram = React.lazy(() => import('./features/network/SankeyDiagram'));
const AuditTrail = React.lazy(() => import('./features/audit/AuditTrail'));
const BlockchainDashboard = React.lazy(() => import('./features/blockchain/BlockchainDashboard'));

const PageLoader = ({ label = 'LOADING' }) => (
  <div className="h-screen w-full flex items-center justify-center">
    <div className="flex flex-col items-center gap-4">
      <div className="relative w-12 h-12">
        <div className="absolute inset-0 rounded-full border-2 border-[#6FFAFF]/20 animate-ping" />
        <div className="absolute inset-2 rounded-full border-2 border-[#6FFAFF] animate-pulse" />
      </div>
      <span className="text-[#6FFAFF] text-xs font-[Rajdhani] uppercase tracking-[0.4em]">{label}...</span>
    </div>
  </div>
);

function App() {
  const [authenticated, setAuthenticated] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [currentPage, setCurrentPage] = React.useState('home');
  const { initAudio, playClick, playHover } = useAudioSystem();

  React.useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.slice(1);
      setCurrentPage(hash || 'home');
    };
    window.addEventListener('hashchange', handleHashChange);
    handleHashChange();
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  return (
    <div className="relative min-h-screen bg-[var(--color-void)] text-white overflow-x-hidden selection:bg-[#6FFAFF] selection:text-black cursor-none">
      <AnimatePresence mode="wait">
        {!authenticated && (
          <BiometricGate key="gate" onVerified={() => setAuthenticated(true)} />
        )}
        {authenticated && loading && (
          <Preloader key="preloader" onComplete={() => setLoading(false)} />
        )}
      </AnimatePresence>

      {authenticated && !loading && (
        <>
          <SonarRipple />
          <CustomCursor />
          {/* CRT Scanline */}
          <div className="fixed inset-0 pointer-events-none z-[9999] opacity-[0.03]" style={{ background: 'linear-gradient(rgba(18,16,16,0) 50%,rgba(0,0,0,0.25) 50%),linear-gradient(90deg,rgba(255,0,0,0.06),rgba(0,255,0,0.02),rgba(0,0,255,0.06))', backgroundSize: '100% 2px,3px 100%' }} />
          {/* Vignette */}
          <div className="fixed inset-0 pointer-events-none z-[9998] bg-[radial-gradient(circle_at_center,transparent_0%,rgba(0,0,0,0.4)_100%)]" />

          <Navbar />
          <GlobalChatbot />

          <main>
            {currentPage === 'home' && (
              <>
                <Suspense fallback={<PageLoader label="INITIALIZING" />}>
                  <Hero />
                </Suspense>
                <Suspense fallback={null}>
                  <SystemOverview />
                </Suspense>
              </>
            )}

            {currentPage === 'analysis' && (
              <Suspense fallback={<PageLoader label="LOADING ANALYSIS" />}>
                <ErrorBoundary><TransactionAnalysis /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'sar' && (
              <Suspense fallback={<PageLoader label="LOADING SAR ENGINE" />}>
                <ErrorBoundary><SARInvestigation /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'rbi' && (
              <Suspense fallback={<PageLoader label="LOADING RBI BRAIN" />}>
                <ErrorBoundary><RBIBrain /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'banks' && (
              <Suspense fallback={<PageLoader label="LOADING BANKS" />}>
                <ErrorBoundary><Banks /></ErrorBoundary>
              </Suspense>
            )}

            {(currentPage === 'verification' || currentPage === 'network' || currentPage === 'enforcement' || currentPage === 'user') && (
              <Suspense fallback={<PageLoader label="LOADING VERIFICATION PLATFORM" />}>
                <ErrorBoundary><VerificationPortal /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'about' && (
              <Suspense fallback={<PageLoader label="LOADING" />}>
                <ErrorBoundary><About /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'spiral' && (
              <Suspense fallback={<PageLoader label="LOADING SPIRAL PIPELINE" />}>
                <ErrorBoundary><SpiralTracker /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'sankey' && (
              <Suspense fallback={<PageLoader label="LOADING SANKEY DIAGRAM" />}>
                <ErrorBoundary><SankeyDiagram /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'audit' && (
              <Suspense fallback={<PageLoader label="LOADING AUDIT TRAIL" />}>
                <ErrorBoundary><AuditTrail /></ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'blockchain' && (
              <Suspense fallback={<PageLoader label="LOADING BLOCKCHAIN" />}>
                <ErrorBoundary><BlockchainDashboard /></ErrorBoundary>
              </Suspense>
            )}

            <footer className="fixed bottom-0 left-0 w-full py-6 text-center z-40 pointer-events-none">
              <p className="text-[10px] text-[#6FFAFF]/40 font-[Inter] uppercase tracking-[0.3em]">
                DETECTRA – The Intelligence Layer of India's Financial System
              </p>
            </footer>
          </main>
        </>
      )}
    </div>
  );
}

export default App;
