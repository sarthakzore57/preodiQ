import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { GraduationCap, Lock, Mail, AlertCircle, Loader2, ShieldCheck, Cpu, CalendarCheck2, Wifi, WifiOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import api, { API_BASE_URL, extractErrorMessage } from '../api/client';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@aids.college.edu');
  const [password, setPassword] = useState('Admin@123');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [serverStatus, setServerStatus] = useState({ state: 'checking', text: `Checking backend (${API_BASE_URL})...` });

  const checkBackend = async () => {
    setServerStatus({ state: 'checking', text: `Connecting to ${API_BASE_URL}...` });
    try {
      const res = await api.get('/health', { timeout: 65000 });
      if (res.data?.status === 'ok') {
        setServerStatus({ state: 'online', text: `Connected to ${API_BASE_URL}` });
      } else {
        setServerStatus({ state: 'error', text: `Unexpected response from ${API_BASE_URL}` });
      }
    } catch (err) {
      setServerStatus({ state: 'error', text: extractErrorMessage(err, `Failed to reach ${API_BASE_URL}`) });
    }
  };

  useEffect(() => {
    checkBackend();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      setError(extractErrorMessage(err, 'Invalid credentials'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-navy-900 to-blue-950 flex items-center justify-center p-4 relative overflow-hidden">
      <div className="absolute -top-32 -left-32 w-96 h-96 bg-blue-600/20 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-32 -right-32 w-96 h-96 bg-indigo-600/20 rounded-full blur-3xl pointer-events-none" />

      <div className="relative z-10 w-full max-w-4xl grid grid-cols-1 lg:grid-cols-2 bg-white/95 backdrop-blur-xl rounded-3xl shadow-2xl border border-white/20 overflow-hidden animate-scaleIn">
        {/* Left Brand Panel */}
        <div className="hidden lg:flex flex-col justify-between p-10 bg-gradient-to-br from-slate-900 via-navy-900 to-blue-950 text-white">
          <div>
            <div className="flex items-center gap-3 mb-8">
              <div className="p-3 rounded-2xl bg-gradient-to-br from-blue-500 to-indigo-600 text-white shadow-lg shadow-blue-500/30">
                <GraduationCap className="w-7 h-7" />
              </div>
              <div>
                <h1 className="text-xl font-bold tracking-tight">EduSchedule Pro</h1>
                <p className="text-xs text-blue-200/80">College Timetable Generator</p>
              </div>
            </div>

            <h2 className="text-2xl font-bold leading-snug mb-3">
              Global Constraint-Based Academic Scheduling
            </h2>
            <p className="text-sm text-slate-300 leading-relaxed mb-8">
              Coordinate every academic year, division, practical batch, faculty member, lab, shift, and synchronized elective simultaneously.
            </p>

            <div className="space-y-4 text-xs text-slate-200">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-white/10"><Cpu className="w-4 h-4 text-blue-300" /></div>
                <span>Google OR-Tools CP-SAT Multi-Shift Optimizer</span>
              </div>
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-white/10"><ShieldCheck className="w-4 h-4 text-emerald-300" /></div>
                <span>Independent Zero-Clash Verification &amp; Feasibility Report</span>
              </div>
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-white/10"><CalendarCheck2 className="w-4 h-4 text-violet-300" /></div>
                <span>College-Format Table Views, PDF &amp; Excel Exports</span>
              </div>
            </div>
          </div>

          <div className="text-[11px] text-slate-400">
            AI &amp; DS Department Edition &bull; FastAPI + React + MongoDB
          </div>
        </div>

        {/* Right Sign-In Form */}
        <div className="p-7 sm:p-10 flex flex-col justify-center">
          <div className="flex lg:hidden items-center gap-3 mb-6">
            <div className="p-2.5 rounded-xl bg-blue-600 text-white shadow-md">
              <GraduationCap className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-900">EduSchedule Pro</h1>
              <p className="text-xs text-slate-500">College Timetable Management</p>
            </div>
          </div>

          <h2 className="text-xl font-bold text-slate-900 mb-1">Administrator Sign In</h2>
          <p className="text-sm text-slate-500 mb-4">Enter your administrator credentials to access the scheduling console.</p>

          {/* Live Backend Connectivity Diagnostic Banner */}
          <div
            className={`mb-4 px-3 py-2 rounded-xl border text-xs flex items-center justify-between gap-2 ${
              serverStatus.state === 'online'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                : serverStatus.state === 'checking'
                ? 'bg-amber-50 border-amber-200 text-amber-800'
                : 'bg-rose-50 border-rose-200 text-rose-800'
            }`}
          >
            <div className="flex items-center gap-2 min-w-0">
              {serverStatus.state === 'online' && <Wifi className="w-3.5 h-3.5 shrink-0 text-emerald-600" />}
              {serverStatus.state === 'checking' && <Loader2 className="w-3.5 h-3.5 shrink-0 animate-spin text-amber-600" />}
              {serverStatus.state === 'error' && <WifiOff className="w-3.5 h-3.5 shrink-0 text-rose-600" />}
              <span className="break-words">{serverStatus.text}</span>
            </div>
            {serverStatus.state === 'error' && (
              <button type="button" onClick={checkBackend} className="underline font-semibold shrink-0">
                Retry
              </button>
            )}
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2 animate-fadeIn">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span className="break-words">{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
                  placeholder="admin@aids.college.edu"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition"
                  placeholder="Enter password"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-lg shadow-blue-600/25 transition-all disabled:opacity-60"
            >
              {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 p-4 rounded-xl bg-slate-50 border border-slate-200/90 text-xs text-slate-600">
            <div className="font-semibold text-slate-800 mb-1">Demo Administrator Credentials</div>
            <div>
              Email: <code className="text-blue-700 font-mono font-semibold">admin@aids.college.edu</code>
            </div>
            <div>
              Password: <code className="text-blue-700 font-mono font-semibold">Admin@123</code>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
