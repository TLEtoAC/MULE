import React from 'react';
import { motion } from 'framer-motion';
import { CheckCircle, Circle, Loader2 } from 'lucide-react';

export default function PipelineTimeline({ currentStage, status }) {
  const stages = [
    { id: 'markov', label: 'Markov Model', description: 'Anomaly Detection' },
    { id: 'bfs', label: 'BFS Analysis', description: 'Chain Discovery' },
    { id: 'bglr', label: 'BGLR Model', description: 'GNN Classification' }
  ];

  const getStageIcon = (stageId) => {
    const stageStatus = status[stageId];
    
    if (stageStatus === 'completed') {
      return <CheckCircle size={24} className="text-green-400" />;
    } else if (stageStatus === 'running') {
      return <Loader2 size={24} className="text-cyan animate-spin" />;
    } else {
      return <Circle size={24} className="text-gray-600" />;
    }
  };

  return (
    <div className="glass rounded-lg p-6">
      <div className="flex items-center justify-between">
        {stages.map((stage, index) => (
          <React.Fragment key={stage.id}>
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.1 }}
              className={`flex flex-col items-center gap-2 ${
                currentStage === stage.id ? 'scale-110' : ''
              } transition-transform`}
            >
              <div className="relative">
                {getStageIcon(stage.id)}
                {status[stage.id] === 'running' && (
                  <motion.div
                    className="absolute inset-0 rounded-full border-2 border-cyan"
                    animate={{ scale: [1, 1.5], opacity: [1, 0] }}
                    transition={{ duration: 1.5, repeat: Infinity }}
                  />
                )}
              </div>
              <div className="text-center">
                <p className={`font-display font-bold text-sm ${
                  status[stage.id] === 'completed' ? 'text-green-400' :
                  status[stage.id] === 'running' ? 'text-cyan' :
                  'text-gray-400'
                }`}>
                  {stage.label}
                </p>
                <p className="text-xs text-gray-500">{stage.description}</p>
              </div>
            </motion.div>
            
            {index < stages.length - 1 && (
              <div className="flex-1 h-0.5 mx-4 bg-white/10 relative">
                <motion.div
                  className="absolute inset-0 bg-cyan"
                  initial={{ width: '0%' }}
                  animate={{ 
                    width: status[stages[index + 1].id] !== 'idle' ? '100%' : '0%' 
                  }}
                  transition={{ duration: 0.5 }}
                />
              </div>
            )}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}
