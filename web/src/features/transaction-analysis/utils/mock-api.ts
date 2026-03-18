// Mock API for development/testing (remove when real backend is ready)
import type {
    PipelineExecuteResponse,
    PipelineStatusResponse,
    PipelineOutputsResponse
} from '../types';

/**
 * Mock implementation of uploadFile for development
 * Replace with real API call when backend is ready
 */
export async function mockUploadFile(file: File): Promise<PipelineExecuteResponse> {
    await sleep(500);

    return {
        jobId: `job_${Date.now()}`,
        status: 'queued',
        message: 'File uploaded successfully'
    };
}

/**
 * Mock implementation of pollStatus for development
 */
export async function mockPollStatus(
    jobId: string,
    onProgress?: (status: PipelineStatusResponse) => void
): Promise<PipelineStatusResponse> {
    const stages = ['markov', 'bfs', 'bglr'] as const;

    for (let i = 0; i < stages.length; i++) {
        const currentStage = stages[i];

        // Simulate stage execution
        for (let progress = 0; progress <= 100; progress += 20) {
            await sleep(500);

            const status: PipelineStatusResponse = {
                jobId,
                status: 'running',
                currentStage,
                stages: {
                    markov: getStageStatus('markov', i, currentStage, progress),
                    bfs: getStageStatus('bfs', i, currentStage, progress),
                    bglr: getStageStatus('bglr', i, currentStage, progress)
                }
            };

            onProgress?.(status);
        }
    }

    // Final complete status
    const completeStatus: PipelineStatusResponse = {
        jobId,
        status: 'complete',
        currentStage: null,
        stages: {
            markov: { status: 'complete', progress: 100, message: 'Completed', startTime: Date.now() - 15000, endTime: Date.now() - 10000 },
            bfs: { status: 'complete', progress: 100, message: 'Completed', startTime: Date.now() - 10000, endTime: Date.now() - 5000 },
            bglr: { status: 'complete', progress: 100, message: 'Completed', startTime: Date.now() - 5000, endTime: Date.now() }
        }
    };

    onProgress?.(completeStatus);
    return completeStatus;
}

/**
 * Mock implementation of fetchOutputs for development
 */
export async function mockFetchOutputs(jobId: string): Promise<PipelineOutputsResponse> {
    await sleep(500);

    // Generate sample CSV data
    const markovData = generateMarkovCSV();
    const bfsPathsData = generateBFSPathsCSV();
    const chainSummaryData = generateChainSummaryCSV();
    const chainClustersData = generateChainClustersCSV();
    const muleChainData = generateMuleChainCSV();

    return {
        jobId,
        files: {
            markovSteadyStates: markovData,
            bfsTransactionPaths: bfsPathsData,
            bfsChainSummary: chainSummaryData,
            chainClusters: chainClustersData,
            confirmedMuleChains: muleChainData
        }
    };
}

// Helper functions

function getStageStatus(
    stageName: 'markov' | 'bfs' | 'bglr',
    currentIndex: number,
    currentStage: string,
    progress: number
) {
    const stageIndex = ['markov', 'bfs', 'bglr'].indexOf(stageName);

    if (stageIndex < currentIndex) {
        return {
            status: 'complete' as const,
            progress: 100,
            message: 'Completed',
            startTime: Date.now() - 10000,
            endTime: Date.now() - 5000
        };
    } else if (stageName === currentStage) {
        return {
            status: 'running' as const,
            progress,
            message: getStageMessage(stageName, progress),
            startTime: Date.now() - 2000,
            endTime: null
        };
    } else {
        return {
            status: 'pending' as const,
            progress: 0,
            message: 'Waiting...',
            startTime: null,
            endTime: null
        };
    }
}

function getStageMessage(stage: string, progress: number): string {
    const messages = {
        markov: ['Computing anomaly scores...', 'Analyzing transaction patterns...', 'Finalizing Markov states...'],
        bfs: ['Tracing transaction chains...', 'Building graph structure...', 'Identifying suspicious paths...'],
        bglr: ['Training GNN model...', 'Clustering chains...', 'Scoring mule accounts...']
    };

    const stageMessages = messages[stage as keyof typeof messages] || ['Processing...'];
    const index = Math.floor((progress / 100) * stageMessages.length);
    return stageMessages[Math.min(index, stageMessages.length - 1)];
}

function generateMarkovCSV(): string {
    const rows = ['account_id,ground_truth_label,pi_S1,pi_S2,pi_S3,pi_S4,pi_S5,anomaly_score'];

    for (let i = 1; i <= 20; i++) {
        const isMule = i > 15;
        const anomalyScore = isMule ? 0.7 + Math.random() * 0.3 : Math.random() * 0.4;
        rows.push(`ACC${String(i).padStart(3, '0')},${isMule ? 1 : 0},0.2,0.2,0.2,0.2,0.2,${anomalyScore.toFixed(3)}`);
    }

    return rows.join('\n');
}

function generateBFSPathsCSV(): string {
    const rows = ['chain_id,hop,source,destination,source_role,dest_role,elapsed_time,amount,source_anomaly,dest_anomaly'];

    // Generate 3 chains
    for (let chain = 1; chain <= 3; chain++) {
        const chainId = `CHAIN_${chain}`;
        const startNode = chain * 5;

        for (let hop = 0; hop < 5; hop++) {
            const source = `ACC${String(startNode + hop).padStart(3, '0')}`;
            const dest = `ACC${String(startNode + hop + 1).padStart(3, '0')}`;
            const amount = 1000 + Math.random() * 5000;
            const elapsed = hop * 3600;

            rows.push(`${chainId},${hop},${source},${dest},sender,receiver,${elapsed},${amount.toFixed(2)},0.5,0.6`);
        }
    }

    return rows.join('\n');
}

function generateChainSummaryCSV(): string {
    const rows = ['chain_id,seed_node,total_flow,num_transactions,depth,execution_time_span,mule_proportion'];

    for (let i = 1; i <= 3; i++) {
        rows.push(`CHAIN_${i},ACC${String(i * 5).padStart(3, '0')},${(5000 + Math.random() * 10000).toFixed(2)},5,5,18000,${(0.4 + Math.random() * 0.4).toFixed(2)}`);
    }

    return rows.join('\n');
}

function generateChainClustersCSV(): string {
    const rows = ['chain_id,cluster_label'];

    for (let i = 1; i <= 3; i++) {
        rows.push(`CHAIN_${i},${i % 2}`);
    }

    return rows.join('\n');
}

function generateMuleChainCSV(): string {
    const rows = ['chain_id,confirmed_mule_chain,mule_score,cluster_label'];

    // Chain 1 and 3 are confirmed mules
    rows.push('CHAIN_1,1,0.85,0');
    rows.push('CHAIN_2,0,0.35,1');
    rows.push('CHAIN_3,1,0.92,0');

    return rows.join('\n');
}

function sleep(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
}
