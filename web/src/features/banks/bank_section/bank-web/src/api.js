import axios from 'axios';

const API_BASE = 'http://localhost:5002/api';

const api = axios.create({ baseURL: API_BASE });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('bank_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('bank_token');
      localStorage.removeItem('bank_user');
      localStorage.removeItem('bank_info');
      window.location.href = '/';
    }
    return Promise.reject(err);
  }
);

export default api;
