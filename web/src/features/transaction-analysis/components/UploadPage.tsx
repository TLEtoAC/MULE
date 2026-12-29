// Upload page component
import React from 'react';
import { motion } from 'framer-motion';
import CSVUploader from './CSVUploader';

interface UploadPageProps {
    onFileUpload: (file: File) => Promise<void>;
    isProcessing: boolean;
    error: string | null;
}

export default function UploadPage({ onFileUpload, isProcessing, error }: UploadPageProps) {
    return (
        <div className="min-h-screen flex items-center justify-center px-5 pt-32 pb-12">
            <div className="w-full max-w-4xl">
                <motion.div
                    initial={{ opacity: 0, y: -20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="text-center mb-12"
                >
                    <h1 className="text-5xl font-bold mb-4 text-[#6FFAFF]">
                        Transaction Analysis
                    </h1>
                    <p className="text-xl text-gray-400">
                        Upload transaction data to detect suspicious patterns and mule accounts
                    </p>
                </motion.div>

                <CSVUploader onFileUpload={onFileUpload} isProcessing={isProcessing} />

                {error && (
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        className="mt-6 p-4 bg-red-500/10 border border-red-500 rounded-lg text-red-400 text-center"
                    >
                        {error}
                    </motion.div>
                )}

                <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 0.3 }}
                    className="mt-12 p-6 bg-black/40 rounded-lg border border-[#6FFAFF]/20"
                >
                    <h3 className="text-lg font-semibold mb-4 text-[#6FFAFF]">
                        How It Works
                    </h3>
                    <div className="space-y-3 text-gray-300">
                        <div className="flex items-start gap-3">
                            <span className="text-[#6FFAFF] font-bold">1.</span>
                            <p>Optional label column (mule or normal, 1 or 0). Use the same label for each sender. Labels are used only to check accuracy after scoring.</p>
                        </div>
                        <div className="flex items-start gap-3">
                            <span className="text-[#6FFAFF] font-bold">2.</span>
                            <p>The system processes data through behaviour analysis, transfer tracing and account scoring</p>
                        </div>
                        <div className="flex items-start gap-3">
                            <span className="text-[#6FFAFF] font-bold">3.</span>
                            <p>Follow payments, inspect model scores and review accuracy before preparing a SAR draft.</p>
                        </div>
                    </div>
                </motion.div>
            </div>
        </div>
    );
}
