/**
 * API Client for Real Transaction Analysis Backend
 * Connects to Python Flask server serving actual pipeline results
 * NO MOCK DATA - All errors are surfaced to the user
 */

import type {
    PipelineExecuteResponse,
    PipelineStatusResponse,
    PipelineOutputsResponse
} from '../types';

const API_BASE_URL = 'http://localhost:5001';

export async function uploadLimit(signal: AbortSignal): Promise<number | null> {
    const response = await fetch(API_BASE_URL + '/health', { signal, cache: 'no-store' });
    if (!response.ok) return null;
    const { maxUploadBytes } = await response.json();
    return Number.isSafeInteger(maxUploadBytes) && maxUploadBytes > 0 ? maxUploadBytes : null;
}

export async function uploadFile(file: File): Promise<PipelineExecuteResponse> {
    try {
        // Validate file
        if (!file.name.toLowerCase().endsWith('.csv')) {
            throw new Error('Only CSV files are supported');
        }

        const formData = new FormData();
        formData.append('file', file);

        // Call the real backend upload endpoint
        const response = await fetch(`${API_BASE_URL}/upload`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ error: response.statusText }));
            throw new Error(errorData.error || `Upload failed: ${response.statusText}`);
        }

        const data = await response.json();

        return {
            jobId: data.jobId,
            status: data.status,
            message: data.message
        };

    } catch (error) {
        console.error('Upload error:', error);
        throw error;
    }
}

/**
 * Poll pipeline status
 * For pre-run pipeline, immediately returns complete status
 */
export async function pollStatus(
    jobId: string,
    onProgress?: (status: PipelineStatusResponse) => void
): Promise<PipelineStatusResponse> {
    try {
        let isComplete = false;
        let finalStatus: PipelineStatusResponse | null = null;

        while (!isComplete) {
            const response = await fetch(`${API_BASE_URL}/status/${jobId}`);

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({ error: response.statusText }));
                throw new Error(errorData.error || `Failed to fetch status: ${response.statusText}`);
            }

            const status = await response.json() as PipelineStatusResponse;

            if (onProgress) {
                onProgress(status);
            }

            if (status.status === 'complete' || status.status === 'error') {
                isComplete = true;
                finalStatus = status;
                if (status.status === 'error') {
                    throw new Error(status.error || 'Pipeline execution failed');
                }
            } else {
                await sleep(1000); // Poll every 1 second
            }
        }

        return finalStatus!;

    } catch (error) {
        console.error('Status polling error:', error);
        throw error;
    }
}

/**
 * Fetch pipeline outputs (graph data)
 */
export async function fetchOutputs(jobId: string): Promise<PipelineOutputsResponse> {
    try {
        const response = await fetch(`${API_BASE_URL}/process?jobId=${encodeURIComponent(jobId)}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ error: response.statusText }));
            throw new Error(errorData.error || `Failed to fetch outputs: ${response.statusText}`);
        }

        const data = await response.json();

        return {
            nodes: data.nodes,
            edges: data.edges,
            chains: data.chains,
            metadata: data.metadata
        };

    } catch (error) {
        console.error('Fetch outputs error:', error);
        throw error;
    }
}

/**
 * Get detailed information for a specific chain
 */
export async function getChainDetails(chainId: number) {
    try {
        const response = await fetch(`${API_BASE_URL}/chain/${chainId}`);

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ error: response.statusText }));
            throw new Error(errorData.error || `Failed to fetch chain details: ${response.statusText}`);
        }

        return response.json();

    } catch (error) {
        console.error('Get chain details error:', error);
        throw error;
    }
}

/**
 * Get Markov steady-state details for an account
 */
export async function getAccountDetails(accountId: string) {
    try {
        const response = await fetch(`${API_BASE_URL}/account/${accountId}`);

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ error: response.statusText }));
            throw new Error(errorData.error || `Failed to fetch account details: ${response.statusText}`);
        }

        return response.json();

    } catch (error) {
        console.error('Get account details error:', error);
        throw error;
    }
}

/**
 * Get overall pipeline statistics
 */
export async function getStatistics() {
    try {
        const response = await fetch(`${API_BASE_URL}/statistics`);

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({ error: response.statusText }));
            throw new Error(errorData.error || `Failed to fetch statistics: ${response.statusText}`);
        }

        return response.json();

    } catch (error) {
        console.error('Get statistics error:', error);
        throw error;
    }
}

/**
 * Sleep utility
 */
function sleep(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
}
