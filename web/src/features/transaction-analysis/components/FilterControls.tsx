// Filter controls component
import React from 'react';
import { motion } from 'framer-motion';
import { Filter, RotateCcw, Search } from 'lucide-react';
import type { FilterMode } from '../types';

interface FilterControlsProps {
    filterMode: FilterMode;
    onFilterChange: (mode: FilterMode) => void;
    visibleCounts: {
        nodes: number;
        edges: number;
        totalNodes: number;
        totalEdges: number;
    };
    onSearch?: (accountId: string) => void;
    searchResult?: { found: boolean; isMule: boolean; message: string } | null;
    onClearSearch?: () => void;
}

export default function FilterControls({
    filterMode,
    onFilterChange,
    visibleCounts,
    onSearch,
    searchResult,
    onClearSearch
}: FilterControlsProps) {
    const [searchInput, setSearchInput] = React.useState('');
    const toggleFilter = () => {
        onFilterChange(filterMode === 'all' ? 'suspicious-only' : 'all');
    };

    const resetFilter = () => {
        onFilterChange('all');
    };

    return (
        <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            className="absolute top-6 left-6 z-10 bg-black/80 backdrop-blur-md border border-[#6FFAFF]/30 rounded-lg p-4 shadow-xl"
        >
            <div className="flex items-center gap-3 mb-4">
                <Filter className="w-5 h-5 text-[#6FFAFF]" />
                <h3 className="text-sm font-semibold text-[#6FFAFF]">Filters</h3>
            </div>

            <div className="space-y-3">
                {/* Filter toggle */}
                <button
                    onClick={toggleFilter}
                    className={`w-full px-4 py-2 rounded-lg text-sm font-medium transition-all ${filterMode === 'suspicious-only'
                            ? 'bg-red-500/20 border border-red-500 text-red-400'
                            : 'bg-[#6FFAFF]/10 border border-[#6FFAFF]/30 text-[#6FFAFF]'
                        }`}
                >
                    {filterMode === 'all' ? 'All example paths' : 'Touches flagged owners'}
                </button>

                {/* Reset button */}
                {filterMode !== 'all' && (
                    <button
                        onClick={resetFilter}
                        className="w-full px-4 py-2 rounded-lg text-sm font-medium bg-black/40 border border-gray-600 text-gray-400 hover:bg-black/60 transition-all flex items-center justify-center gap-2"
                    >
                        <RotateCcw className="w-4 h-4" />
                        Reset
                    </button>
                )}

                {/* Account Search */}
                {onSearch && (
                    <div className="pt-3 border-t border-[#6FFAFF]/20 space-y-2">
                        <div className="text-xs text-gray-400 font-semibold mb-1">Find Account</div>
                        <form onSubmit={(e) => { e.preventDefault(); onSearch(searchInput); }} className="relative flex items-center gap-2">
                            <input
                                type="text"
                                placeholder="Enter account_id..."
                                value={searchInput}
                                onChange={(e) => setSearchInput(e.target.value)}
                                className="w-full bg-black/40 border border-gray-600 rounded px-3 py-1.5 text-sm text-white focus:outline-none focus:border-[#6FFAFF]"
                            />
                            <button type="submit" className="p-1.5 bg-[#6FFAFF]/20 text-[#6FFAFF] rounded hover:bg-[#6FFAFF]/40 transition-colors">
                                <Search className="w-4 h-4" />
                            </button>
                        </form>
                        {searchResult && (
                            <div className={`mt-2 p-2 rounded text-xs font-medium flex items-start justify-between ${
                                searchResult.found 
                                    ? searchResult.isMule 
                                        ? 'bg-red-500/10 border border-red-500/50 text-red-400' 
                                        : 'bg-green-500/10 border border-green-500/50 text-green-400'
                                    : 'bg-yellow-500/10 border border-yellow-500/50 text-yellow-400'
                            }`}>
                                <span>{searchResult.message}</span>
                                {onClearSearch && (
                                    <button onClick={() => { setSearchInput(''); onClearSearch(); }} className="ml-2 hover:opacity-70">
                                        <RotateCcw className="w-3 h-3" />
                                    </button>
                                )}
                            </div>
                        )}
                    </div>
                )}

                {/* Counters */}
                <div className="pt-3 border-t border-[#6FFAFF]/20 space-y-2 text-xs">
                    <div className="flex justify-between text-gray-400">
                        <span>Nodes:</span>
                        <span className="text-white">
                            {visibleCounts.nodes} / {visibleCounts.totalNodes}
                        </span>
                    </div>
                    <div className="flex justify-between text-gray-400">
                        <span>Transactions:</span>
                        <span className="text-white">
                            {visibleCounts.edges} / {visibleCounts.totalEdges}
                        </span>
                    </div>
                </div>
            </div>

            {/* Keyboard shortcuts hint */}
            <div className="mt-4 pt-3 border-t border-[#6FFAFF]/20 text-xs text-gray-500">
                <div>Press <kbd className="px-1 bg-black/60 rounded">Space</kbd> to toggle</div>
            </div>
        </motion.div>
    );
}
