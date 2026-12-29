// Tooltip overlay component for hover information
import React, { useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import type { HoveredElement, Node, Edge } from '../types';

interface TooltipOverlayProps {
    hoveredElement: HoveredElement | null;
}

export default function TooltipOverlay({ hoveredElement }: TooltipOverlayProps) {
    const tooltipContent = useMemo(() => {
        if (!hoveredElement) return null;

        if (hoveredElement.type === 'node') {
            const node = hoveredElement.data as Node;
            return (
                <div className="space-y-2">
                    <div className="font-semibold text-[#6FFAFF] border-b border-[#6FFAFF]/30 pb-2">
                        Account: {node.label}
                    </div>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
                        <span className="text-gray-400">Transactions:</span>
                        <span className="text-white">{node.transactionCount}</span>

                        <span className="text-gray-400">Risk score:</span>
                        <span className="text-white">{node.external ? 'Unscored' : node.anomalyScore.toFixed(3)}</span>

                        <span className="text-gray-400">Inflow/Outflow:</span>
                        <span className="text-white">{node.totalOutflow ? node.inflowOutflowRatio.toFixed(2) : '—'}</span>

                        <span className="text-gray-400">Total Inflow:</span>
                        <span className="text-white">{node.totalInflow.toFixed(2)}</span>

                        <span className="text-gray-400">Total Outflow:</span>
                        <span className="text-white">{node.totalOutflow.toFixed(2)}</span>

                        {node.isMule && (
                            <>
                                <span className="text-red-400 col-span-2 font-semibold mt-1">
                                    ⚠️ Account flagged for review
                                </span>
                            </>
                        )}
                    </div>
                </div>
            );
        } else {
            const edge = hoveredElement.data as Edge;
            return (
                <div className="space-y-2">
                    <div className="font-semibold text-[#6FFAFF] border-b border-[#6FFAFF]/30 pb-2">
                        Transaction
                    </div>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
                        <span className="text-gray-400">From:</span>
                        <span className="text-white">{edge.source}</span>

                        <span className="text-gray-400">To:</span>
                        <span className="text-white">{edge.target}</span>

                        <span className="text-gray-400">Amount:</span>
                        <span className="text-white">{edge.weight.toFixed(2)}</span>

                        <span className="text-gray-400">Timestamp:</span>
                        <span className="text-white">{edge.timestamp}</span>

                        {edge.isSuspicious && (
                            <span className="text-red-400 col-span-2 font-semibold mt-1">
                                ⚠️ Touches a flagged owner
                            </span>
                        )}
                    </div>
                </div>
            );
        }
    }, [hoveredElement]);

    // Calculate tooltip position with clamping
    const tooltipStyle = useMemo(() => {
        if (!hoveredElement) return {};

        const [x, y] = hoveredElement.screenPosition;
        const offset = 10;

        // Clamp to viewport (approximate, will be refined in CSS)
        return {
            left: `${x + offset}px`,
            top: `${y + offset}px`
        };
    }, [hoveredElement]);

    return (
        <AnimatePresence>
            {hoveredElement && (
                <motion.div
                    initial={{ opacity: 0, scale: 0.9 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.9 }}
                    transition={{ duration: 0.15 }}
                    className="fixed z-50 pointer-events-none"
                    style={tooltipStyle}
                >
                    <div className="bg-black/90 backdrop-blur-md border border-[#6FFAFF]/30 rounded-lg p-4 shadow-xl max-w-xs">
                        {tooltipContent}
                    </div>
                </motion.div>
            )}
        </AnimatePresence>
    );
}
