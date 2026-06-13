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

const TransactionAnalysis = React.lazy(() => import('./features/transaction-analysis/components/TransactionAnalysis'));
const SARInvestigation = React.lazy(() => import('./features/sar/SARInvestigation'));
const SpiralVerification = React.lazy(() => import('./features/spiral/SpiralVerification'));

function App() {
  const [authenticated, setAuthenticated] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [currentPage, setCurrentPage] = React.useState('home');
  // const { initAudio, playClick, playHover } = useAudioSystem();

  // Listen for hash changes
  React.useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.slice(1);
      setCurrentPage(hash || 'home');
    };

    window.addEventListener('hashchange', handleHashChange);
    handleHashChange(); // Check initial hash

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
          {/* CRT Scanline Effect */}
          <div className="fixed inset-0 pointer-events-none z-[9999] opacity-[0.03]" style={{ background: 'linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.25) 50%), linear-gradient(90deg, rgba(255, 0, 0, 0.06), rgba(0, 255, 0, 0.02), rgba(0, 0, 255, 0.06))', backgroundSize: '100% 2px, 3px 100%' }}></div>

          {/* Vignette */}
          <div className="fixed inset-0 pointer-events-none z-[9998] bg-[radial-gradient(circle_at_center,transparent_0%,rgba(0,0,0,0.4)_100%)]"></div>

          <Navbar />

          <main>
            {currentPage === 'home' && (
              <>
                <Suspense fallback={<div className="h-screen w-full flex items-center justify-center text-[#6FFAFF]">INITIALIZING...</div>}>
                  <Hero />
                </Suspense>

                <Suspense fallback={null}>
                  <SystemOverview />
                </Suspense>
              </>
            )}

            {currentPage === 'analysis' && (
              <Suspense fallback={<div className="h-screen w-full flex items-center justify-center text-[#6FFAFF]">LOADING ANALYSIS...</div>}>
                <ErrorBoundary>
                  <TransactionAnalysis />
                </ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'sar' && (
              <Suspense fallback={<div className="h-screen w-full flex items-center justify-center text-[#6FFAFF]">LOADING SAR ENGINE...</div>}>
                <ErrorBoundary>
                  <SARInvestigation />
                </ErrorBoundary>
              </Suspense>
            )}

            {currentPage === 'spiral' && (
              <Suspense fallback={<div className="h-screen w-full flex items-center justify-center text-[#6FFAFF]">LOADING SPIRAL VERIFICATION...</div>}>
                <ErrorBoundary>
                  <SpiralVerification />
                </ErrorBoundary>
              </Suspense>
            )}

            {/* Brand Footer */}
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
