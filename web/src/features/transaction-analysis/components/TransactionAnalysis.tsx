// Root component for transaction analysis feature
import React, { useState, useCallback, useMemo } from 'react';
import UploadPage from './UploadPage';
import ProcessingMonitor from './ProcessingMonitor';
import GraphCanvas from './GraphCanvas';
import TooltipOverlay from './TooltipOverlay';
import DetailPanel from './DetailPanel';
import FilterControls from './FilterControls';
const empty: never[] = [];
import { useForceLayout } from '../hooks/useForceLayout';
import { useKeyboardControls } from '../hooks/useKeyboardControls';
import { uploadFile } from '../utils/api-client';
import { parseCSV } from '../utils/csv-parser';
import { buildGraphData } from '../utils/graph-builder';
import type {
    GraphData,
    PipelineOutputs,
    PipelineOutputsResponse,
    FilterMode,
    HoveredElement,
    Node,
    Transaction,
    ParsedData,
    MarkovRow,
    BFSPathRow,
    ChainSummaryRow,
    MuleChainRow
} from '../types';

type ViewState = 'upload' | 'processing' | 'visualization';

export default function TransactionAnalysis({ existing, onReady }: { existing: string | null, onReady: (id: string) => void }) {
    const [jobId, setJobId] = useState(() => existing || sessionStorage.getItem('pendingRun'));
    const [currentView, setCurrentView] = useState<ViewState>(jobId ? 'processing' : 'upload');
    const [error, setError] = useState<string | null>(null);
    const [rawGraphData, setRawGraphData] = useState<GraphData | null>(null);
    const [filterMode, setFilterMode] = useState<FilterMode>('all');
    const [selectedNode, setSelectedNode] = useState<string | null>(null);
    const [selectedChain, setSelectedChain] = useState<number | null>(null);
    const [hoveredElement, setHoveredElement] = useState<HoveredElement | null>(null);
    const [searchQuery, setSearchQuery] = useState<string>('');
    const [searchResult, setSearchResult] = useState<{ found: boolean; isMule: boolean; message: string } | null>(null);

    // Apply layout to graph data
    const graphDataWithLayout = useMemo(() => {
        if (!rawGraphData) return null;
        return rawGraphData;
    }, [rawGraphData]);

    const { positions, loading: layoutLoading } = useForceLayout(
        graphDataWithLayout?.nodes || empty,
        graphDataWithLayout?.edges || empty
    );

    // Update node positions from layout
    const graphData = useMemo(() => {
        if (!graphDataWithLayout || !positions) return null;

        const updatedNodes = graphDataWithLayout.nodes.map(node => ({
            ...node,
            position: positions.get(node.id) || node.position
        }));

        return {
            ...graphDataWithLayout,
            nodes: updatedNodes
        };
    }, [graphDataWithLayout, positions]);

    const handleFileUpload = useCallback(async (file: File) => {
        try {
            setError(null);
            const response = await uploadFile(file);
            sessionStorage.setItem('pendingRun', response.jobId);
            setJobId(response.jobId);
            setCurrentView('processing');
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Upload failed');
        }
    }, []);

    const handleProcessingComplete = useCallback(async (outputs?: PipelineOutputsResponse) => {
        try {
            if (!existing && jobId) {
                sessionStorage.removeItem('pendingRun');
                return onReady(jobId);
            }
            if (!outputs) return;
            // Backend returns pre-processed graph data
            const flagged = new Set(outputs.nodes.filter(n => n.isSeedMule).map(n => n.id));
            // Paths can share a payment. Keep node chain memberships but draw each event once.
            const payments = new Map(outputs.edges.map(e => [e.eventId, e]));
            const graph: GraphData = {
                nodes: outputs.nodes.map(n => {
                    const isMuleNode = n.label === 'mule' || n.label === 1 || n.label === '1' || n.isSeedMule;
                    return {
                        id: n.id,
                        label: n.id,
                        position: { x: Math.random() * 1000 - 500, y: Math.random() * 1000 - 500, z: Math.random() * 1000 - 500 },
                        size: isMuleNode ? 20 : 10,
                        color: isMuleNode ? '#EF4444' : '#6FFAFF',
                        anomalyScore: n.anomalyScore,
                        external: n.label === 'external',
                        transactionCount: 0,
                        inflowOutflowRatio: 0,
                        totalInflow: 0,
                        totalOutflow: 0,
                        isMule: isMuleNode,
                        isSeedMule: n.isSeedMule,
                        role: n.role,
                        hopDepth: n.hopDepth,
                        chains: n.chains
                    };
                }),
                edges: Array.from(payments.values(), e => ({
                    id: String(e.eventId),
                    source: e.source,
                    target: e.target,
                    weight: e.amount,
                    isSuspicious: flagged.has(e.source) || flagged.has(e.target),
                    color: flagged.has(e.source) || flagged.has(e.target) ? '#EF4444' : '#6FFAFF',
                    timestamp: e.firstTxTime,
                    chainId: e.chainId,
                    step: e.step,
                    txCount: e.txCount,
                    avgAmount: e.avgAmount,
                    hoursSincePrev: e.hoursSincePrev
                })),
                chains: outputs.chains,
                metadata: { ...outputs.metadata, totalEdges: payments.size }
            };

            // Compute inflow/outflow for nodes
            const byId = new Map(graph.nodes.map(node => [node.id, node]));

            graph.edges.forEach(edge => {

                const sourceNode = byId.get(edge.source);
                const targetNode = byId.get(edge.target);

                if (sourceNode) { sourceNode.totalOutflow += edge.weight; sourceNode.transactionCount++; }
                if (targetNode) { targetNode.totalInflow += edge.weight; targetNode.transactionCount++; }
            });

            for (const node of graph.nodes) {
                if (node.totalOutflow) node.inflowOutflowRatio = node.totalInflow / node.totalOutflow;
            }
            setRawGraphData(graph);
            setCurrentView('visualization');
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Failed to process pipeline outputs');
        }
    }, [existing, jobId, onReady]);

    const handleProcessingError = useCallback((err: Error) => {
        if (!existing) sessionStorage.removeItem('pendingRun');
        setError(err.message);
        setCurrentView('upload');
    }, [existing]);

    const handleNodeClick = useCallback((nodeId: string) => {
        if (nodeId === selectedNode) {
            setSelectedNode(null);
            setSelectedChain(null);
        } else {
            setSelectedNode(nodeId);
            
            // Set selected chain based on the node's chains
            if (graphData) {
                const node = graphData.nodes.find(n => n.id === nodeId);
                if (node && node.chains && node.chains.length > 0) {
                    setSelectedChain(node.chains[0]);
                } else {
                    setSelectedChain(null);
                }
            } else {
                setSelectedChain(null);
            }
        }
    }, [selectedNode, graphData]);

    const handleCloseDetail = useCallback(() => {
        setSelectedNode(null);
    }, []);

    const handleSearch = useCallback((accountId: string) => {
        if (!graphData || !accountId) return;
        setSearchQuery(accountId);
        
        const node = rawGraphData?.nodes.find(n => n.id === accountId) || graphData.nodes.find(n => n.id === accountId);
        
        if (node) {
            handleNodeClick(node.id);
            const partOfChain = node.chains && node.chains.length > 0;
            setSearchResult({
                found: true,
                isMule: node.isMule || false,
                message: node.isMule ? 'Account flagged for review!' : (partOfChain ? 'On a transaction path' : 'Normal Account')
            });
        } else {
            setSearchResult({
                found: false,
                isMule: false,
                message: 'Account not found'
            });
            setSelectedNode(null);
        }
    }, [graphData, rawGraphData, handleNodeClick]);

    const handleClearSearch = useCallback(() => {
        setSearchQuery('');
        setSearchResult(null);
        setSelectedNode(null);
    }, []);

    // Get transactions for selected node
    const selectedNodeTransactions = useMemo((): Transaction[] => {
        if (!selectedNode || !graphData) return [];

        const transactions: Transaction[] = [];

        graphData.edges.forEach(edge => {
            if (edge.source === selectedNode) {
                transactions.push({
                    id: edge.id,
                    type: 'outgoing',
                    counterparty: edge.target,
                    amount: edge.weight,
                    timestamp: edge.timestamp,
                    isSuspicious: edge.isSuspicious
                });
            } else if (edge.target === selectedNode) {
                transactions.push({
                    id: edge.id,
                    type: 'incoming',
                    counterparty: edge.source,
                    amount: edge.weight,
                    timestamp: edge.timestamp,
                    isSuspicious: edge.isSuspicious
                });
            }
        });

        return transactions;
    }, [selectedNode, graphData]);

    const selectedNodeData = useMemo(() => {
        if (!selectedNode || !graphData) return null;
        return graphData.nodes.find(n => n.id === selectedNode) || null;
    }, [selectedNode, graphData]);

    // Keyboard controls
    useKeyboardControls({
        onFocus: () => {
            // Focus on selected node (future enhancement)
        },
        onReset: () => {
            setSelectedNode(null);
            setFilterMode('all');
        },
        onToggleFilter: () => {
            setFilterMode(filterMode === 'all' ? 'suspicious-only' : 'all');
        }
    });

    // Calculate visible counts for filter controls
    const visibleCounts = useMemo(() => {
        if (!graphData || !rawGraphData) {
            return { nodes: 0, edges: 0, totalNodes: 0, totalEdges: 0 };
        }
        return {
            nodes: graphData.nodes.length,
            edges: graphData.edges.length,
            totalNodes: rawGraphData.nodes.length,
            totalEdges: rawGraphData.edges.length
        };
    }, [graphData, rawGraphData]);

    return (
        <>
            {currentView === 'upload' && (
                <UploadPage
                    onFileUpload={handleFileUpload}
                    isProcessing={false}
                    error={error}
                />
            )}

            {currentView === 'processing' && jobId && (
                <ProcessingMonitor
                    jobId={jobId}
                    existing={!!existing}
                    onComplete={handleProcessingComplete}
                    onError={handleProcessingError}
                />
            )}

            {currentView === 'visualization' && graphData && !layoutLoading && (
                <div className="relative mt-24 w-full h-[calc(100vh-6rem)]">
                    <GraphCanvas
                        graphData={graphData}
                        selectedNode={selectedNode}
                        hoveredElement={hoveredElement}
                        filterMode={filterMode}
                        onNodeClick={handleNodeClick}
                        onNodeHover={(nodeId) => {
                            if (nodeId) {
                                const node = graphData.nodes.find(n => n.id === nodeId);
                                if (node) {
                                    setHoveredElement({
                                        type: 'node',
                                        data: node,
                                        screenPosition: [0, 0] // Will be updated by actual mouse position
                                    });
                                }
                            } else {
                                setHoveredElement(null);
                            }
                        }}
                        onEdgeHover={(edge) => {
                            if (edge) {
                                setHoveredElement({
                                    type: 'edge',
                                    data: edge,
                                    screenPosition: [0, 0]
                                });
                            } else {
                                setHoveredElement(null);
                            }
                        }}
                    />

                    <FilterControls
                        filterMode={filterMode}
                        onFilterChange={setFilterMode}
                        visibleCounts={visibleCounts}
                        onSearch={handleSearch}
                        searchResult={searchResult}
                        onClearSearch={handleClearSearch}
                    />

                    <TooltipOverlay hoveredElement={hoveredElement} />

                    <DetailPanel
                        node={selectedNodeData}
                        transactions={selectedNodeTransactions}
                        onClose={handleCloseDetail}
                    />
                </div>
            )}

            {currentView === 'visualization' && layoutLoading && (
                <div className="w-full h-screen flex items-center justify-center">
                    <div className="text-[#6FFAFF] text-xl">Computing graph layout...</div>
                </div>
            )}
        </>
    );
}
