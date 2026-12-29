// Core data types for transaction graph visualization

export interface GraphData {
    nodes: Node[];
    edges: Edge[];
    metadata: GraphMetadata;
    chains?: any[];
}

export interface Node {
    id: string;
    label: string;
    position: Vector3;
    size: number;
    color: string;
    anomalyScore: number;
    external?: boolean;
    transactionCount: number;
    inflowOutflowRatio: number;
    totalInflow: number;
    totalOutflow: number;
    isMule: boolean;
    isSeedMule?: boolean;
    role?: string;
    hopDepth?: number;
    chains?: number[];
}

export interface Edge {
    id: string;
    source: string;
    target: string;
    weight: number;
    timestamp: number;
    isSuspicious: boolean;
    color: string;
    chainId?: number;
    step?: number;
    txCount?: number;
    avgAmount?: number;
    hoursSincePrev?: number;
}

export interface GraphMetadata {
    totalNodes: number;
    totalEdges: number;
    suspiciousEdges: number;
    dateRange: [number, number];
    maxTransactionAmount: number;
}

export interface Vector3 {
    x: number;
    y: number;
    z: number;
}

export type FilterMode = 'all' | 'suspicious-only';

export interface HoveredElement {
    type: 'node' | 'edge';
    data: Node | Edge;
    screenPosition: [number, number];
}

// Pipeline types
export interface PipelineStatus {
    currentStage: 'markov' | 'bfs' | 'bglr' | 'complete' | 'error';
    stages: {
        markov: StageStatus;
        bfs: StageStatus;
        bglr: StageStatus;
        results?: StageStatus;
    };
    startTime: number;
    estimatedCompletion: number | null;
}

export interface StageStatus {
    status: 'pending' | 'running' | 'complete' | 'error';
    progress: number;
    message: string;
    startTime: number | null;
    endTime: number | null;
}

export interface PipelineOutputs {
    markovSteadyStates: string;
    bfsTransactionPaths: string;
    bfsChainSummary: string;
    chainClusters: string;
    confirmedMuleChains: string;
}

// CSV data types
export interface TransactionRow {
    sender: string;
    receiver: string;
    amount: number;
    timestamp: string;
}

export interface MarkovRow {
    account_id: string;
    ground_truth_label?: number;
    pi_S1: number;
    pi_S2: number;
    pi_S3: number;
    pi_S4: number;
    pi_S5: number;
    anomaly_score: number;
}

export interface BFSPathRow {
    chain_id: string;
    hop: number;
    source: string;
    destination: string;
    source_role: string;
    dest_role: string;
    elapsed_time: number;
    amount: number;
    source_anomaly: number;
    dest_anomaly: number;
}

export interface ChainSummaryRow {
    chain_id: string;
    seed_node: string;
    total_flow: number;
    num_transactions: number;
    depth: number;
    execution_time_span: number;
    mule_proportion: number;
}

export interface MuleChainRow {
    chain_id: string;
    confirmed_mule_chain: number;
    mule_score: number;
    cluster_label: number;
}

export interface ParsedData {
    markovData: MarkovRow[];
    bfsPathsData: BFSPathRow[];
    chainSummaryData: ChainSummaryRow[];
    muleChainData: MuleChainRow[];
}

// File validation types
export interface FileValidationResult {
    columns?: { selected: string[]; ignored: number };
    valid: boolean;
    errors: string[];
    warnings: string[];
}

// API types
export interface PipelineExecuteRequest {
    file: File;
}

export interface PipelineExecuteResponse {
    jobId: string;
    status: 'queued' | 'running' | 'complete' | 'error';
    message: string;
}

export interface PipelineStatusResponse {
    jobId: string;
    status: 'queued' | 'running' | 'complete' | 'error';
    currentStage: 'markov' | 'bfs' | 'bglr' | null;
    stages: {
        markov: StageStatus;
        bfs: StageStatus;
        bglr: StageStatus;
        results?: StageStatus;
    };
    outputs?: PipelineOutputs;
    error?: string;
}

export interface PipelineOutputsResponse {
    nodes: any[];
    edges: any[];
    chains: any[];
    metadata: any;
}

// Component prop types
export interface Transaction {
    id: string;
    type: 'incoming' | 'outgoing';
    counterparty: string;
    amount: number;
    timestamp: number;
    isSuspicious: boolean;
}

export interface ForceConfig {
    repulsionStrength: number;
    attractionStrength: number;
    centerStrength: number;
    damping: number;
    minDistance: number;
}

export interface ErrorLog {
    timestamp: number;
    category: 'upload' | 'pipeline' | 'visualization' | 'interaction';
    severity: 'warning' | 'error' | 'critical';
    message: string;
    stack?: string;
    context: Record<string, any>;
}
