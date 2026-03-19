import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import ForceGraph2D from 'react-force-graph-2d';

export default function GraphView({ data, searchQuery }) {
  const graphRef = useRef();
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [selectedNode, setSelectedNode] = useState(null);
  const [filterMule, setFilterMule] = useState(null);

  useEffect(() => {
    if (!data || !data.graph) return;

    // Transform data for force graph
    const nodes = data.graph.nodes.map(node => ({
      id: node.id,
      label: node.label,
      isMule: node.is_mule,
      inflow: node.inflow || 0,
      outflow: node.outflow || 0,
      connections: node.connections || 0,
      anomalyScore: node.anomaly_score || 0
    }));

    const links = data.graph.edges.map(edge => ({
      source: edge.source,
      target: edge.target,
      amount: edge.amount || 0,
      txCount: edge.tx_count || 1
    }));

    setGraphData({ nodes, links });
  }, [data]);

  useEffect(() => {
    if (!searchQuery || !graphRef.current) return;

    const node = graphData.nodes.find(n => n.id === searchQuery);
    if (node) {
      graphRef.current.centerAt(node.x, node.y, 1000);
      graphRef.current.zoom(3, 1000);
      setSelectedNode(node);
    }
  }, [searchQuery, graphData]);

  const getNodeColor = (node) => {
    if (selectedNode && node.id === selectedNode.id) {
      return '#FFFF00'; // Yellow for selected
    }
    if (filterMule === 'mule' && !node.isMule) return '#333333';
    if (filterMule === 'normal' && node.isMule) return '#333333';
    return node.isMule ? '#FF4444' : '#44FF44';
  };

  const getNodeSize = (node) => {
    if (selectedNode && node.id === selectedNode.id) return 8;
    return 4 + (node.connections * 0.5);
  };

  const handleNodeClick = (node) => {
    setSelectedNode(node);
    graphRef.current.centerAt(node.x, node.y, 1000);
    graphRef.current.zoom(3, 1000);
  };

  const handleNodeHover = (node) => {
    if (node) {
      document.body.style.cursor = 'pointer';
    } else {
      document.body.style.cursor = 'default';
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className="glass rounded-lg p-6"
    >
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-display font-bold text-cyan">
          Transaction Network Graph
        </h3>
        <div className="flex gap-2">
          <button
            onClick={() => setFilterMule(filterMule === 'mule' ? null : 'mule')}
            className={`px-3 py-1 text-xs rounded ${
              filterMule === 'mule' 
                ? 'bg-red-500 text-white' 
                : 'bg-white/10 text-gray-400 hover:bg-white/20'
            }`}
          >
            Mule Only
          </button>
          <button
            onClick={() => setFilterMule(filterMule === 'normal' ? null : 'normal')}
            className={`px-3 py-1 text-xs rounded ${
              filterMule === 'normal' 
                ? 'bg-green-500 text-white' 
                : 'bg-white/10 text-gray-400 hover:bg-white/20'
            }`}
          >
            Normal Only
          </button>
        </div>
      </div>

      <div className="relative bg-black/40 rounded overflow-hidden" style={{ height: '500px' }}>
        <ForceGraph2D
          ref={graphRef}
          graphData={graphData}
          nodeLabel={node => `
            <div style="background: rgba(0,0,0,0.9); padding: 8px; border-radius: 4px; border: 1px solid #6FFAFF;">
              <div style="color: #6FFAFF; font-weight: bold; margin-bottom: 4px;">${node.id}</div>
              <div style="color: white; font-size: 12px;">
                <div>Type: ${node.isMule ? 'Mule' : 'Normal'}</div>
                <div>Inflow: $${node.inflow.toLocaleString()}</div>
                <div>Outflow: $${node.outflow.toLocaleString()}</div>
                <div>Connections: ${node.connections}</div>
                <div>Anomaly: ${(node.anomalyScore * 100).toFixed(1)}%</div>
              </div>
            </div>
          `}
          nodeColor={getNodeColor}
          nodeVal={getNodeSize}
          linkColor={() => 'rgba(111, 250, 255, 0.2)'}
          linkWidth={link => Math.log(link.amount + 1) * 0.5}
          linkDirectionalArrowLength={3}
          linkDirectionalArrowRelPos={1}
          onNodeClick={handleNodeClick}
          onNodeHover={handleNodeHover}
          backgroundColor="rgba(0,0,0,0)"
          cooldownTicks={100}
          d3AlphaDecay={0.02}
          d3VelocityDecay={0.3}
        />
      </div>

      {selectedNode && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-4 p-4 bg-white/5 rounded border border-cyan/30"
        >
          <h4 className="text-cyan font-display font-bold mb-2">
            Account: {selectedNode.id}
          </h4>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-gray-400">Type</p>
              <p className={`font-bold ${selectedNode.isMule ? 'text-red-400' : 'text-green-400'}`}>
                {selectedNode.isMule ? 'Mule Account' : 'Normal Account'}
              </p>
            </div>
            <div>
              <p className="text-gray-400">Anomaly Score</p>
              <p className="font-bold text-white">
                {(selectedNode.anomalyScore * 100).toFixed(2)}%
              </p>
            </div>
            <div>
              <p className="text-gray-400">Inflow</p>
              <p className="font-bold text-green-400">
                ${selectedNode.inflow.toLocaleString()}
              </p>
            </div>
            <div>
              <p className="text-gray-400">Outflow</p>
              <p className="font-bold text-red-400">
                ${selectedNode.outflow.toLocaleString()}
              </p>
            </div>
            <div>
              <p className="text-gray-400">Connections</p>
              <p className="font-bold text-white">{selectedNode.connections}</p>
            </div>
            <div>
              <p className="text-gray-400">Net Flow</p>
              <p className="font-bold text-white">
                ${(selectedNode.inflow - selectedNode.outflow).toLocaleString()}
              </p>
            </div>
          </div>
        </motion.div>
      )}

      <div className="mt-4 flex items-center gap-4 text-xs">
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-red-500"></div>
          <span className="text-gray-400">Mule Account</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-green-500"></div>
          <span className="text-gray-400">Normal Account</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-yellow-500"></div>
          <span className="text-gray-400">Selected</span>
        </div>
      </div>
    </motion.div>
  );
}
