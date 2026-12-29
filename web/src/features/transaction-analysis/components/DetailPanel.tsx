// Detail panel component for node drill-down
import React, { useState, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, ArrowDownRight, ArrowUpRight, TrendingUp, TrendingDown } from 'lucide-react';
import type { Node, Transaction } from '../types';

interface DetailPanelProps {
    node: Node | null;
    transactions: Transaction[];
    onClose: () => void;
}

type SortField = 'amount' | 'timestamp';
type SortOrder = 'asc' | 'desc';

export default function DetailPanel({ node, transactions, onClose }: DetailPanelProps) {
    const [sortField, setSortField] = useState<SortField>('timestamp');
    const [sortOrder, setSortOrder] = useState<SortOrder>('desc');

    const { incoming, outgoing } = useMemo(() => {
        const incoming = transactions.filter(t => t.type === 'incoming');
        const outgoing = transactions.filter(t => t.type === 'outgoing');

        const sortFn = (a: Transaction, b: Transaction) => {
            const aVal = sortField === 'amount' ? a.amount : String(a.timestamp);
            const bVal = sortField === 'amount' ? b.amount : String(b.timestamp);
            const cmp = aVal < bVal ? -1 : aVal > bVal ? 1 : 0;
            return sortOrder === 'asc' ? cmp : -cmp;
        };

        return {
            incoming: incoming.sort(sortFn),
            outgoing: outgoing.sort(sortFn)
        };
    }, [transactions, sortField, sortOrder]);

    const toggleSort = (field: SortField) => {
        if (sortField === field) {
            setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
        } else {
            setSortField(field);
            setSortOrder('desc');
        }
    };

    return (
        <AnimatePresence>
            {node && (
                <motion.div
                    initial={{ x: 400, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    exit={{ x: 400, opacity: 0 }}
                    transition={{ type: 'spring', damping: 25, stiffness: 200 }}
                    className="absolute right-0 top-0 h-full w-full max-w-[400px] bg-black/90 backdrop-blur-md border-l border-[#6FFAFF]/30 shadow-2xl z-50 overflow-hidden flex flex-col"
                >
                    {/* Header */}
                    <div className="p-6 border-b border-[#6FFAFF]/30">
                        <div className="flex items-start justify-between mb-4">
                            <div>
                                <h2 className="text-2xl font-bold text-[#6FFAFF]">Account Details</h2>
                                <p className="text-gray-400 text-sm mt-1">{node.label}</p>
                            </div>
                            <button
                                onClick={onClose}
                                className="p-2 hover:bg-[#6FFAFF]/10 rounded-lg transition-colors"
                            >
                                <X className="w-5 h-5 text-[#6FFAFF]" />
                            </button>
                        </div>

                        <a href="#flows" onClick={()=>sessionStorage.setItem('flowAccount',node.id)} className="text-teal-200">Inspect full payment history →</a>
                        <p className="text-xs text-slate-400 my-2">Totals below cover example paths only.</p>
                        <div className="grid grid-cols-2 gap-3 text-sm">
                            <div className="bg-black/40 p-3 rounded-lg">
                                <div className="text-gray-400 mb-1">Transactions</div>
                                <div className="text-white font-semibold">{node.transactionCount}</div>
                            </div>
                            <div className="bg-black/40 p-3 rounded-lg">
                                <div className="text-gray-400 mb-1">Risk score</div>
                                <div className="text-white font-semibold">{node.external ? 'Unscored' : node.anomalyScore.toFixed(3)}</div>
                            </div>
                            <div className="bg-black/40 p-3 rounded-lg">
                                <div className="text-gray-400 mb-1">Total Inflow</div>
                                <div className="text-green-400 font-semibold">{node.totalInflow.toFixed(2)}</div>
                            </div>
                            <div className="bg-black/40 p-3 rounded-lg">
                                <div className="text-gray-400 mb-1">Total Outflow</div>
                                <div className="text-red-400 font-semibold">{node.totalOutflow.toFixed(2)}</div>
                            </div>
                        </div>

                        {node.isMule && (
                            <div className="mt-3 p-3 bg-red-500/10 border border-red-500 rounded-lg text-red-400 text-sm font-semibold">
                                ⚠️ Account flagged for review
                            </div>
                        )}
                    </div>

                    {/* Sort controls */}
                    <div className="px-6 py-3 border-b border-[#6FFAFF]/30 flex gap-2">
                        <button
                            onClick={() => toggleSort('timestamp')}
                            className={`px-3 py-1 rounded text-xs ${sortField === 'timestamp' ? 'bg-[#6FFAFF]/20 text-[#6FFAFF]' : 'bg-black/40 text-gray-400'
                                }`}
                        >
                            Time {sortField === 'timestamp' && (sortOrder === 'asc' ? '↑' : '↓')}
                        </button>
                        <button
                            onClick={() => toggleSort('amount')}
                            className={`px-3 py-1 rounded text-xs ${sortField === 'amount' ? 'bg-[#6FFAFF]/20 text-[#6FFAFF]' : 'bg-black/40 text-gray-400'
                                }`}
                        >
                            Amount {sortField === 'amount' && (sortOrder === 'asc' ? '↑' : '↓')}
                        </button>
                    </div>

                    {/* Transaction lists */}
                    <div className="flex-1 overflow-y-auto p-6 space-y-6">
                        {/* Incoming transactions */}
                        <div>
                            <div className="flex items-center gap-2 mb-3">
                                <ArrowDownRight className="w-4 h-4 text-green-400" />
                                <h3 className="text-sm font-semibold text-green-400">
                                    Incoming ({incoming.length})
                                </h3>
                            </div>
                            <div className="space-y-2">
                                {incoming.map(tx => (
                                    <TransactionItem key={tx.id} transaction={tx} />
                                ))}
                                {incoming.length === 0 && (
                                    <p className="text-gray-500 text-sm">No incoming transactions</p>
                                )}
                            </div>
                        </div>

                        {/* Outgoing transactions */}
                        <div>
                            <div className="flex items-center gap-2 mb-3">
                                <ArrowUpRight className="w-4 h-4 text-red-400" />
                                <h3 className="text-sm font-semibold text-red-400">
                                    Outgoing ({outgoing.length})
                                </h3>
                            </div>
                            <div className="space-y-2">
                                {outgoing.map(tx => (
                                    <TransactionItem key={tx.id} transaction={tx} />
                                ))}
                                {outgoing.length === 0 && (
                                    <p className="text-gray-500 text-sm">No outgoing transactions</p>
                                )}
                            </div>
                        </div>
                    </div>
                </motion.div>
            )}
        </AnimatePresence>
    );
}

function TransactionItem({ transaction }: { transaction: Transaction }) {
    return (
        <div
            className={`p-3 rounded-lg bg-black/40 border {transaction.isSuspicious ? 'border-red-500/50' : 'border-[#6FFAFF]/20'
                }`}
        >
            <div className="flex items-center justify-between mb-2">
                <span className="text-white font-semibold">{transaction.amount.toFixed(2)}</span>
                {transaction.isSuspicious && (
                    <span className="text-xs text-red-400 font-semibold">FLAGGED OWNER</span>
                )}
            </div>
            <div className="text-xs text-gray-400">
                <div>Counterparty: {transaction.counterparty}</div>
                <div>Time: {transaction.timestamp}</div>
            </div>
        </div>
    );
}
