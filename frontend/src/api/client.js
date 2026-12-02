import axios from 'axios';

function normalizeApiBaseUrl(rawUrl) {
  const trimmed = (rawUrl || 'http://localhost:8000/api').trim().replace(/\/+$/, '');
  return /^https?:\/\/[^/]+$/i.test(trimmed) ? `${trimmed}/api` : trimmed;
}

export const API_BASE_URL = normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL);

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('timetable_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !window.location.pathname.includes('/login')) {
      localStorage.removeItem('timetable_token');
      localStorage.removeItem('timetable_user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err, fallback = 'An unexpected error occurred') {
  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (detail?.message) return detail.message;
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
  }
  if (err?.response) {
    return `HTTP ${err.response.status} (${err.response.statusText || 'Server Error'}) from ${API_BASE_URL}`;
  }
  if (err?.code === 'ECONNABORTED') {
    return `Request timed out calling ${API_BASE_URL}. Render Free Tier may still be waking up—please wait 30s and retry.`;
  }
  if (err?.message === 'Network Error') {
    const isLocal = API_BASE_URL.includes('localhost') || API_BASE_URL.includes('127.0.0.1');
    if (isLocal && !window.location.hostname.includes('localhost') && !window.location.hostname.includes('127.0.0.1')) {
      return `Frontend is trying to reach ${API_BASE_URL} from ${window.location.origin}. Set VITE_API_BASE_URL in Vercel Environment Variables and Redeploy.`;
    }
    return `Cannot connect to ${API_BASE_URL} (CORS blocked, backend sleeping/down, or wrong Render URL). Check Render CORS_ORIGINS includes ${window.location.origin}.`;
  }
  return err?.message || fallback;
}

export default api;
