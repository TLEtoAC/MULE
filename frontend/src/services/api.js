import axios from 'axios';

const API_BASE = '/api';

export const api = {
  // Upload CSV and start pipeline
  uploadCSV: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await axios.post(`${API_BASE}/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    });
    return response.data;
  },

  // Get pipeline status
  getStatus: async () => {
    const response = await axios.get(`${API_BASE}/status`);
    return response.data;
  },

  // Get results for a specific stage
  getResults: async (stage) => {
    const response = await axios.get(`${API_BASE}/results/${stage}`);
    return response.data;
  },

  // Download CSV results
  downloadCSV: async (stage) => {
    const response = await axios.get(`${API_BASE}/download/${stage}`, {
      responseType: 'blob'
    });
    return response.data;
  },

  // Search account in graph
  searchAccount: async (accountId) => {
    const response = await axios.get(`${API_BASE}/search/${accountId}`);
    return response.data;
  }
};

// WebSocket connection for real-time logs
export class LogStream {
  constructor(onMessage, onStatusChange) {
    this.ws = null;
    this.onMessage = onMessage;
    this.onStatusChange = onStatusChange;
  }

  connect() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    this.ws = new WebSocket(wsUrl);
    
    this.ws.onopen = () => {
      console.log('WebSocket connected');
    };
    
    this.ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.type === 'log') {
        this.onMessage(data.message);
      } else if (data.type === 'status') {
        this.onStatusChange(data.stage, data.status);
      }
    };
    
    this.ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };
    
    this.ws.onclose = () => {
      console.log('WebSocket disconnected');
    };
  }

  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}
