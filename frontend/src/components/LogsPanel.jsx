import React, { useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { Terminal } from 'lucide-react';

export default function LogsPanel({ logs }) {
  const logsEndRef = useRef(null);

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  const formatTime = (date) => {
    return date.toLocaleTimeString('en-US', { 
      hour12: false, 
      hour: '2-digit', 
      minute: '2-digit', 
      second: '2-digit' 
    });
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass rounded-lg p-6 h-[500px] flex flex-col"
    >
      <div className="flex items-center gap-2 mb-4">
        <Terminal size={20} className="text-cyan" />
        <h3 className="text-lg font-display font-bold text-cyan">
          Real-Time Logs
        </h3>
      </div>
      
      <div className="flex-1 overflow-y-auto bg-black/40 rounded p-4 font-mono text-xs space-y-1">
        {logs.length === 0 ? (
          <p className="text-gray-500">Waiting for logs...</p>
        ) : (
          logs.map((log, index) => (
            <div 
              key={index} 
              className={`flex gap-2 ${
                log.type === 'error' ? 'text-red-400' : 'text-green-400'
              }`}
            >
              <span className="text-gray-500">[{formatTime(log.timestamp)}]</span>
              <span>{log.message}</span>
            </div>
          ))
        )}
        <div ref={logsEndRef} />
      </div>
    </motion.div>
  );
}
