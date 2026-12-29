// 3D graph canvas component
import React, { useState, useMemo } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, PerspectiveCamera } from '@react-three/drei';
import NodeRenderer from './NodeRenderer';
import EdgeRenderer, {PaymentDirections} from './EdgeRenderer';
import { filterGraphData } from '../utils/graph-builder';
import type { GraphData, FilterMode, HoveredElement, Edge } from '../types';

interface GraphCanvasProps {
    graphData: GraphData;
    selectedNode: string | null;
    hoveredElement: HoveredElement | null;
    filterMode: FilterMode;
    onNodeClick: (nodeId: string) => void;
    onNodeHover: (nodeId: string | null) => void;
    onEdgeHover: (edge: Edge | null) => void;
}

export default function GraphCanvas({
    graphData,
    selectedNode,
    hoveredElement,
    filterMode,
    onNodeClick,
    onNodeHover,
    onEdgeHover
}: GraphCanvasProps) {
    const [playing, setPlaying] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    // Apply filtering based on filterMode
    const filteredGraphData = useMemo(() => {
        return filterGraphData(graphData, filterMode);
    }, [graphData, filterMode]);

    const hoveredNode = hoveredElement?.type === 'node' ? (hoveredElement.data as any).id : null;
    const hoveredEdge = hoveredElement?.type === 'edge' ? (hoveredElement.data as Edge) : null;

    return (
        <div className="w-full h-full">
            <Canvas
                gl={{ antialias: true, alpha: false }}
                dpr={[1, 2]}
                style={{ background: '#0a0a0a' }}
            >
                <PerspectiveCamera makeDefault position={[0, 0, 500]} fov={60} />

                {/* Lighting */}
                <ambientLight intensity={0.4} />
                <directionalLight position={[10, 10, 5]} intensity={0.8} />
                <directionalLight position={[-10, -10, -5]} intensity={0.3} />

                {/* Graph elements */}
                <EdgeRenderer
                    edges={filteredGraphData.edges}
                    nodes={filteredGraphData.nodes}
                    hoveredEdge={hoveredEdge}
                    onEdgeHover={onEdgeHover}
                />

                {playing && <PaymentDirections edges={filteredGraphData.edges} nodes={filteredGraphData.nodes} selected={selectedNode} />}
                <NodeRenderer
                    nodes={filteredGraphData.nodes}
                    selectedNode={selectedNode}
                    hoveredNode={hoveredNode}
                    onNodeClick={onNodeClick}
                    onNodeHover={onNodeHover}
                />

                {/* Camera controls */}
                <OrbitControls
                    enableDamping
                    dampingFactor={0.05}
                    minDistance={50}
                    maxDistance={2000}
                    enablePan
                    enableZoom
                    enableRotate
                />
            </Canvas>
            <button type="button" aria-pressed={playing} onClick={()=>setPlaying(!playing)}
                className="absolute bottom-5 left-4 max-w-[85%] bg-black/90 border border-white/20 rounded-xl text-left text-sm py-3 px-4">
                <span className="text-amber-200">{playing ? 'Pause' : 'Play'} payment direction</span>
                <span className="block text-xs text-gray-300">Example paths · Gold dots move from payer to recipient at illustrative speed.</span>
            </button>
        </div>
    );
}
