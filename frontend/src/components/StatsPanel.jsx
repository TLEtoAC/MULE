import React from 'react';
import { motion } from 'framer-motion';
import { TrendingUp, Users, Activity, AlertTriangle } from 'lucide-react';

export default function StatsPanel({ data, stage }) {
  const renderMarkovStats = () => (
    <div className="space-y-4">
      <StatCard
        icon={<Users size={20} />}
        label="Total Accounts"
        value={data.total_accounts || 0}
        color="cyan"
      />
      <StatCard
        icon={<AlertTriangle size={20} />}
        label="Mule Accounts"
        value={data.mule_count || 0}
        color="red"
      />
      <StatCard
        icon={<Users size={20} />}
        label="Normal Accounts"
        value={data.normal_count || 0}
        color="green"
      />
      <StatCard
        icon={<TrendingUp size={20} />}
        label="Accuracy"
        value={`${((data.accuracy || 0) * 100).toFixed(2)}%`}
        color="cyan"
      />
      <StatCard
        icon={<Activity size={20} />}
        label="Precision"
        value={`${((data.precision || 0) * 100).toFixed(2)}%`}
        color="cyan"
      />
      <StatCard
        icon={<Activity size={20} />}
        label="Recall"
        value={`${((data.recall || 0) * 100).toFixed(2)}%`}
        color="cyan"
      />
      <StatCard
        icon={<Activity size={20} />}
        label="F1 Score"
        value={`${((data.f1 || 0) * 100).toFixed(2)}%`}
        color="cyan"
      />
    </div>
  );

  const renderBFSStats = () => (
    <div className="space-y-4">
      <StatCard
        icon={<Activity size={20} />}
        label="Total Chains"
        value={data.total_chains || 0}
        color="cyan"
      />
      <StatCard
        icon={<Users size={20} />}
        label="Accounts in Chains"
        value={data.accounts_count || 0}
        color="cyan"
      />
      <StatCard
        icon={<TrendingUp size={20} />}
        label="Total Flow Amount"
        value={`$${(data.total_flow || 0).toLocaleString()}`}
        color="green"
      />
      <StatCard
        icon={<Activity size={20} />}
        label="Avg Chain Depth"
        value={data.avg_depth?.toFixed(1) || 0}
        color="cyan"
      />
      <StatCard
        icon={<AlertTriangle size={20} />}
        label="Mule Ratio"
        value={`${((data.mule_ratio || 0) * 100).toFixed(1)}%`}
        color="red"
      />
    </div>
  );

  const renderBGLRStats = () => (
    <div className="space-y-4">
      <StatCard
        icon={<AlertTriangle size={20} />}
        label="Confirmed Mule Chains"
        value={data.confirmed_mules || 0}
        color="red"
      />
      <StatCard
        icon={<Activity size={20} />}
        label="Total Clusters"
        value={data.total_clusters || 0}
        color="cyan"
      />
      <StatCard
        icon={<TrendingUp size={20} />}
        label="Detection Rate"
        value={`${((data.detection_rate || 0) * 100).toFixed(2)}%`}
        color="cyan"
      />
      <StatCard
        icon={<Users size={20} />}
        label="False Positives Removed"
        value={data.false_positives_removed || 0}
        color="green"
      />
    </div>
  );

  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      className="glass rounded-lg p-6"
    >
      <h3 className="text-lg font-display font-bold text-cyan mb-4">
        Statistics
      </h3>
      {stage === 'markov' && renderMarkovStats()}
      {stage === 'bfs' && renderBFSStats()}
      {stage === 'bglr' && renderBGLRStats()}
    </motion.div>
  );
}

function StatCard({ icon, label, value, color }) {
  const colorClasses = {
    cyan: 'text-cyan',
    red: 'text-red-400',
    green: 'text-green-400',
  };

  return (
    <div className="flex items-center gap-4 p-4 bg-white/5 rounded border border-white/10 hover:border-cyan/30 transition-colors">
      <div className={`${colorClasses[color]}`}>
        {icon}
      </div>
      <div className="flex-1">
        <p className="text-xs text-gray-400 uppercase tracking-wider">{label}</p>
        <p className="text-xl font-display font-bold text-white mt-1">{value}</p>
      </div>
    </div>
  );
}
