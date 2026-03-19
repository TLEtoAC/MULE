import React from 'react';
import { motion } from 'framer-motion';
import { Scan, Eye } from 'lucide-react';

export default function Hero({ onStartScan }) {
  return (
    <section className="relative w-full h-screen flex flex-col justify-end overflow-hidden">
      {/* Background Gradient */}
      <div className="absolute inset-0 z-0 bg-gradient-to-b from-void via-void/95 to-void"></div>
      
      {/* Animated Grid Background */}
      <div className="absolute inset-0 z-0 opacity-10">
        <div className="absolute inset-0" style={{
          backgroundImage: 'linear-gradient(cyan 1px, transparent 1px), linear-gradient(90deg, cyan 1px, transparent 1px)',
          backgroundSize: '50px 50px'
        }}></div>
      </div>

      {/* Main Content */}
      <div className="relative z-10 w-full max-w-[1400px] mx-auto px-6 pb-[20vh] flex flex-col items-center text-center justify-end h-full">
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 1.5, ease: 'easeOut' }}
          className="relative z-10"
        >
          <motion.div
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1.5, delay: 0.3, ease: 'easeOut' }}
            className="mb-8 space-y-6"
          >
            <div className="relative group cursor-default">
              <h1
                className="relative z-10 text-6xl md:text-[9rem] font-bold tracking-tight text-white font-display leading-[0.8] mb-4"
                style={{ textShadow: '0 0 20px rgba(111, 250, 255, 0.6), 0 0 40px rgba(111, 250, 255, 0.4)' }}
              >
                DETECTRA
              </h1>
            </div>

            <div className="flex flex-col items-center justify-center gap-2 opacity-90 mb-2">
              <p className="text-xl md:text-2xl text-white font-display tracking-[0.1em] font-light">
                AI Mule Detection Network
              </p>
              <p className="text-2xl md:text-4xl text-gray-300 font-display tracking-[0.05em] font-medium mt-2">
                The Brain of Financial Security
              </p>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1, delay: 0.6 }}
            className="flex flex-col md:flex-row items-center justify-center gap-8 mb-1 mt-10"
          >
            <button 
              onClick={onStartScan}
              className="group relative px-10 py-4 bg-cyan/5 backdrop-blur-xl border border-cyan/30 text-cyan font-bold uppercase tracking-[0.25em] hover:bg-cyan hover:text-black transition-all duration-300 rounded-sm overflow-hidden min-w-[240px]"
            >
              <span className="relative z-10 flex items-center justify-center gap-3 text-sm drop-shadow-[0_0_8px_rgba(111,250,255,0.8)]">
                <Scan size={16} /> Start Analysis
              </span>
              <div className="absolute inset-0 bg-cyan transform scale-x-0 group-hover:scale-x-100 transition-transform origin-left duration-300 z-0"></div>
            </button>

            <button className="group px-10 py-4 bg-black/40 backdrop-blur-xl border border-white/10 text-white font-bold uppercase tracking-[0.25em] hover:bg-white/10 hover:border-white/30 transition-all duration-300 rounded-sm min-w-[240px] flex items-center justify-center gap-3 text-sm">
              <Eye size={16} /> View System
            </button>
          </motion.div>
        </motion.div>
      </div>

      {/* Scroll Indicator */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 1, duration: 1 }}
        className="absolute bottom-12 left-1/2 transform -translate-x-1/2 flex flex-col items-center gap-3 z-50 pointer-events-none"
      >
        <div className="relative group">
          <div className="absolute inset-0 bg-cyan blur-xl opacity-20 group-hover:opacity-40 transition-opacity duration-500 rounded-full"></div>
          <div className="relative w-[36px] h-[64px] rounded-full bg-black/40 backdrop-blur-md border border-white/10 shadow-[0_0_20px_rgba(111,250,255,0.15)] flex justify-center p-2 box-border">
            <motion.div
              animate={{ y: [0, 28, 0], opacity: [1, 0, 0] }}
              transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
              className="w-1.5 h-2.5 bg-gradient-to-b from-cyan to-transparent rounded-full shadow-[0_0_10px_#6FFAFF]"
            />
          </div>
        </div>
        <motion.span
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 3, repeat: Infinity }}
          className="text-[9px] text-cyan uppercase tracking-[0.4em] font-display font-medium"
        >
          Scroll to Access
        </motion.span>
      </motion.div>
    </section>
  );
}
