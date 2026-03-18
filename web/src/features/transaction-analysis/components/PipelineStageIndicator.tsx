// Pipeline stage indicator component
import React from 'react';
import { motion } from 'framer-motion';
import { CheckCircle, Loader, XCircle, Circle } from 'lucide-react';
import type { StageStatus } from '../types';

interface PipelineStageIndicatorProps {
    name: string;
    displayName: string;
    status: StageStatus;
}

export default function PipelineStageIndicator({
    name,
    displayName,
    status
}: PipelineStageIndicatorProps) {
    const getIcon = () => {
        switch (status.status) {
            case 'complete':
                return <CheckCircle className="w-6 h-6 text-green-400" />;
            case 'running':
                return (
                    <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ duration: 2, repeat: Infinity, ease: 'linear' }}
                    >
                        <Loader className="w-6 h-6 text-[#6FFAFF]" />
                    </motion.div>
                );
            case 'error':
                return <XCircle className="w-6 h-6 text-red-400" />;
            default:
                return <Circle className="w-6 h-6 text-gray-600" />;
        }
    };

    const getStatusColor = () => {
        switch (status.status) {
            case 'complete':
                return 'border-green-400/50 bg-green-400/5';
            case 'running':
                return 'border-[#6FFAFF] bg-[#6FFAFF]/5';
            case 'error':
                return 'border-red-400/50 bg-red-400/5';
            default:
                return 'border-gray-600/50 bg-black/20';
        }
    };

    return (
        <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className={`p-6 rounded-lg border-2 ${getStatusColor()} transition-all duration-300`}
        >
            <div className="flex items-center gap-4">
                {getIcon()}
                <div className="flex-1">
                    <h3 className="text-lg font-semibold text-white">{displayName}</h3>
                    <p className="text-sm text-gray-400 mt-1">{status.message}</p>

                    {status.status === 'running' && (
                        <div className="mt-3 w-full bg-gray-700 rounded-full h-2 overflow-hidden">
                            <motion.div
                                className="h-full bg-[#6FFAFF]"
                                initial={{ width: '0%' }}
                                animate={{ width: `${status.progress}%` }}
                                transition={{ duration: 0.3 }}
                            />
                        </div>
                    )}
                </div>
            </div>

            {status.status === 'complete' && status.endTime && status.startTime && (
                <div className="mt-2 text-xs text-gray-500">
                    Completed in {((status.endTime - status.startTime) / 1000).toFixed(1)}s
                </div>
            )}
        </motion.div>
    );
}
