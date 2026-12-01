import React, { useEffect, useState } from 'react';
import { ShieldAlert, CheckCircle2, RefreshCw, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useToast } from '../components/Toast';

export default function ConflictReportsPage() {
  const { addToast } = useToast();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);

  const runCheck = async () => {
    setLoading(true);
    try {
      const res = await api.post('/timetable/feasibility');
      setReport(res.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runCheck();
  }, []);

  if (loading) return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Running conflict diagnostics...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Conflict &amp; Feasibility Reports</h1>
          <p className="text-sm text-slate-500">Pre-generation validation across rooms, labs, teacher capacities, durations, and elective synchronization.</p>
        </div>
        <button onClick={runCheck} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 hover:bg-blue-700">
          <RefreshCw className="w-4 h-4" /> Re-Run Diagnostics
        </button>
      </div>

      {report?.is_feasible ? (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-6 flex items-center gap-3">
          <CheckCircle2 className="w-7 h-7 text-emerald-600 shrink-0" />
          <div>
            <div className="font-bold text-emerald-900">Zero Blocking Conflicts Detected</div>
            <div className="text-sm text-emerald-700 mt-0.5">{report.summary}</div>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {(report?.errors || []).map((err, idx) => (
            <div key={idx} className="bg-white rounded-xl border border-rose-200 p-4 shadow-sm">
              <div className="flex items-center gap-2 text-rose-700 font-semibold text-sm">
                <ShieldAlert className="w-4 h-4" />
                <span>{err.conflict_type}</span>
                {err.affected_year && <span className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded text-xs">{err.affected_year}</span>}
                {err.affected_division && <span className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded text-xs">{err.affected_division}</span>}
              </div>
              <p className="text-sm text-slate-700 mt-1">{err.explanation}</p>
              <p className="text-xs text-blue-700 mt-1 font-medium">Suggested Correction: {err.suggested_correction}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
