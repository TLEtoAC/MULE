import React, { useState, useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { ArrowLeft, Upload, Download, Search } from 'lucide-react';
import { api, LogStream } from '../services/api';
import UploadSection from './UploadSection';
import LoadingBar from './LoadingBar';
import LogsPanel from './LogsPanel';
import StatsPanel from './StatsPanel';
import GraphView from './GraphView';
import PipelineTimeline from './PipelineTimeline';

export default function Dashboard({ onBack }) {
  const [uploadedFile, setUploadedFile] = useState(null);
  const [pipelineStatus, setPipelineStatus] = useState({
    markov: 'idle',
    bfs: 'idle',
    bglr: 'idle'
  });
  const [logs, setLogs] = useState([]);
  const [results, setResults] = useState({
    markov: null,
    bfs: null,
    bglr: null
  });
  const [currentStage, setCurrentStage] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  
  const logStreamRef = useRef(null);

  useEffect(() => {
    // Initialize WebSocket connection
    logStreamRef.current = new LogStream(
      (message) => {
        setLogs(prev => [...prev, { timestamp: new Date(), message }]);
      },
      (stage, status) => {
        setPipelineStatus(prev => ({ ...prev, [stage]: status }));
        if (status === 'running') {
          setCurrentStage(stage);
        } else if (status === 'completed') {
          loadResults(stage);
        }
      }
    );
    
    logStreamRef.current.connect();

    return () => {
      if (logStreamRef.current) {
        logStreamRef.current.disconnect();
      }
    };
  }, []);

  const handleFileUpload = async (file) => {
    setUploadedFile(file);
    setLogs([{ timestamp: new Date(), message: `Uploaded: ${file.name}` }]);
    
    try {
      await api.uploadCSV(file);
      setLogs(prev => [...prev, { timestamp: new Date(), message: 'Pipeline started...' }]);
    } catch (error) {
      setLogs(prev => [...prev, { 
        timestamp: new Date(), 
        message: `Error: ${error.message}`,
        type: 'error'
      }]);
    }
  };

  const loadResults = async (stage) => {
    try {
      const data = await api.getResults(stage);
      setResults(prev => ({ ...prev, [stage]: data }));
    } catch (error) {
      console.error(`Failed to load ${stage} results:`, error);
    }
  };

  const handleDownload = async (stage) => {
    try {
      const blob = await api.downloadCSV(stage);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${stage}_results.csv`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error(`Failed to download ${stage} results:`, error);
    }
  };

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    
    try {
      const data = await api.searchAccount(searchQuery);
      // Handle search results - highlight in graph
      console.log('Search results:', data);
    } catch (error) {
      console.error('Search failed:', error);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="min-h-screen p-6"
    >
      {/* Header */}
      <div className="max-w-[1800px] mx-auto mb-6">
        <div className="flex items-center justify-between mb-6">
          <button
            onClick={onBack}
            className="flex items-center gap-2 text-cyan hover:text-white transition-colors"
          >
            <ArrowLeft size={20} />
            <span className="font-display uppercase tracking-wider">Back</span>
          </button>
          
          <h1 className="text-4xl font-display font-bold text-cyan glow-text">
            MULE DETECTION PIPELINE
          </h1>
          
          <div className="w-24"></div>
        </div>

        {/* Pipeline Timeline */}
        <PipelineTimeline currentStage={currentStage} status={pipelineStatus} />
      </div>

      {/* Main Content */}
      <div className="max-w-[1800px] mx-auto grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column - Upload & Logs */}
        <div className="lg:col-span-1 space-y-6">
          {!uploadedFile ? (
            <UploadSection onUpload={handleFileUpload} />
          ) : (
            <div className="glass rounded-lg p-6">
              <h3 className="text-lg font-display font-bold text-cyan mb-4">
                Dataset Info
              </h3>
              <div className="space-y-2 text-sm">
                <p><span className="text-gray-400">File:</span> {uploadedFile.name}</p>
                <p><span className="text-gray-400">Size:</span> {(uploadedFile.size / 1024).toFixed(2)} KB</p>
              </div>
            </div>
          )}
          
          <LogsPanel logs={logs} />
        </div>

        {/* Middle Column - Results & Stats */}
        <div className="lg:col-span-2 space-y-6">
          {/* Loading Bars */}
          {pipelineStatus.markov === 'running' && (
            <LoadingBar stage="markov" label="Processing Markov Model..." />
          )}
          {pipelineStatus.bfs === 'running' && (
            <LoadingBar stage="bfs" label="Running BFS Analysis..." />
          )}
          {pipelineStatus.bglr === 'running' && (
            <LoadingBar stage="bglr" label="Running BGLR Model..." />
          )}

          {/* Markov Results */}
          {results.markov && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-2xl font-display font-bold text-cyan">
                  Markov Analysis Results
                </h2>
                <button
                  onClick={() => handleDownload('markov')}
                  className="flex items-center gap-2 px-4 py-2 glass rounded hover:bg-cyan/10 transition-colors"
                >
                  <Download size={16} />
                  <span className="text-sm">Download CSV</span>
                </button>
              </div>
              <StatsPanel data={results.markov} stage="markov" />
            </div>
          )}

          {/* BFS Results */}
          {results.bfs && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-2xl font-display font-bold text-cyan">
                  BFS Graph Analysis
                </h2>
                <div className="flex items-center gap-4">
                  <div className="flex items-center gap-2 glass rounded px-4 py-2">
                    <Search size={16} className="text-gray-400" />
                    <input
                      type="text"
                      placeholder="Search Account ID..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
                      className="bg-transparent border-none outline-none text-sm w-48"
                    />
                  </div>
                  <button
                    onClick={() => handleDownload('bfs')}
                    className="flex items-center gap-2 px-4 py-2 glass rounded hover:bg-cyan/10 transition-colors"
                  >
                    <Download size={16} />
                    <span className="text-sm">Download CSV</span>
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
                <div className="xl:col-span-2">
                  <GraphView data={results.bfs} searchQuery={searchQuery} />
                </div>
                <div>
                  <StatsPanel data={results.bfs} stage="bfs" />
                </div>
              </div>
            </div>
          )}

          {/* BGLR Results */}
          {results.bglr && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-2xl font-display font-bold text-cyan">
                  BGLR Model Results
                </h2>
                <button
                  onClick={() => handleDownload('bglr')}
                  className="flex items-center gap-2 px-4 py-2 glass rounded hover:bg-cyan/10 transition-colors"
                >
                  <Download size={16} />
                  <span className="text-sm">Download CSV</span>
                </button>
              </div>
              <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
                <div className="xl:col-span-2">
                  <GraphView data={results.bglr} searchQuery={searchQuery} />
                </div>
                <div>
                  <StatsPanel data={results.bglr} stage="bglr" />
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
