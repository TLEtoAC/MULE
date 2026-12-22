// Processing monitor component with real-time status updates
import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import PipelineStageIndicator from './PipelineStageIndicator';
import { pollStatus, fetchOutputs } from '../utils/api-client';
import type { PipelineStatus, PipelineOutputsResponse } from '../types';

interface ProcessingMonitorProps {
    jobId: string;
    onComplete: (outputs: PipelineOutputsResponse) => void;
    onError: (error: Error) => void;
}

export default function ProcessingMonitor({
    jobId,
    onComplete,
    onError
}: ProcessingMonitorProps) {
    const [status, setStatus] = useState<PipelineStatus>({
        currentStage: 'markov',
        stages: {
            markov: { status: 'running', progress: 0, message: 'Computing anomaly scores...', startTime: Date.now(), endTime: null },
            bfs: { status: 'pending', progress: 0, message: 'Waiting...', startTime: null, endTime: null },
            bglr: { status: 'pending', progress: 0, message: 'Waiting...', startTime: null, endTime: null }
        },
        startTime: Date.now(),
        estimatedCompletion: null
    });

    useEffect(() => {
        let cancelled = false;

        const startPolling = async () => {
            try {
                const finalStatus = await pollStatus(jobId, (statusUpdate) => {
                    if (cancelled) return;

                    // Map API response to local state
                    const mappedStatus: PipelineStatus = {
                        currentStage: statusUpdate.currentStage || 'markov',
                        stages: statusUpdate.stages,
                        startTime: status.startTime,
                        estimatedCompletion: null
                    };

                    setStatus(mappedStatus);
                });

                if (cancelled) return;

                if (finalStatus.status === 'complete') {
                    // Fetch output files
                    const outputs = await fetchOutputs(jobId);
                    if (!cancelled) onComplete(outputs);
                } else if (finalStatus.status === 'error') {
                    onError(new Error(finalStatus.error || 'Pipeline processing failed'));
                }
            } catch (error) {
                if (!cancelled) {
                    onError(error instanceof Error ? error : new Error('Unknown error'));
                }
            }
        };

        startPolling();

        return () => {
            cancelled = true;
        };
    }, [jobId, onComplete, onError]);

    const elapsed = Date.now() - status.startTime;
    const elapsedSeconds = Math.floor(elapsed / 1000);

    return (
        <div className="min-h-screen flex items-center justify-center p-8">
            <div className="w-full max-w-3xl">
                <motion.div
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="text-center mb-12"
                >
                    <h1 className="text-4xl font-bold mb-4 text-[#6FFAFF]">
                        Processing Transaction Data
                    </h1>
                    <p className="text-gray-400">
                        Elapsed time: {elapsedSeconds}s
                    </p>
                </motion.div>

                <div className="space-y-4">
                    <PipelineStageIndicator
                        name="markov"
                        displayName="Markov Steady-State Computation"
                        status={status.stages.markov}
                    />
                    <PipelineStageIndicator
                        name="bfs"
                        displayName="N-Hop Deep BFS Tracer"
                        status={status.stages.bfs}
                    />
                    <PipelineStageIndicator
                        name="bglr"
                        displayName="BGLR GNN Pipeline"
                        status={status.stages.bglr}
                    />
                </div>

                <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 0.5 }}
                    className="mt-8 text-center text-sm text-gray-500"
                >
                    <p>This may take several minutes depending on dataset size</p>
                </motion.div>
            </div>
        </div>
    );
}
