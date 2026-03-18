// Graph data construction from parsed CSV outputs
import type {
    ParsedData,
    GraphData,
    Node,
    Edge,
    GraphMetadata,
    Vector3
} from '../types';

/**
 * Build complete graph data structure from parsed pipeline outputs
 */
export function buildGraphData(parsedData: ParsedData): GraphData {
    const nodeMap = buildNodeMap(parsedData);
    const edges = buildEdgeList(parsedData, nodeMap);
    const metadata = buildMetadata(nodeMap, edges);

    return {
        nodes: Array.from(nodeMap.values()),
        edges,
        metadata
    };
}

/**
 * Build node map from unique accounts in transaction data
 */
function buildNodeMap(parsedData: ParsedData): Map<string, Node> {
    const nodeMap = new Map<string, Node>();

    // Extract unique accounts from BFS paths
    for (const row of parsedData.bfsPathsData) {
        if (!nodeMap.has(row.source)) {
            nodeMap.set(row.source, createNode(row.source, parsedData));
        }
        if (!nodeMap.has(row.destination)) {
            nodeMap.set(row.destination, createNode(row.destination, parsedData));
        }
    }

    return nodeMap;
}

/**
 * Create a node with computed metrics
 */
function createNode(accountId: string, parsedData: ParsedData): Node {
    // Get anomaly score from Markov data
    const markovEntry = parsedData.markovData.find(
        m => m.account_id === accountId
    );
    const anomalyScore = markovEntry?.anomaly_score ?? 0;

    // Calculate transaction metrics from BFS paths
    const incomingTxs = parsedData.bfsPathsData.filter(
        p => p.destination === accountId
    );
    const outgoingTxs = parsedData.bfsPathsData.filter(
        p => p.source === accountId
    );

    const totalInflow = incomingTxs.reduce((sum, tx) => sum + tx.amount, 0);
    const totalOutflow = outgoingTxs.reduce((sum, tx) => sum + tx.amount, 0);
    const transactionCount = incomingTxs.length + outgoingTxs.length;
    const inflowOutflowRatio = totalOutflow > 0 ? totalInflow / totalOutflow : totalInflow;

    // Check if node is in confirmed mule chain
    const isMule = parsedData.bfsPathsData.some(path => {
        const isInPath = path.source === accountId || path.destination === accountId;
        const isInMuleChain = parsedData.muleChainData.some(
            mule => mule.chain_id === path.chain_id && mule.confirmed_mule_chain === 1
        );
        return isInPath && isInMuleChain;
    });

    // Calculate node size based on transaction count (sqrt scaling)
    const size = Math.sqrt(transactionCount) * 2 + 5;

    // Determine color based on mule status
    const color = isMule ? '#FF6F6F' : '#6FFAFF';

    return {
        id: accountId,
        label: accountId,
        position: { x: 0, y: 0, z: 0 }, // Will be set by layout algorithm
        size,
        color,
        anomalyScore,
        transactionCount,
        inflowOutflowRatio,
        totalInflow,
        totalOutflow,
        isMule
    };
}

/**
 * Build edge list from transaction paths
 */
function buildEdgeList(
    parsedData: ParsedData,
    nodeMap: Map<string, Node>
): Edge[] {
    const edges: Edge[] = [];
    const muleChainIds = new Set(
        parsedData.muleChainData
            .filter(m => m.confirmed_mule_chain === 1)
            .map(m => m.chain_id)
    );

    for (const row of parsedData.bfsPathsData) {
        // Skip edges with missing nodes (dangling references)
        if (!nodeMap.has(row.source) || !nodeMap.has(row.destination)) {
            continue;
        }

        const isSuspicious = muleChainIds.has(row.chain_id);

        // Calculate edge width based on amount (logarithmic scaling)
        const weight = row.amount;

        edges.push({
            id: `${row.source}-${row.destination}-${row.hop}`,
            source: row.source,
            target: row.destination,
            weight,
            timestamp: row.elapsed_time,
            isSuspicious,
            color: isSuspicious
                ? 'rgba(255, 111, 111, 0.8)'
                : 'rgba(111, 250, 255, 0.3)'
        });
    }

    return edges;
}

/**
 * Build graph metadata
 */
function buildMetadata(
    nodeMap: Map<string, Node>,
    edges: Edge[]
): GraphMetadata {
    const suspiciousEdges = edges.filter(e => e.isSuspicious).length;

    const timestamps = edges.map(e => e.timestamp).filter(t => t > 0);
    const dateRange: [number, number] = timestamps.length > 0
        ? [Math.min(...timestamps), Math.max(...timestamps)]
        : [0, 0];

    const maxTransactionAmount = edges.length > 0
        ? Math.max(...edges.map(e => e.weight))
        : 0;

    return {
        totalNodes: nodeMap.size,
        totalEdges: edges.length,
        suspiciousEdges,
        dateRange,
        maxTransactionAmount
    };
}

/**
 * Filter graph data based on filter mode
 */
export function filterGraphData(
    graphData: GraphData,
    filterMode: 'all' | 'suspicious-only'
): GraphData {
    if (filterMode === 'all') {
        return graphData;
    }

    // Filter to only suspicious edges
    const suspiciousEdges = graphData.edges.filter(e => e.isSuspicious);

    // Get nodes connected to suspicious edges
    const connectedNodeIds = new Set<string>();
    suspiciousEdges.forEach(edge => {
        connectedNodeIds.add(edge.source);
        connectedNodeIds.add(edge.target);
    });

    const filteredNodes = graphData.nodes.filter(n => connectedNodeIds.has(n.id));

    // Update metadata
    const metadata: GraphMetadata = {
        ...graphData.metadata,
        totalNodes: filteredNodes.length,
        totalEdges: suspiciousEdges.length
    };

    return {
        nodes: filteredNodes,
        edges: suspiciousEdges,
        metadata
    };
}
