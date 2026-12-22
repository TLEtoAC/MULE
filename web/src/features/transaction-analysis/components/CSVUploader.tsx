// CSV file uploader component with drag-and-drop support
import React, { useState, useRef } from 'react';
import { Upload, FileText, AlertCircle } from 'lucide-react';
import { motion } from 'framer-motion';
import { validateFile } from '../utils/file-validator';
import type { FileValidationResult } from '../types';

interface CSVUploaderProps {
    onFileUpload: (file: File) => Promise<void>;
    isProcessing: boolean;
}

export default function CSVUploader({ onFileUpload, isProcessing }: CSVUploaderProps) {
    const [dragActive, setDragActive] = useState(false);
    const [selectedFile, setSelectedFile] = useState<File | null>(null);
    const [validation, setValidation] = useState<FileValidationResult | null>(null);
    const [uploading, setUploading] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const handleDrag = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === 'dragenter' || e.type === 'dragover') {
            setDragActive(true);
        } else if (e.type === 'dragleave') {
            setDragActive(false);
        }
    };

    const handleDrop = async (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);

        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            await handleFileSelect(e.dataTransfer.files[0]);
        }
    };

    const handleFileSelect = async (file: File) => {
        setSelectedFile(file);
        const result = await validateFile(file);
        setValidation(result);
    };

    const handleInputChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            await handleFileSelect(e.target.files[0]);
        }
    };

    const handleUpload = async () => {
        if (!selectedFile || !validation?.valid) return;

        setUploading(true);
        try {
            await onFileUpload(selectedFile);
        } catch (error) {
            setValidation({
                valid: false,
                errors: [error instanceof Error ? error.message : 'Upload failed'],
                warnings: []
            });
        } finally {
            setUploading(false);
        }
    };

    return (
        <div className="w-full max-w-2xl mx-auto">
            <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className={`
          relative border-2 border-dashed rounded-lg p-12 text-center
          transition-all duration-300
          ${dragActive ? 'border-[#6FFAFF] bg-[#6FFAFF]/5' : 'border-[#6FFAFF]/30 bg-black/20'}
          ${isProcessing || uploading ? 'opacity-50 pointer-events-none' : ''}
        `}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
            >
                <input
                    ref={fileInputRef}
                    type="file"
                    accept=".csv"
                    onChange={handleInputChange}
                    className="hidden"
                    disabled={isProcessing || uploading}
                />

                <Upload className="w-16 h-16 mx-auto mb-4 text-[#6FFAFF]" />

                <h3 className="text-xl font-semibold mb-2 text-[#6FFAFF]">
                    Upload Transaction Data
                </h3>

                <p className="text-gray-400 mb-6">
                    Drag and drop your CSV file here, or click to browse
                </p>

                <button
                    onClick={() => fileInputRef.current?.click()}
                    disabled={isProcessing || uploading}
                    className="px-6 py-3 bg-[#6FFAFF]/10 border border-[#6FFAFF] text-[#6FFAFF] rounded-lg hover:bg-[#6FFAFF]/20 transition-all disabled:opacity-50"
                    aria-label="Select CSV file for upload"
                >
                    Select File
                </button>

                {selectedFile && (
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        className="mt-6 p-4 bg-black/40 rounded-lg"
                    >
                        <div className="flex items-center justify-center gap-3 mb-3">
                            <FileText className="w-5 h-5 text-[#6FFAFF]" />
                            <span className="text-white">{selectedFile.name}</span>
                            <span className="text-gray-400 text-sm">
                                ({(selectedFile.size / 1024).toFixed(2)} KB)
                            </span>
                        </div>

                        {validation && !validation.valid && (
                            <div className="mb-4">
                                {validation.errors.map((error, idx) => (
                                    <div key={idx} className="flex items-start gap-2 text-red-400 text-sm mb-2">
                                        <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                                        <span>{error}</span>
                                    </div>
                                ))}
                            </div>
                        )}

                        {validation?.valid && (
                            <button
                                onClick={handleUpload}
                                disabled={uploading}
                                className="px-8 py-3 bg-[#6FFAFF] text-black font-semibold rounded-lg hover:bg-[#6FFAFF]/90 transition-all disabled:opacity-50"
                                aria-label="Upload and analyze transaction data"
                            >
                                {uploading ? 'Uploading...' : 'Upload & Analyze'}
                            </button>
                        )}
                    </motion.div>
                )}
            </motion.div>

            <div className="mt-4 text-center text-sm text-gray-500">
                <p>Required columns: sender, receiver, direction (in/out), amount, timestamp</p>
                <p>Maximum file size: 50MB</p>
            </div>
        </div>
    );
}
