/**
 * Metadata Panel - Shows ALL backend pipeline metadata
 * Displays Markov, BFS, and BGLR2 stage results in real-time
 */

import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Activity, GitBranch, Brain, ChevronDown, ChevronUp } from 'lucide-react';
import { getStatistics, getAccountDetails, getChainDetails } from '../utils/api-client';

interface MetadataPanelProps {
    selectedNode?: string | null;
    selectedChain?: number | null;
}

export default function MetadataPanel({ selectedNode, selectedChain }: MetadataPanelProps) {
    const [statistics, setStatistics] = useState<any>(null);
    const [accountDetails, setAccountDetails] = useState<any>(null);
    const [chainDetails, setChainDetails] = useState<any>(null);
    const [expandedSections, setExpandedSections] = useState({
        markov: true,
        bfs: true,
        bglr: true,
        account: true,
        chain: true
    });
    const [error, setError] = useState<string | null>(null);

    // Load statistics on mount
    useEffect(() => {
        loadStatistics();
    }, []);

    // Load account details when node is selected
    useEffect(() => {
        if (selectedNode) {
            loadAccountDetails(selectedNode);
        } else {
            setAccountDetails(null);
        }
    }, [selectedNode]);

    // Load chain details when chain is selected
    useEffect(() => {
        if (selectedChain !== null && selectedChain !== undefined) {
            loadChainDetails(selectedChain);
        } else {
            setChainDetails(null);
        }
    }, [selectedChain]);

    const loadStatistics = async () => {
        try {
            const stats = await getStatistics();
            setStatistics(stats);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Failed to load statistics');
        }
    };

    const loadAccountDetails = async (accountId: string) => {
        try {
            const details = await getAccountDetails(accountId);
            setAccountDetails(details);
        } catch (err) {
            console.error('Failed to load account details:', err);
        }
    };

    const loadChainDetails = async (chainId: number) => {
        try {
            const details = await getChainDetails(chainId);
            setChainDetails(details);
        } catch (err) {
            console.error('Failed to load chain details:', err);
        }
    };

    const toggleSection = (section: keyof typeof expandedSections) => {
        setExpandedSections(prev => ({ ...prev, [section]: !prev[section] }));
    };

    if (error) {
        return (
            <div className="fixed left-4 top-20 w-[400px] bg-red-500/10 border border-red-500 rounded-lg p-4">
                <h3 className="text-red-400 font-semibold mb-2">Backend Error</h3>
                <p className="text-red-300 text-sm">{error}</p>
                <p className="text-gray-400 text-xs mt-2">
                    Make sure the backend server is running: python backend/server.py
                </p>
            </div>
        );
    }

    if (!statistics) {
        return (
            <div className="fixed left-4 top-20 w-[400px] bg-black/80 backdrop-blur-md border border-[#6FFAFF]/30 rounded-lg p-4">
                <p className="text-gray-400">Loading pipeline metadata...</p>
            </div>
        );
    }

    return (
        <motion.div
            initial={{ x: -400, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            className="fixed left-4 top-20 w-[400px] max-h-[calc(100vh-120px)] bg-black/90 backdrop-blur-md border border-[#6FFAFF]/30 rounded-lg shadow-2xl overflow-hidden flex flex-col"
        >
            <div className="p-4 border-b border-[#6FFAFF]/30">
                <h2 className="text-xl font-bold text-[#6FFAFF]">Pipeline Metadata</h2>
                <p className="text-gray-400 text-xs mt-1">Real-time backend results</p>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {/* MARKOV Stage */}
                <Section
                    title="MARKOV Stage"
                    icon={<Activity className="w-4 h-4" />}
                    expanded={expandedSections.markov}
                    onToggle={() => toggleSection('markov')}
                >
                    <MetricRow label="Total Accounts" value={statistics.markov.totalAccounts.toLocaleString()} />
                    <MetricRow label="Mule Accounts" value={statistics.markov.muleAccounts.toLocaleString()} color="text-red-400" />
                    <MetricRow label="Normal Accounts" value={statistics.markov.normalAccounts.toLocaleString()} color="text-green-400" />
                    <MetricRow label="Avg Anomaly Score" value={statistics.markov.avgAnomalyScore.toFixed(4)} />

                    <div className="mt-3 pt-3 border-t border-[#6FFAFF]/20">
                        <div className="text-xs text-gray-400 mb-2">State Distribution (Avg)</div>
                        <MetricRow label="S1 (Normal)" value={(statistics.markov.stateDistribution.S1_avg * 100).toFixed(1) + '%'} />
                        <MetricRow label="S2 (Sudden Inflow)" value={(statistics.markov.stateDistribution.S2_avg * 100).toFixed(1) + '%'} />
                        <MetricRow label="S3 (Sudden Outflow)" value={(statistics.markov.stateDistribution.S3_avg * 100).toFixed(1) + '%'} />
                        <MetricRow label="S4 (High Velocity)" value={(statistics.markov.stateDistribution.S4_avg * 100).toFixed(1) + '%'} />
                        <MetricRow label="S5 (Dormant)" value={(statistics.markov.stateDistribution.S5_avg * 100).toFixed(1) + '%'} />
                    </div>
                </Section>

                {/* BFS Stage */}
                <Section
                    title="BFS Stage"
                    icon={<GitBranch className="w-4 h-4" />}
                    expanded={expandedSections.bfs}
                    onToggle={() => toggleSection('bfs')}
                >
                    <MetricRow label="Total Chains" value={statistics.bfs.totalChains.toLocaleString()} />
                    <MetricRow label="Avg Chain Size" value={statistics.bfs.avgChainSize.toFixed(1) + ' nodes'} />
                    <MetricRow label="Max Chain Size" value={statistics.bfs.maxChainSize.toLocaleString() + ' nodes'} />
                    <MetricRow label="Min Chain Size" value={statistics.bfs.minChainSize.toLocaleString() + ' nodes'} />
                    <MetricRow label="Avg Hop Depth" value={statistics.bfs.avgHopDepth.toFixed(1)} />
                    <MetricRow label="Max Hop Depth" value={statistics.bfs.maxHopDepth.toString()} />
                    <MetricRow label="Total Flow" value={'$' + (statistics.bfs.totalFlowAmount / 1000000).toFixed(2) + 'M'} color="text-[#6FFAFF]" />
                    <MetricRow label="Avg Mule Ratio" value={(statistics.bfs.avgMuleRatio * 100).toFixed(1) + '%'} />
                </Section>

                {/* BGLR Stage */}
                <Section
                    title="BGLR Stage"
                    icon={<Brain className="w-4 h-4" />}
                    expanded={expandedSections.bglr}
                    onToggle={() => toggleSection('bglr')}
                >
                    <MetricRow label="Total Clusters" value={statistics.bglr.totalClusters.toString()} />
                    <MetricRow label="Confirmed Mule Chains" value={statistics.bglr.confirmedMuleChains.toLocaleString()} color="text-red-400" />
                    <MetricRow label="Avg Mule Score" value={statistics.bglr.avgMuleScore.toFixed(6)} />
                    <MetricRow label="Mule Chain Ratio" value={(statistics.bglr.muleChainRatio * 100).toFixed(1) + '%'} />
                </Section>

                {/* Selected Account Details */}
                {accountDetails && (
                    <Section
                        title={`Account: ${accountDetails.accountId}`}
                        icon={<Activity className="w-4 h-4" />}
                        expanded={expandedSections.account}
                        onToggle={() => toggleSection('account')}
                        highlight
                    >
                        <MetricRow
                            label="Label"
                            value={accountDetails.label}
                            color={accountDetails.label === 'mule' ? 'text-red-400' : 'text-green-400'}
                        />
                        <MetricRow label="Anomaly Score" value={accountDetails.anomalyScore.toFixed(4)} />

                        <div className="mt-3 pt-3 border-t border-[#6FFAFF]/20">
                            <div className="text-xs text-gray-400 mb-2">Markov Steady State</div>
                            <MetricRow label="π(S1) Normal" value={(accountDetails.steadyState.pi_S1 * 100).toFixed(1) + '%'} />
                            <MetricRow label="π(S2) Sudden Inflow" value={(accountDetails.steadyState.pi_S2 * 100).toFixed(1) + '%'} />
                            <MetricRow label="π(S3) Sudden Outflow" value={(accountDetails.steadyState.pi_S3 * 100).toFixed(1) + '%'} />
                            <MetricRow label="π(S4) High Velocity" value={(accountDetails.steadyState.pi_S4 * 100).toFixed(1) + '%'} />
                            <MetricRow label="π(S5) Dormant" value={(accountDetails.steadyState.pi_S5 * 100).toFixed(1) + '%'} />
                        </div>
                    </Section>
                )}

                {/* Selected Chain Details */}
                {chainDetails && (
                    <Section
                        title={`Chain: ${chainDetails.chainId}`}
                        icon={<GitBranch className="w-4 h-4" />}
                        expanded={expandedSections.chain}
                        onToggle={() => toggleSection('chain')}
                        highlight
                    >
                        <MetricRow label="Total Nodes" value={chainDetails.summary.totalNodes.toString()} />
                        <MetricRow label="Max Hop Depth" value={chainDetails.summary.maxHopDepth.toString()} />
                        <MetricRow label="Internal Nodes" value={chainDetails.summary.internalNodes.toString()} />
                        <MetricRow label="External Nodes" value={chainDetails.summary.externalNodes.toString()} />
                        <MetricRow label="Seed Mule Nodes" value={chainDetails.summary.seedMuleNodes.toString()} color="text-red-400" />
                        <MetricRow label="GT Mule Nodes" value={chainDetails.summary.gtMuleNodes.toString()} color="text-red-400" />
                        <MetricRow label="Mule Ratio" value={(chainDetails.summary.muleRatio * 100).toFixed(1) + '%'} />
                        <MetricRow label="Flow Edges" value={chainDetails.summary.flowEdges.toString()} />
                        <MetricRow label="Total Flow" value={'$' + chainDetails.summary.totalFlowAmount.toLocaleString()} color="text-[#6FFAFF]" />
                        <MetricRow label="Total Transactions" value={chainDetails.summary.totalTxCount.toString()} />
                        <MetricRow label="Time Span" value={chainDetails.summary.timeSpanHours.toFixed(1) + ' hrs'} />

                        {chainDetails.cluster && (
                            <div className="mt-3 pt-3 border-t border-[#6FFAFF]/20">
                                <div className="text-xs text-gray-400 mb-2">BGLR Cluster</div>
                                <MetricRow label="Cluster Label" value={chainDetails.cluster.clusterLabel.toString()} />
                                <MetricRow label="GT Mule Nodes" value={chainDetails.cluster.gtMuleNodes.toString()} />
                            </div>
                        )}

                        {chainDetails.muleClassification && (
                            <div className="mt-3 pt-3 border-t border-[#6FFAFF]/20">
                                <div className="text-xs text-gray-400 mb-2">Mule Classification</div>
                                <MetricRow label="Mule Score" value={chainDetails.muleClassification.muleScore.toFixed(6)} />
                                <MetricRow
                                    label="Is Mule Cluster"
                                    value={chainDetails.muleClassification.isMuleCluster ? 'YES' : 'NO'}
                                    color={chainDetails.muleClassification.isMuleCluster ? 'text-red-400' : 'text-green-400'}
                                />
                                <MetricRow
                                    label="Confirmed Mule"
                                    value={chainDetails.muleClassification.confirmedMuleChain ? 'YES' : 'NO'}
                                    color={chainDetails.muleClassification.confirmedMuleChain ? 'text-red-400' : 'text-green-400'}
                                />
                            </div>
                        )}

                        <div className="mt-3 pt-3 border-t border-[#6FFAFF]/20">
                            <div className="text-xs text-gray-400 mb-2">Dominant Flow</div>
                            <div className="text-xs text-white font-mono bg-black/40 p-2 rounded overflow-x-auto">
                                {chainDetails.summary.dominantFlow}
                            </div>
                        </div>
                    </Section>
                )}
            </div>
        </motion.div>
    );
}

interface SectionProps {
    title: string;
    icon: React.ReactNode;
    expanded: boolean;
    onToggle: () => void;
    children: React.ReactNode;
    highlight?: boolean;
}

function Section({ title, icon, expanded, onToggle, children, highlight }: SectionProps) {
    return (
        <div className={`rounded-lg border ${highlight ? 'border-[#6FFAFF] bg-[#6FFAFF]/5' : 'border-[#6FFAFF]/30 bg-black/40'}`}>
            <button
                onClick={onToggle}
                className="w-full p-3 flex items-center justify-between hover:bg-[#6FFAFF]/5 transition-colors"
            >
                <div className="flex items-center gap-2">
                    <div className="text-[#6FFAFF]">{icon}</div>
                    <h3 className="text-sm font-semibold text-white">{title}</h3>
                </div>
                {expanded ? (
                    <ChevronUp className="w-4 h-4 text-[#6FFAFF]" />
                ) : (
                    <ChevronDown className="w-4 h-4 text-[#6FFAFF]" />
                )}
            </button>

            {expanded && (
                <div className="p-3 pt-0 space-y-2">
                    {children}
                </div>
            )}
        </div>
    );
}

interface MetricRowProps {
    label: string;
    value: string;
    color?: string;
}

function MetricRow({ label, value, color = 'text-white' }: MetricRowProps) {
    return (
        <div className="flex items-center justify-between text-xs">
            <span className="text-gray-400">{label}</span>
            <span className={`font-semibold ${color}`}>{value}</span>
        </div>
    );
}
