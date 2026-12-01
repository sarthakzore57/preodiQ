import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Save, ArrowRight, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../components/Toast';

export default function ConfigWizardPage() {
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .get('/constraints')
      .then((res) => setConfig(res.data))
      .catch((err) => addToast(extractErrorMessage(err), 'error'))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put('/constraints', config);
      addToast('Scheduling configuration saved!', 'success');
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setSaving(false);
    }
  };

  if (loading || !config) {
    return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading configuration wizard...</div>;
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Timetable Configuration Wizard</h1>
        <p className="text-sm text-slate-500">Customize hard constraint enforcement, solver time budget, and soft optimization weights before generating.</p>
      </div>

      <form onSubmit={handleSave} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Solver Time Limit (seconds)</label>
            <input
              type="number"
              min={5}
              max={300}
              value={config.solver_time_limit_seconds}
              onChange={(e) => setConfig({ ...config, solver_time_limit_seconds: Number(e.target.value) })}
              className="w-full px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Max Consecutive Lectures / Div</label>
            <input
              type="number"
              min={1}
              max={8}
              value={config.max_consecutive_lectures_per_division}
              onChange={(e) => setConfig({ ...config, max_consecutive_lectures_per_division: Number(e.target.value) })}
              className="w-full px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Max Difficult Subjects / Day</label>
            <input
              type="number"
              min={1}
              max={6}
              value={config.max_difficult_subjects_per_day}
              onChange={(e) => setConfig({ ...config, max_difficult_subjects_per_day: Number(e.target.value) })}
              className="w-full px-3 py-2 border rounded-lg text-sm"
            />
          </div>
        </div>

        <div className="border-t pt-5">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Soft Constraint Optimization Weights (0 &ndash; 20)</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            {[
              ['spread_subjects_weight', 'Distribute Subjects Across Week'],
              ['practical_spread_weight', 'Distribute Practical Sessions Across Week'],
              ['avoid_student_gaps_weight', 'Avoid Unnecessary Division Gaps'],
              ['avoid_teacher_gaps_weight', 'Avoid Unnecessary Teacher Gaps'],
              ['preferred_slot_weight', 'Honor Teacher Preferred Slots'],
              ['avoid_excessive_shifts_weight', 'Avoid Multi-Shift Teacher Splits'],
              ['workload_balance_weight', 'Balance Daily Teacher Workload'],
              ['room_utilization_weight', 'Improve Classroom & Lab Utilization'],
            ].map(([key, label]) => (
              <div key={key} className="flex items-center justify-between gap-4 p-3 rounded-lg bg-slate-50 border border-slate-200">
                <span className="text-xs font-medium text-slate-700">{label}</span>
                <div className="flex items-center gap-2">
                  <input
                    type="range"
                    min={0}
                    max={20}
                    value={config[key] ?? 5}
                    onChange={(e) => setConfig({ ...config, [key]: Number(e.target.value) })}
                  />
                  <span className="w-6 text-right font-mono text-xs font-semibold">{config[key] ?? 5}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="border-t pt-4 flex items-center justify-between">
          <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={config.enforce_elective_sync}
              onChange={(e) => setConfig({ ...config, enforce_elective_sync: e.target.checked })}
            />
            Enforce Synchronized Elective Time Slots as Hard Constraint
          </label>
          <div className="flex gap-3">
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium inline-flex items-center gap-1.5"
            >
              <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Configuration'}
            </button>
            <button
              type="button"
              onClick={() => navigate('/generate')}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium inline-flex items-center gap-1.5"
            >
              Proceed to Generate <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
