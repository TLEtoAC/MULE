import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import Hero from './components/Hero';
import Dashboard from './components/Dashboard';

function App() {
  const [showDashboard, setShowDashboard] = useState(false);

  return (
    <div className="relative min-h-screen bg-void text-white overflow-x-hidden">
      {/* CRT Scanline Effect */}
      <div className="fixed inset-0 pointer-events-none z-[9999] opacity-[0.03]" 
           style={{ 
             background: 'linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.25) 50%), linear-gradient(90deg, rgba(255, 0, 0, 0.06), rgba(0, 255, 0, 0.02), rgba(0, 0, 255, 0.06))', 
             backgroundSize: '100% 2px, 3px 100%' 
           }}>
      </div>

      {/* Vignette */}
      <div className="fixed inset-0 pointer-events-none z-[9998] bg-[radial-gradient(circle_at_center,transparent_0%,rgba(0,0,0,0.4)_100%)]"></div>

      <AnimatePresence mode="wait">
        {!showDashboard ? (
          <Hero key="hero" onStartScan={() => setShowDashboard(true)} />
        ) : (
          <Dashboard key="dashboard" onBack={() => setShowDashboard(false)} />
        )}
      </AnimatePresence>

      {/* Brand Footer */}
      <footer className="fixed bottom-0 left-0 w-full py-6 text-center z-40 pointer-events-none">
        <p className="text-[10px] text-cyan/40 font-main uppercase tracking-[0.3em]">
          DETECTRA – The Intelligence Layer of India's Financial System
        </p>
      </footer>
    </div>
  );
}

export default App;
