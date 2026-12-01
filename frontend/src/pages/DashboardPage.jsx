import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  BookOpen,
  Users,
  DoorOpen,
  FlaskConical,
  CalendarCheck2,
  AlertTriangle,
  Cpu,
  Database,
  ArrowRight,
  Loader2,
  CheckCircle2,
  Layers,
  Award,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../components/Toast';

const PIE_COLORS = ['#2563eb', '#10b981', '#7c3aed', '#f59e0b'];

export default function DashboardPage() {
  const { addToast } = useToast();
  const [summary, setSummary] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [sumRes, anaRes] = await Promise.all([
        api.get('/dashboard/summary'),
        api.get('/dashboard/analytics'),
      ]);
      setSummary(sumRes.data);
      setAnalytics(anaRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load dashboard'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSeedDemo = async () => {
    setSeeding(true);
    try {
      await api.post('/demo/seed?reset=true&generate_timetable=false');
      await api.post('/timetable/generate', {
        name: 'AI & DS Department Demo Timetable',
        time_limit_seconds: 60,
      });
      addToast('AI & DS demo data seeded and department timetable generated!', 'success');
      await loadData();
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to seed demo data'), 'error');
    } finally {
      setSeeding(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-72 text-slate-500 animate-fadeIn">
        <Loader2 className="w-7 h-7 animate-spin text-blue-600 mb-3" />
        <span className="text-sm font-medium">Loading department metrics...</span>
      </div>
    );
  }

  const counts = summary?.counts || {};
  const util = summary?.utilization || {};
  const latest = summary?.latest_timetable;

  const statCards = [
    { label: 'Academic Years', value: counts.academic_years ?? 0, icon: Building2, color: 'bg-blue-50 text-blue-600 ring-blue-100' },
    { label: 'Divisions', value: counts.divisions ?? 0, icon: Layers, color: 'bg-indigo-50 text-indigo-600 ring-indigo-100' },
    { label: 'Teachers', value: counts.teachers ?? 0, icon: Users, color: 'bg-emerald-50 text-emerald-600 ring-emerald-100' },
    { label: 'Subjects', value: counts.subjects ?? 0, icon: BookOpen, color: 'bg-violet-50 text-violet-600 ring-violet-100' },
    { label: 'Classrooms', value: counts.classrooms ?? 0, icon: DoorOpen, color: 'bg-sky-50 text-sky-600 ring-sky-100' },
    { label: 'Laboratories', value: counts.laboratories ?? 0, icon: FlaskConical, color: 'bg-teal-50 text-teal-600 ring-teal-100' },
    { label: 'Scheduled Sessions', value: counts.scheduled_sessions ?? 0, icon: CalendarCheck2, color: 'bg-blue-50 text-blue-700 ring-blue-100' },
    { label: 'Pending Sessions', value: counts.pending_sessions ?? 0, icon: AlertTriangle, color: 'bg-amber-50 text-amber-600 ring-amber-100' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Department Dashboard</h1>
          <p className="text-sm text-slate-500">Real-time overview of academic resources, scheduling status, and utilization.</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={handleSeedDemo}
            disabled={seeding}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-sm font-medium shadow-sm transition-all hover:-translate-y-0.5 disabled:opacity-60"
          >
            {seeding ? <Loader2 className="w-4 h-4 animate-spin text-blue-600" /> : <Database className="w-4 h-4 text-blue-600" />}
            {seeding ? 'Seeding & Generating...' : 'Load AI & DS Demo Dataset'}
          </button>
          <Link
            to="/generate"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white text-sm font-semibold shadow-md shadow-blue-600/20 transition-all hover:-translate-y-0.5"
          >
            <Cpu className="w-4 h-4" />
            Generate Timetable
          </Link>
        </div>
      </div>

      {/* Stat Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {statCards.map((c, idx) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className={`bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all animate-fadeInUp stagger-${(idx % 4) + 1}`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{c.label}</span>
                <div className={`p-2 rounded-xl ring-1 ${c.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="text-2xl sm:text-3xl font-bold text-slate-900 mt-2 tracking-tight">{c.value}</div>
            </div>
          );
        })}
      </div>

      {/* Conflicts, Utilization & Latest Timetable */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm hover:shadow-md transition">
          <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Scheduling Conflicts</div>
          <div className="flex items-center gap-3 mt-2">
            <span className={`text-3xl font-bold ${(counts.scheduling_conflicts || 0) === 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
              {counts.scheduling_conflicts ?? 0}
            </span>
            {(counts.scheduling_conflicts || 0) === 0 ? (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5" /> Clash-Free
              </span>
            ) : (
              <Link to="/conflicts" className="text-xs text-rose-600 underline font-medium">
                View Conflict Report
              </Link>
            )}
          </div>
          <div className="mt-4 pt-4 border-t border-slate-100 grid grid-cols-2 gap-3 text-sm">
            <div className="p-2.5 rounded-xl bg-slate-50">
              <div className="text-[11px] text-slate-500">Teacher Utilization</div>
              <div className="text-lg font-bold text-slate-900 mt-0.5">{util.teacher_utilization_pct ?? 0}%</div>
            </div>
            <div className="p-2.5 rounded-xl bg-slate-50">
              <div className="text-[11px] text-slate-500">Room &amp; Lab Util.</div>
              <div className="text-lg font-bold text-slate-900 mt-0.5">{util.room_utilization_pct ?? 0}%</div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-2 bg-gradient-to-br from-slate-900 via-navy-900 to-slate-900 text-white rounded-2xl p-6 shadow-md flex flex-col justify-between">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs font-semibold text-blue-300 uppercase tracking-wider">Latest Generated Timetable</div>
              {latest && (
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-blue-500/20 text-blue-100 border border-blue-400/30">
                  <Award className="w-3.5 h-3.5 text-amber-300" />
                  {latest.solver_status} &bull; Score {latest.optimization_score}/100
                </span>
              )}
            </div>
            {latest ? (
              <div className="mt-3">
                <h3 className="text-xl font-bold text-white tracking-tight">{latest.name}</h3>
                <p className="text-xs text-slate-300 mt-1.5">
                  Generated on {new Date(latest.created_at).toLocaleString()} &bull; {latest.metrics?.scheduled_sessions} sessions scheduled &bull; Solve time {latest.metrics?.solve_time_seconds}s
                </p>
              </div>
            ) : (
              <div className="mt-3 text-sm text-slate-300">
                No timetable generated yet. Click &ldquo;Load AI &amp; DS Demo Dataset&rdquo; or go to &ldquo;Generate Timetable&rdquo;.
              </div>
            )}
          </div>
          {latest && (
            <div className="mt-5 flex flex-wrap gap-3">
              <Link
                to="/viewer"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-sm transition"
              >
                Open College Timetable Table <ArrowRight className="w-3.5 h-3.5" />
              </Link>
              <Link
                to="/analytics"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-white text-xs font-medium border border-white/15 transition"
              >
                View Detailed Analytics
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">Teacher Weekly Workload (Periods Assigned vs Max)</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(analytics?.teacher_workload || []).slice(0, 12)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} angle={-20} textAnchor="end" height={55} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="assigned_periods" name="Assigned Periods" fill="#2563eb" radius={[6, 6, 0, 0]} />
                <Bar dataKey="max_periods" name="Max Limit" fill="#cbd5e1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">Session Mix by Category</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={analytics?.session_types || []}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={45}
                  outerRadius={85}
                  paddingAngle={3}
                  label
                >
                  {(analytics?.session_types || []).map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
