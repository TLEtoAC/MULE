import React from 'react';
import { motion } from 'framer-motion';

export default function StatCard({ label, value, sub, color = '#6FFAFF', delay = 0, icon }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay }}
      className="relative bg-black/40 border border-white/10 rounded-2xl p-5 overflow-hidden group hover:border-[#6FFAFF]/30 transition-all duration-300"
    >
      <div className="absolute top-0 right-0 w-24 h-24 rounded-full blur-3xl opacity-0 group-hover:opacity-20 transition-opacity duration-500"
        style={{ background: color }} />
      {icon && <div className="mb-3 text-[#6FFAFF]/60">{icon}</div>}
      <div className="text-[10px] uppercase tracking-[0.25em] text-gray-500 mb-1">{label}</div>
      <div className="text-2xl font-[Rajdhani] font-bold" style={{ color }}>{value}</div>
      {sub && <div className="text-[11px] text-gray-600 mt-1">{sub}</div>}
    </motion.div>
  );
}
