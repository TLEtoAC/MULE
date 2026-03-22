import React from 'react';
import { motion } from 'framer-motion';

/**
 * Shared page wrapper matching the home screen aesthetic.
 * Props: title, subtitle, badge (optional label above title), children
 */
export default function PageShell({ title, titleHighlight, subtitle, badge, children }) {
  return (
    <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        className="mb-10"
      >
        {badge && (
          <div className="flex items-center gap-3 mb-3">
            <div className="w-8 h-[2px] bg-[#6FFAFF]" />
            <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">{badge}</span>
          </div>
        )}
        <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
          {title}{titleHighlight && <> <span className="text-[#6FFAFF]">{titleHighlight}</span></>}
        </h1>
        {subtitle && (
          <p className="text-sm text-gray-500 mt-2 max-w-2xl">{subtitle}</p>
        )}
      </motion.div>
      {children}
    </div>
  );
}
