import React, { useState } from 'react';
import { Database, Loader2, ShieldCheck } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/Toast';

export default function SettingsPage() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [seeding, setSeeding] = useState(false);

  const handleReseed = async () => {
    setSeeding(true);
    try {
      await api.post('/demo/seed?reset=true&generate_timetable=false');
      await api.post('/timetable/generate', {
        name: 'AI & DS Department Demo Timetable',
        time_limit_seconds: 45,
      });
      addToast('Demo database reset, seeded, and timetable generated!', 'success');
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">System Settings</h1>
        <p className="text-sm text-slate-500">Administrator account details and demo dataset management.</p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
        <div className="flex items-center gap-2 font-semibold text-slate-800">
          <ShieldCheck className="w-5 h-5 text-blue-600" /> Active Administrator
        </div>
        <div className="text-sm text-slate-600">
          <div><strong>Name:</strong> {user?.full_name}</div>
          <div><strong>Email:</strong> {user?.email}</div>
          <div><strong>Role:</strong> {user?.role}</div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
        <div className="font-semibold text-slate-800">Demo Dataset &amp; Generator Reset</div>
        <p className="text-sm text-slate-500">
          Reset the database to the complete AI &amp; DS Department demo dataset (4 years, 10 divisions, 20 teachers, 26 subjects, 7 classrooms, 7 labs, 2 shifts, 2 synchronized electives) and generate the validated timetable.
        </p>
        <button
          onClick={handleReseed}
          disabled={seeding}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium disabled:opacity-60"
        >
          {seeding ? <Loader2 className="w-4 h-4 animate-spin" /> : <Database className="w-4 h-4" />}
          {seeding ? 'Resetting & Generating...' : 'Reset & Seed AI & DS Demo Data'}
        </button>
      </div>
    </div>
  );
}
