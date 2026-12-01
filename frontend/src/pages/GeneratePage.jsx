import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Cpu, ShieldCheck, AlertTriangle, CheckCircle2, History, Loader2, ArrowRight, Printer, Download } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import TimetableGrid from '../components/TimetableGrid';
import { useToast } from '../components/Toast';

export default function GeneratePage() {
  const { addToast } = useToast();
  const navigate = useNavigate();
  const [name, setName] = useState('AI & DS Department Timetable');
  const [timeLimit, setTimeLimit] = useState(30);
  const [feasibility, setFeasibility] = useState(null);
  const [versions, setVersions] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [shifts, setShifts] = useState([]);
  const [previewDivId, setPreviewDivId] = useState('');
  const [previewSessions, setPreviewSessions] = useState([]);
  const [checking, setChecking] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [genError, setGenError] = useState(null);

  const loadMetadata = async () => {
    try {
      const [vRes, dRes, shRes] = await Promise.all([
        api.get('/timetable/versions'),
        api.get('/academic/divisions'),
        api.get('/shifts'),
      ]);
      setVersions(vRes.data);
      setDivisions(dRes.data);
      setShifts(shRes.data);
      if (dRes.data.length > 0 && !previewDivId) {
        setPreviewDivId(dRes.data[0].id);
      }
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  useEffect(() => {
    loadMetadata();
  }, []);

  const runFeasibility = async () => {
    setChecking(true);
    setGenError(null);
    try {
      const res = await api.post('/timetable/feasibility');
      setFeasibility(res.data);
      if (res.data.is_feasible) {
        addToast('Feasibility check passed!', 'success');
      } else {
        addToast(`Found ${res.data.errors.length} feasibility issue(s)`, 'error');
      }
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setChecking(false);
    }
  };

  const handleGenerate = async () => {
    setGenerating(true);
    setGenError(null);
    try {
      const res = await api.post('/timetable/generate', {
        name,
        time_limit_seconds: Number(timeLimit),
      });
      setLastResult(res.data);
      addToast(`Timetable generated (${res.data.solver_status}, score ${res.data.optimization_score})`, 'success');
      const [verRes] = await Promise.all([
        api.get(`/timetable/versions/${res.data.version.id}`),
        loadMetadata(),
      ]);
      setPreviewSessions(verRes.data.sessions || []);
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setGenError(detail || { message: extractErrorMessage(err) });
      addToast(detail?.message || extractErrorMessage(err), 'error');
    } finally {
      setGenerating(false);
    }
  };

  const activateVersion = async (vid) => {
    try {
      await api.post(`/timetable/versions/${vid}/activate`);
      addToast('Timetable version activated', 'success');
      loadMetadata();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDownload = async (format) => {
    if (!lastResult?.version?.id) return;
    try {
      const params = new URLSearchParams({
        version_id: lastResult.version.id,
        view_type: previewDivId ? 'division' : 'department',
      });
      if (previewDivId) params.append('target_id', previewDivId);
      const res = await api.get(`/exports/${format}?${params.toString()}`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.download = `timetable_college.${format === 'excel' ? 'xlsx' : 'pdf'}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const activeDiv = divisions.find((d) => d.id === previewDivId);
  const filteredPreview = previewDivId
    ? previewSessions.filter((s) => s.division_id === previewDivId)
    : previewSessions;
  const previewShiftIds = new Set(filteredPreview.map((s) => s.shift_id));
  const previewShifts = previewShiftIds.size > 0 ? shifts.filter((sh) => previewShiftIds.has(sh.id)) : shifts.slice(0, 1);

  return (
    <div className="space-y-6">
      <div className="no-print">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Generate Department Timetable</h1>
        <p className="text-sm text-slate-500">
          Validate feasibility and solve all years, divisions, batches, labs, shifts, and electives globally via OR-Tools CP-SAT.
        </p>
      </div>

      {/* Controls Card */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4 no-print">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Timetable Version Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-3.5 py-2.5 border border-slate-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 outline-none transition"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1.5">Solver Time Limit (s)</label>
            <input
              type="number"
              min={5}
              max={300}
              value={timeLimit}
              onChange={(e) => setTimeLimit(e.target.value)}
              className="w-full px-3.5 py-2.5 border border-slate-300 rounded-xl text-sm focus:ring-2 focus:ring-blue-500 outline-none transition"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={runFeasibility}
            disabled={checking}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-800 text-sm font-medium transition disabled:opacity-60"
          >
            {checking ? <Loader2 className="w-4 h-4 animate-spin text-blue-600" /> : <ShieldCheck className="w-4 h-4 text-blue-600" />}
            Run Feasibility Checker
          </button>

          <button
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white text-sm font-semibold shadow-md shadow-blue-600/25 transition-all disabled:opacity-60"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Cpu className="w-4 h-4" />}
            {generating ? 'Optimizing Global Schedule...' : 'Generate Complete Timetable'}
          </button>
        </div>
      </div>

      {/* Feasibility Result */}
      {feasibility && (
        <div className={`rounded-2xl border p-5 animate-fadeInUp no-print ${feasibility.is_feasible ? 'bg-emerald-50 border-emerald-200' : 'bg-rose-50 border-rose-200'}`}>
          <div className="flex items-center gap-2 font-semibold text-sm">
            {feasibility.is_feasible ? (
              <CheckCircle2 className="w-5 h-5 text-emerald-600" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-rose-600" />
            )}
            <span>{feasibility.summary}</span>
          </div>
          {feasibility.errors?.length > 0 && (
            <div className="mt-3 space-y-2">
              {feasibility.errors.map((err, i) => (
                <div key={i} className="bg-white p-3 rounded-xl border border-rose-200 text-xs">
                  <div className="font-semibold text-rose-800">
                    {err.conflict_type} {err.affected_division ? `• ${err.affected_division}` : ''} {err.subject ? `• ${err.subject}` : ''}
                  </div>
                  <div className="text-slate-700 mt-0.5">{err.explanation}</div>
                  <div className="text-blue-700 mt-0.5">Fix: {err.suggested_correction}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Generation Error */}
      {genError && (
        <div className="rounded-2xl border border-rose-300 bg-rose-50 p-5 space-y-2 animate-fadeInUp no-print">
          <div className="font-semibold text-rose-900 text-sm flex items-center gap-2">
            <AlertTriangle className="w-5 h-5" />
            {genError.message || 'Generation Failed'} ({genError.solver_status || 'INFEASIBLE'})
          </div>
          {(genError.issues || []).map((iss, idx) => (
            <div key={idx} className="bg-white p-3 rounded-xl border border-rose-200 text-xs">
              <div className="font-semibold text-rose-800">{iss.conflict_type}</div>
              <div className="text-slate-700">{iss.explanation}</div>
              {iss.suggested_correction && <div className="text-blue-700 mt-0.5">Suggested: {iss.suggested_correction}</div>}
            </div>
          ))}
        </div>
      )}

      {/* Immediate College Timetable Table Preview after Generation */}
      {lastResult && (
        <div className="space-y-4 animate-fadeInUp">
          <div className="bg-white rounded-2xl border border-emerald-200 p-5 shadow-sm no-print">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="text-xs font-bold text-emerald-700 uppercase tracking-wider">Independent Validation Passed</div>
                <h3 className="text-lg font-bold text-slate-900 mt-0.5">{lastResult.version.name}</h3>
                <p className="text-xs text-slate-600 mt-1">
                  Status: <strong>{lastResult.solver_status}</strong> &bull; Optimization Score:{' '}
                  <strong>{lastResult.optimization_score}/100</strong> &bull; Scheduled:{' '}
                  <strong>{lastResult.version.metrics?.scheduled_sessions}</strong> sessions &bull; Zero hard conflicts
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={previewDivId}
                  onChange={(e) => setPreviewDivId(e.target.value)}
                  className="px-3 py-2 border border-slate-300 rounded-xl text-xs font-medium bg-white"
                >
                  {divisions.map((d) => (
                    <option key={d.id} value={d.id}>
                      Division {d.code}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => handleDownload('pdf')}
                  className="px-3 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium inline-flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" /> PDF
                </button>
                <button
                  onClick={() => handleDownload('excel')}
                  className="px-3 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium inline-flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" /> Excel
                </button>
                <button
                  onClick={() => window.print()}
                  className="px-3 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium inline-flex items-center gap-1"
                >
                  <Printer className="w-3.5 h-3.5" /> Print
                </button>
                <button
                  onClick={() => navigate(`/viewer?version=${lastResult.version.id}`)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
                >
                  Open Full Editor <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>

          {filteredPreview.length > 0 && (
            <TimetableGrid
              sessions={filteredPreview}
              shifts={previewShifts}
              allowDrag={false}
              headerInfo={{
                title: lastResult.version.name,
                scopeLabel: activeDiv ? `Division: ${activeDiv.code}` : 'Department Schedule',
                shiftLabel: previewShifts.map((s) => s.name).join(' / '),
                solverStatus: lastResult.solver_status,
                score: lastResult.optimization_score,
                subtitle: `Strength: ${activeDiv?.strength || 60} Students • Academic Timetable Format`,
                generatedAt: new Date(lastResult.version.created_at).toLocaleDateString(),
              }}
            />
          )}
        </div>
      )}

      {/* Version History */}
      <div className="bg-white rounded-2xl border border-slate-200/90 shadow-sm overflow-hidden no-print">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center gap-2 bg-slate-50/70">
          <History className="w-4 h-4 text-slate-600" />
          <h2 className="text-sm font-semibold text-slate-800">Timetable Version History ({versions.length})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Name</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Score</th>
                <th className="px-4 py-3 text-left">Sessions</th>
                <th className="px-4 py-3 text-left">Created</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {versions.map((v) => (
                <tr key={v.id} className="hover:bg-slate-50 transition">
                  <td className="px-4 py-3 font-medium">
                    {v.name}
                    {v.is_active && (
                      <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-100 text-emerald-800">Active</span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{v.solver_status}</td>
                  <td className="px-4 py-3 font-semibold">{v.optimization_score}/100</td>
                  <td className="px-4 py-3">{v.metrics?.scheduled_sessions}</td>
                  <td className="px-4 py-3 text-xs text-slate-500">{new Date(v.created_at).toLocaleString()}</td>
                  <td className="px-4 py-3 text-right space-x-2">
                    {!v.is_active && (
                      <button onClick={() => activateVersion(v.id)} className="px-2.5 py-1 rounded-lg border border-slate-300 text-xs hover:bg-slate-100 transition">
                        Restore / Activate
                      </button>
                    )}
                    <button onClick={() => navigate(`/viewer?version=${v.id}`)} className="px-3 py-1 rounded-lg bg-blue-600 text-white text-xs font-medium hover:bg-blue-700 transition">
                      View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
