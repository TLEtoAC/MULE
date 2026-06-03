import React, { useState, useEffect, useRef, useMemo } from 'react';
import { motion } from 'framer-motion';
import { network as netApi } from '../../lib/api';

/**
 * SankeyDiagram — Pure SVG cross-bank money flow visualization.
 * No external D3 dependency — renders SVG paths directly from API data.
 */

const BANK_COLORS = [
    '#6FFAFF', '#FF6F91', '#A78BFA', '#34D399', '#FBBF24',
    '#F87171', '#60A5FA', '#C084FC', '#2DD4BF', '#FB923C',
];

function assignColor(index) {
    return BANK_COLORS[index % BANK_COLORS.length];
}

export default function SankeyDiagram() {
    const [flowData, setFlowData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [hoveredLink, setHoveredLink] = useState(null);
    const svgRef = useRef(null);

    useEffect(() => {
        netApi.crossBankFlow()
            .then(data => {
                setFlowData(data);
                setLoading(false);
            })
            .catch(e => { setError(e.message); setLoading(false); });
    }, []);

    // Parse flow data into sankey-like structure
    const layout = useMemo(() => {
        if (!flowData) return null;

        const flows = flowData.flows || flowData.links || flowData || [];
        if (!Array.isArray(flows) || flows.length === 0) return null;

        // Collect unique bank names
        const bankSet = new Set();
        flows.forEach(f => {
            bankSet.add(f.source || f.from || f.sender_bank);
            bankSet.add(f.target || f.to || f.receiver_bank);
        });
        const bankNames = [...bankSet].filter(Boolean);
        const bankColorMap = {};
        bankNames.forEach((b, i) => { bankColorMap[b] = assignColor(i); });

        // Calculate positions
        const svgW = 800;
        const svgH = Math.max(400, bankNames.length * 60);
        const colW = 160;
        const leftX = 80;
        const rightX = svgW - 80;

        // Source banks (left) and target banks (right)
        const sources = [...new Set(flows.map(f => f.source || f.from || f.sender_bank))].filter(Boolean);
        const targets = [...new Set(flows.map(f => f.target || f.to || f.receiver_bank))].filter(Boolean);

        const srcH = svgH / (sources.length + 1);
        const tgtH = svgH / (targets.length + 1);

        const srcPos = {};
        sources.forEach((s, i) => { srcPos[s] = { x: leftX, y: srcH * (i + 1) }; });
        const tgtPos = {};
        targets.forEach((t, i) => { tgtPos[t] = { x: rightX, y: tgtH * (i + 1) }; });

        // Calculate max flow for scaling
        const maxFlow = Math.max(...flows.map(f => f.value || f.amount || f.count || 1), 1);

        const links = flows.map((f, i) => {
            const src = f.source || f.from || f.sender_bank;
            const tgt = f.target || f.to || f.receiver_bank;
            const val = f.value || f.amount || f.count || 1;
            const thickness = Math.max(2, (val / maxFlow) * 30);

            const s = srcPos[src] || { x: leftX, y: svgH / 2 };
            const t = tgtPos[tgt] || { x: rightX, y: svgH / 2 };
            const midX = (s.x + t.x) / 2;

            return {
                id: i,
                source: src,
                target: tgt,
                value: val,
                thickness,
                path: `M ${s.x + colW / 2} ${s.y} C ${midX} ${s.y}, ${midX} ${t.y}, ${t.x - colW / 2} ${t.y}`,
                color: bankColorMap[src],
            };
        });

        return { svgW, svgH, sources, targets, srcPos, tgtPos, links, bankColorMap, colW, maxFlow };
    }, [flowData]);

    return (
        <div className="min-h-screen pt-28 pb-20 px-4 md:px-8 max-w-7xl mx-auto">
            {/* Header */}
            <div className="mb-8">
                <div className="flex items-center gap-3 mb-2">
                    <div className="w-8 h-[2px] bg-[#6FFAFF]" />
                    <span className="text-[10px] uppercase tracking-[0.4em] text-[#6FFAFF]/70 font-[Inter]">Money Flow Intelligence</span>
                </div>
                <h1 className="text-4xl md:text-5xl font-[Rajdhani] font-bold tracking-wider text-white">
                    CROSS-BANK <span className="text-[#6FFAFF]">SANKEY</span>
                </h1>
                <p className="text-sm text-gray-500 mt-2 max-w-xl">
                    Visualize how suspicious money flows between banks. Thicker lines = higher transaction volume.
                </p>
            </div>

            {error && (
                <div className="p-4 rounded-xl border border-red-500/30 bg-red-500/10 mb-6">
                    <p className="text-red-400 text-sm font-mono">⚠ {error}</p>
                </div>
            )}

            {loading ? (
                <div className="flex justify-center py-20">
                    <div className="w-12 h-12 border-2 border-[#6FFAFF]/20 border-t-[#6FFAFF] rounded-full animate-spin" />
                </div>
            ) : !layout ? (
                <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-12 text-center">
                    <p className="text-gray-500 text-sm">No cross-bank flow data available. Run the pipeline first.</p>
                </div>
            ) : (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                    className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 overflow-x-auto">
                    <svg ref={svgRef} viewBox={`0 0 ${layout.svgW} ${layout.svgH}`}
                        className="w-full" style={{ minHeight: `${layout.svgH}px`, maxHeight: '600px' }}>

                        {/* Flow links */}
                        {layout.links.map(link => (
                            <g key={link.id}
                                onMouseEnter={() => setHoveredLink(link.id)}
                                onMouseLeave={() => setHoveredLink(null)}>
                                <path
                                    d={link.path}
                                    fill="none"
                                    stroke={link.color}
                                    strokeWidth={link.thickness}
                                    strokeOpacity={hoveredLink === link.id ? 0.8 : 0.25}
                                    style={{ transition: 'stroke-opacity 0.2s' }}
                                />
                                {hoveredLink === link.id && (
                                    <title>{`${link.source} → ${link.target}: ₹${Number(link.value).toLocaleString('en-IN')}`}</title>
                                )}
                            </g>
                        ))}

                        {/* Source bank nodes (left) */}
                        {layout.sources.map(bank => {
                            const pos = layout.srcPos[bank];
                            const color = layout.bankColorMap[bank];
                            return (
                                <g key={`src-${bank}`}>
                                    <rect x={pos.x - layout.colW / 2} y={pos.y - 18} width={layout.colW} height={36}
                                        rx={8} fill="rgba(0,0,0,0.6)" stroke={color} strokeWidth={1.5} />
                                    <text x={pos.x} y={pos.y + 4} textAnchor="middle"
                                        className="text-xs font-bold" fill={color} fontFamily="Rajdhani">{bank}</text>
                                </g>
                            );
                        })}

                        {/* Target bank nodes (right) */}
                        {layout.targets.map(bank => {
                            const pos = layout.tgtPos[bank];
                            const color = layout.bankColorMap[bank];
                            return (
                                <g key={`tgt-${bank}`}>
                                    <rect x={pos.x - layout.colW / 2} y={pos.y - 18} width={layout.colW} height={36}
                                        rx={8} fill="rgba(0,0,0,0.6)" stroke={color} strokeWidth={1.5} />
                                    <text x={pos.x} y={pos.y + 4} textAnchor="middle"
                                        className="text-xs font-bold" fill={color} fontFamily="Rajdhani">{bank}</text>
                                </g>
                            );
                        })}

                        {/* Labels */}
                        <text x={layout.svgW / 4} y={25} textAnchor="middle" fill="#6FFAFF" opacity={0.4}
                            fontFamily="Rajdhani" fontSize={12} fontWeight="bold">SOURCE BANKS</text>
                        <text x={layout.svgW * 3 / 4} y={25} textAnchor="middle" fill="#6FFAFF" opacity={0.4}
                            fontFamily="Rajdhani" fontSize={12} fontWeight="bold">DESTINATION BANKS</text>
                    </svg>

                    {/* Hover tooltip */}
                    {hoveredLink !== null && layout.links[hoveredLink] && (
                        <div className="mt-4 p-3 rounded-xl border border-[#6FFAFF]/20 bg-[#6FFAFF]/[0.03] flex items-center gap-4">
                            <span className="text-sm text-white font-bold">{layout.links[hoveredLink].source}</span>
                            <span className="text-[#6FFAFF]">→</span>
                            <span className="text-sm text-white font-bold">{layout.links[hoveredLink].target}</span>
                            <span className="text-sm text-[#6FFAFF] ml-auto font-mono">
                                ₹{Number(layout.links[hoveredLink].value).toLocaleString('en-IN')}
                            </span>
                        </div>
                    )}

                    {/* Legend */}
                    <div className="flex flex-wrap gap-3 mt-4">
                        {Object.entries(layout.bankColorMap).map(([bank, color]) => (
                            <div key={bank} className="flex items-center gap-2">
                                <div className="w-3 h-3 rounded" style={{ backgroundColor: color }} />
                                <span className="text-[10px] text-gray-400">{bank}</span>
                            </div>
                        ))}
                    </div>
                </motion.div>
            )}
        </div>
    );
}
