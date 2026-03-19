import React, { useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Upload, FileText } from 'lucide-react';

export default function UploadSection({ onUpload }) {
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (file.name.endsWith('.csv')) {
        onUpload(file);
      } else {
        alert('Please upload a CSV file');
      }
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      if (file.name.endsWith('.csv')) {
        onUpload(file);
      } else {
        alert('Please upload a CSV file');
      }
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass rounded-lg p-6"
    >
      <h3 className="text-lg font-display font-bold text-cyan mb-4">
        Upload Transaction Data
      </h3>
      
      <div
        className={`relative border-2 border-dashed rounded-lg p-8 text-center transition-all cursor-pointer ${
          dragActive 
            ? 'border-cyan bg-cyan/10' 
            : 'border-white/20 hover:border-cyan/50 hover:bg-white/5'
        }`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv"
          onChange={handleChange}
          className="hidden"
        />
        
        <div className="flex flex-col items-center gap-4">
          <div className="w-16 h-16 rounded-full bg-cyan/10 flex items-center justify-center">
            {dragActive ? (
              <FileText size={32} className="text-cyan" />
            ) : (
              <Upload size={32} className="text-cyan" />
            )}
          </div>
          
          <div>
            <p className="text-white font-medium mb-1">
              {dragActive ? 'Drop your CSV file here' : 'Click to upload or drag and drop'}
            </p>
            <p className="text-sm text-gray-400">
              CSV file with transaction data
            </p>
          </div>
        </div>
      </div>

      <div className="mt-4 p-4 bg-white/5 rounded border border-white/10">
        <p className="text-xs text-gray-400 mb-2">Expected CSV columns:</p>
        <code className="text-xs text-cyan">
          account_id, counterparty, direction, amount, timestamp, label
        </code>
      </div>
    </motion.div>
  );
}
