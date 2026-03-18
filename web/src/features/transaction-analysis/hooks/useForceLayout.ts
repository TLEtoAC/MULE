// React hook for force-directed layout computation using Web Worker
import { useState, useEffect, useCallback } from 'react';
import type { Node, Edge, Vector3 } from '../types';

interface UseForceLayoutResult {
    positions: Map<string, Vector3> | null;
    loading: boolean;
    progress: number;
    error: string | null;
}

export function useForceLayout(
    nodes: Node[],
    edges: Edge[],
    iterations: number = 300
): UseForceLayoutResult {
    const [positions, setPositions] = useState<Map<string, Vector3> | null>(null);
    const [loading, setLoading] = useState(false);
    const [progress, setProgress] = useState(0);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        if (nodes.length === 0) {
            setPositions(new Map());
            return;
        }

        setLoading(true);
        setProgress(0);
        setError(null);

        let worker: Worker | null = null;

        try {
            worker = new Worker('/workers/force-layout.worker.js');

            worker.onmessage = (e) => {
                if (e.data.type === 'progress') {
                    setProgress(e.data.progress);
                } else if (e.data.type === 'complete') {
                    const posMap = new Map<string, Vector3>(e.data.positions);
                    setPositions(posMap);
                    setLoading(false);
                    setProgress(100);
                    worker?.terminate();
                }
            };

            worker.onerror = (err) => {
                setError(`Layout computation failed: ${err.message}`);
                setLoading(false);
                worker?.terminate();
            };

            worker.postMessage({ nodes, edges, iterations });

        } catch (err) {
            setError(
                `Failed to start layout worker: ${err instanceof Error ? err.message : 'Unknown error'}`
            );
            setLoading(false);
        }

        return () => {
            worker?.terminate();
        };
    }, [nodes, edges, iterations]);

    return { positions, loading, progress, error };
}
