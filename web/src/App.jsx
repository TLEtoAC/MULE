import React, { Suspense } from 'react';
import Navbar from './components/layout/Navbar';
import Hero from './components/sections/Hero';
import SystemOverview from './components/sections/SystemOverview';
import Workspace from './features/Workspace';
import StaffLogin from './features/auth/StaffLogin';

import CustomCursor from './components/ui/CustomCursor';
import Preloader from './components/ui/Preloader';
import { AnimatePresence } from 'framer-motion';
import { useAudioSystem } from './hooks/useAudioSystem';
import SonarRipple from './components/ui/SonarRipple';
import BiometricGate from './components/ui/BiometricGate';
import ErrorBoundary from './features/transaction-analysis/components/ErrorBoundary';

const TransactionAnalysis = React.lazy(() => import('./features/transaction-analysis/components/TransactionAnalysis'));
const SARInvestigation = React.lazy(() => import('./features/sar/SARInvestigation'));
const AmlDesk = React.lazy(() => import('./features/aml/AmlDesk'));
const Bank = React.lazy(() => import('./features/simulation/Bank'));
const Rbi = React.lazy(() => import('./features/simulation/Rbi'));
const SafetyHub = React.lazy(() => import('./features/safety/SafetyHub'));


function App() {
  const [authenticated, setAuthenticated] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [currentPage, setCurrentPage] = React.useState('home');
  const [run, setRun] = React.useState(() => sessionStorage.getItem('run'));
  const openRun = React.useCallback(id => {
    sessionStorage.setItem('run', id);
    sessionStorage.removeItem('subject');
    setRun(id);
    window.location.hash = 'overview';
  }, []);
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

  // Home is a long page, so start each new section from the top.
  const section = currentPage.split('/')[0];
  React.useEffect(() => { window.scrollTo(0, 0); }, [section]);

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

          <Navbar page={section} ready={!!run} />
          <main>
            <Suspense fallback={<div className="pt-32 text-center">Loading workspace…</div>}>
              <ErrorBoundary key={currentPage}>
                {currentPage === 'home'
                  ? <><Hero /><SystemOverview ready={!!run} /></>
                  : currentPage === 'bank' ? <Bank />
                  : currentPage === 'rbi' ? <Rbi />
                  : currentPage.startsWith('safety')
                  ? <SafetyHub tab={currentPage.split('/')[1]} />
                  : <StaffLogin>{currentPage === 'aml'
                  ? <AmlDesk run={run} />
                  : currentPage === 'analysis' || (run && currentPage === 'network')
                  ? <TransactionAnalysis existing={currentPage === 'network' ? run : null} onReady={openRun} />
                  : run && currentPage === 'sar'
                    ? <SARInvestigation />
                    : <Workspace run={run} review={currentPage === 'review'} />}</StaffLogin>}
              </ErrorBoundary>
            </Suspense>
          </main>
        </>
      )}
    </div>
  );
}

export default App;
