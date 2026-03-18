// Error boundary component for graceful error handling
import React, { Component, ReactNode } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, Home } from 'lucide-react';
import { logError, createErrorLog } from '../utils/error-logger';

interface ErrorBoundaryProps {
    children: ReactNode;
}

interface ErrorBoundaryState {
    hasError: boolean;
    error: Error | null;
}

export default class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
    constructor(props: ErrorBoundaryProps) {
        super(props);
        this.state = { hasError: false, error: null };
    }

    static getDerivedStateFromError(error: Error): ErrorBoundaryState {
        return { hasError: true, error };
    }

    componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
        logError(
            createErrorLog(error, 'visualization', 'critical', {
                componentStack: errorInfo.componentStack
            })
        );
    }

    handleReturnToUpload = () => {
        window.location.hash = '#analysis';
        this.setState({ hasError: false, error: null });
    };

    render() {
        if (this.state.hasError) {
            return (
                <div className="min-h-screen flex items-center justify-center p-8 bg-[#0a0a0a]">
                    <motion.div
                        initial={{ opacity: 0, scale: 0.9 }}
                        animate={{ opacity: 1, scale: 1 }}
                        className="max-w-2xl w-full bg-black/80 backdrop-blur-md border border-red-500/50 rounded-lg p-8 shadow-2xl"
                    >
                        <div className="flex items-center gap-4 mb-6">
                            <AlertTriangle className="w-12 h-12 text-red-400" />
                            <div>
                                <h1 className="text-2xl font-bold text-red-400">
                                    Visualization Error
                                </h1>
                                <p className="text-gray-400 mt-1">
                                    Something went wrong while rendering the graph
                                </p>
                            </div>
                        </div>

                        {this.state.error && (
                            <div className="mb-6 p-4 bg-red-500/10 rounded-lg">
                                <p className="text-sm text-red-300 font-mono">
                                    {this.state.error.message}
                                </p>
                            </div>
                        )}

                        <div className="flex gap-3">
                            <button
                                onClick={this.handleReturnToUpload}
                                className="flex-1 px-6 py-3 bg-[#6FFAFF] text-black font-semibold rounded-lg hover:bg-[#6FFAFF]/90 transition-all flex items-center justify-center gap-2"
                            >
                                <Home className="w-5 h-5" />
                                Return to Upload
                            </button>
                            <button
                                onClick={() => window.location.reload()}
                                className="px-6 py-3 bg-black/40 border border-gray-600 text-gray-400 rounded-lg hover:bg-black/60 transition-all"
                            >
                                Reload Page
                            </button>
                        </div>

                        <div className="mt-6 text-xs text-gray-500">
                            <p>If this error persists, please check:</p>
                            <ul className="list-disc list-inside mt-2 space-y-1">
                                <li>Browser console for detailed error messages</li>
                                <li>CSV file format and data integrity</li>
                                <li>Available system memory</li>
                            </ul>
                        </div>
                    </motion.div>
                </div>
            );
        }

        return this.props.children;
    }
}
