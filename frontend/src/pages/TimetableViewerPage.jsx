import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Download,
  Printer,
  Lock,
  Unlock,
  Undo2,
  Redo2,
  RefreshCw,
  AlertCircle,
  Loader2,
  Trash2,
} from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import TimetableGrid from '../components/TimetableGrid';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export default function TimetableViewerPage() {
  const { addToast } = useToast();
  const [searchParams] = useSearchParams();

  const [versions, setVersions] = useState([]);
  const [versionId, setVersionId] = useState(searchParams.get('version') || '');
  const [versionInfo, setVersionInfo] = useState(null);
  const [sessions, setSessions] = useState([]);

  const [years, setYears] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [classrooms, setClassrooms] = useState([]);
  const [labs, setLabs] = useState([]);
  const [batches, setBatches] = useState([]);
  const [shifts, setShifts] = useState([]);

  const [viewType, setViewType] = useState('division');
  const [targetId, setTargetId] = useState('');
  const [loading, setLoading] = useState(true);
  const [regenerating, setRegenerating] = useState(false);

  const [conflictAlert, setConflictAlert] = useState(null);
  const [undoStack, setUndoStack] = useState([]);
  const [redoStack, setRedoStack] = useState([]);

  // Edit Session Modal
  const [editSession, setEditSession] = useState(null);
  const [editForm, setEditForm] = useState({ day: 'Monday', period_number: 1, shift_id: '', room_id: '', teacher_ids: [], is_locked: false });

  const loadMetadata = async () => {
    const [vRes, yRes, dRes, tRes, cRes, lRes, bRes, shRes] = await Promise.all([
      api.get('/timetable/versions'),
      api.get('/academic/years'),
      api.get('/academic/divisions'),
      api.get('/teachers'),
      api.get('/classrooms'),
      api.get('/laboratories'),
      api.get('/academic/batches'),
      api.get('/shifts'),
    ]);
    setVersions(vRes.data);
    setYears(yRes.data);
    setDivisions(dRes.data);
    setTeachers(tRes.data);
    setClassrooms(cRes.data);
    setLabs(lRes.data);
    setBatches(bRes.data);
    setShifts(shRes.data);

    const chosenVer =
      searchParams.get('version') ||
      vRes.data.find((v) => v.is_active)?.id ||
      vRes.data[0]?.id ||
      '';
    setVersionId(chosenVer);
    if (!targetId && dRes.data.length > 0) {
      setTargetId(dRes.data[0].id);
    }
    return chosenVer;
  };

  const loadSessions = async (vid) => {
    if (!vid) {
      setSessions([]);
      setVersionInfo(null);
      return;
    }
    const res = await api.get(`/timetable/versions/${vid}`);
    setVersionInfo(res.data.version);
    setSessions(res.data.sessions);
  };

  useEffect(() => {
    setLoading(true);
    loadMetadata()
      .then((vid) => loadSessions(vid))
      .catch((err) => addToast(extractErrorMessage(err), 'error'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (versionId) {
      loadSessions(versionId).catch((err) => addToast(extractErrorMessage(err), 'error'));
    }
  }, [versionId]);

  const handleViewTypeChange = (vt) => {
    setViewType(vt);
    if (vt === 'department') setTargetId('');
    else if (vt === 'year') setTargetId(years[0]?.id || '');
    else if (vt === 'division') setTargetId(divisions[0]?.id || '');
    else if (vt === 'teacher') setTargetId(teachers[0]?.id || '');
    else if (vt === 'classroom') setTargetId(classrooms[0]?.id || '');
    else if (vt === 'laboratory') setTargetId(labs[0]?.id || '');
    else if (vt === 'batch') setTargetId(batches[0]?.id || '');
  };

  const filteredSessions = sessions.filter((s) => {
    if (viewType === 'department' || !targetId) return true;
    if (viewType === 'year') return s.academic_year_id === targetId;
    if (viewType === 'division') return s.division_id === targetId;
    if (viewType === 'teacher') return (s.teacher_ids || []).includes(targetId);
    if (viewType === 'classroom' || viewType === 'laboratory') return s.room_id === targetId;
    if (viewType === 'batch') return s.batch_id === targetId;
    return true;
  });

  const relevantShiftIds = new Set(filteredSessions.map((s) => s.shift_id));
  const displayShifts =
    relevantShiftIds.size > 0
      ? shifts.filter((sh) => relevantShiftIds.has(sh.id))
      : shifts.slice(0, 1);

  const applySessionUpdate = async (sessionId, prevSnapshot, patchPayload, recordUndo = true) => {
    setConflictAlert(null);
    try {
      const res = await api.put(`/timetable/sessions/${sessionId}`, patchPayload);
      const updated = res.data;
      setSessions((prev) => prev.map((s) => (s.id === sessionId ? updated : s)));
      if (recordUndo && prevSnapshot) {
        setUndoStack((st) => [
          ...st,
          {
            sessionId,
            prev: {
              day: prevSnapshot.day,
              period_number: prevSnapshot.period_number,
              shift_id: prevSnapshot.shift_id,
              room_id: prevSnapshot.room_id,
              teacher_ids: prevSnapshot.teacher_ids,
              is_locked: prevSnapshot.is_locked,
            },
            next: patchPayload,
          },
        ]);
        setRedoStack([]);
      }
      addToast('Session updated and validated', 'success');
      return true;
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setConflictAlert(detail?.message || extractErrorMessage(err));
      addToast(detail?.message || extractErrorMessage(err), 'error');
      return false;
    }
  };

  const handleDropSession = async (sessionId, target) => {
    const sess = sessions.find((s) => s.id === sessionId);
    if (!sess) return;
    if (sess.is_locked) {
      addToast('Session is locked. Unlock it before moving.', 'error');
      return;
    }
    await applySessionUpdate(sessionId, sess, target);
  };

  const handleToggleLock = async (sess) => {
    await applySessionUpdate(sess.id, sess, { is_locked: !sess.is_locked });
  };

  const openEditModal = (sess) => {
    setEditSession(sess);
    setEditForm({
      day: sess.day,
      period_number: sess.period_number,
      shift_id: sess.shift_id,
      room_id: sess.room_id,
      teacher_ids: sess.teacher_ids || [],
      is_locked: !!sess.is_locked,
    });
  };

  const saveEditModal = async (e) => {
    e.preventDefault();
    const ok = await applySessionUpdate(editSession.id, editSession, {
      ...editForm,
      period_number: Number(editForm.period_number),
    });
    if (ok) setEditSession(null);
  };

  const handleDeleteSession = async () => {
    if (!editSession) return;
    try {
      await api.delete(`/timetable/sessions/${editSession.id}`);
      setSessions((prev) => prev.filter((s) => s.id !== editSession.id));
      setEditSession(null);
      addToast('Session deleted', 'success');
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleUndo = async () => {
    if (undoStack.length === 0) return;
    const item = undoStack[undoStack.length - 1];
    const ok = await applySessionUpdate(item.sessionId, null, item.prev, false);
    if (ok) {
      setUndoStack((s) => s.slice(0, -1));
      setRedoStack((s) => [...s, item]);
    }
  };

  const handleRedo = async () => {
    if (redoStack.length === 0) return;
    const item = redoStack[redoStack.length - 1];
    const ok = await applySessionUpdate(item.sessionId, null, item.next, false);
    if (ok) {
      setRedoStack((s) => s.slice(0, -1));
      setUndoStack((s) => [...s, item]);
    }
  };

  const handleBulkLock = async (scope, locked) => {
    if (!versionId || !targetId) return;
    try {
      await api.post(`/timetable/versions/${versionId}/bulk-lock`, {
        scope,
        target_id: targetId,
        locked,
      });
      await loadSessions(versionId);
      addToast(`${scope} ${locked ? 'locked' : 'unlocked'}`, 'success');
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleRegenerateRemaining = async () => {
    if (!versionId) return;
    setRegenerating(true);
    setConflictAlert(null);
    try {
      const res = await api.post('/timetable/regenerate-remaining', {
        name: `${versionInfo?.name || 'Timetable'} (Regenerated)`,
        base_version_id: versionId,
      });
      const newVer = res.data.version;
      addToast(`Regenerated remaining sessions! Preserved ${res.data.locked_preserved_count} locked session(s).`, 'success');
      await loadMetadata();
      setVersionId(newVer.id);
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setConflictAlert(detail?.message || extractErrorMessage(err));
      addToast(detail?.message || extractErrorMessage(err), 'error');
    } finally {
      setRegenerating(false);
    }
  };

  const handleDownloadExport = async (format) => {
    try {
      const params = new URLSearchParams({
        version_id: versionId,
        view_type: viewType,
      });
      if (targetId) params.append('target_id', targetId);
      const res = await api.get(`/exports/${format}?${params.toString()}`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.download = `timetable_${viewType}.${format === 'excel' ? 'xlsx' : 'pdf'}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      addToast(`Exported ${format.toUpperCase()} successfully`, 'success');
    } catch (err) {
      addToast(extractErrorMessage(err, `Failed to export ${format}`), 'error');
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-slate-500 animate-fadeIn">
        <Loader2 className="w-7 h-7 animate-spin text-blue-600 mb-3" />
        <span className="text-sm font-medium">Loading college timetable...</span>
      </div>
    );
  }

  const targetOptions =
    viewType === 'year'
      ? years.map((y) => ({ id: y.id, label: `${y.name} (${y.code})` }))
      : viewType === 'division'
      ? divisions.map((d) => ({ id: d.id, label: d.code }))
      : viewType === 'teacher'
      ? teachers.map((t) => ({ id: t.id, label: t.name }))
      : viewType === 'classroom'
      ? classrooms.map((c) => ({ id: c.id, label: `${c.room_code} - ${c.name}` }))
      : viewType === 'laboratory'
      ? labs.map((l) => ({ id: l.id, label: `${l.lab_code} - ${l.name}` }))
      : viewType === 'batch'
      ? batches.map((b) => ({ id: b.id, label: b.code }))
      : [];

  const activeTargetLabel =
    viewType === 'department'
      ? 'Complete Department'
      : targetOptions.find((o) => o.id === targetId)?.label || viewType;

  const yearMap = Object.fromEntries(years.map((y) => [y.id, y]));

  return (
    <div className="space-y-5">
      {/* Header & Exports */}
      <div className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Timetable Viewer &amp; Editor</h1>
          <p className="text-xs text-slate-500">
            Official college-format weekly schedule. Drag sessions, click any block to edit, lock slots, or export PDF/Excel.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleUndo}
            disabled={undoStack.length === 0}
            className="px-3 py-1.5 rounded-xl border border-slate-300 bg-white text-xs font-medium inline-flex items-center gap-1 hover:bg-slate-50 transition disabled:opacity-40"
          >
            <Undo2 className="w-3.5 h-3.5" /> Undo
          </button>
          <button
            onClick={handleRedo}
            disabled={redoStack.length === 0}
            className="px-3 py-1.5 rounded-xl border border-slate-300 bg-white text-xs font-medium inline-flex items-center gap-1 hover:bg-slate-50 transition disabled:opacity-40"
          >
            <Redo2 className="w-3.5 h-3.5" /> Redo
          </button>
          <button
            onClick={handleRegenerateRemaining}
            disabled={regenerating || !versionId}
            className="px-3.5 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold inline-flex items-center gap-1.5 shadow-sm transition disabled:opacity-50"
          >
            {regenerating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            Regenerate Remaining Timetable
          </button>
          <button
            onClick={() => handleDownloadExport('pdf')}
            disabled={!versionId}
            className="px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold inline-flex items-center gap-1 shadow-sm transition"
          >
            <Download className="w-3.5 h-3.5" /> Export PDF
          </button>
          <button
            onClick={() => handleDownloadExport('excel')}
            disabled={!versionId}
            className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold inline-flex items-center gap-1 shadow-sm transition"
          >
            <Download className="w-3.5 h-3.5" /> Export Excel
          </button>
          <button
            onClick={() => window.print()}
            className="px-3 py-1.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium inline-flex items-center gap-1 transition"
          >
            <Printer className="w-3.5 h-3.5" /> Print
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-sm flex flex-wrap items-center gap-3 no-print">
        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500">Timetable Version</label>
          <select value={versionId} onChange={(e) => setVersionId(e.target.value)} className="mt-1 px-3 py-2 border border-slate-300 rounded-xl text-sm bg-white">
            {versions.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name} ({v.solver_status})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500">Perspective</label>
          <select value={viewType} onChange={(e) => handleViewTypeChange(e.target.value)} className="mt-1 px-3 py-2 border border-slate-300 rounded-xl text-sm bg-white">
            <option value="department">Department-Wide (All Divisions)</option>
            <option value="year">Year-Wise</option>
            <option value="division">Division-Wise</option>
            <option value="teacher">Teacher-Wise</option>
            <option value="classroom">Classroom-Wise</option>
            <option value="laboratory">Laboratory-Wise</option>
            <option value="batch">Batch-Wise</option>
          </select>
        </div>

        {viewType !== 'department' && (
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500">Select {viewType}</label>
            <select value={targetId} onChange={(e) => setTargetId(e.target.value)} className="mt-1 px-3 py-2 border border-slate-300 rounded-xl text-sm min-w-[200px] bg-white">
              {targetOptions.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>
        )}

        {(viewType === 'division' || viewType === 'teacher') && targetId && (
          <div className="ml-auto flex gap-2">
            <button
              onClick={() => handleBulkLock(viewType, true)}
              className="px-3 py-2 rounded-xl border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-900 text-xs font-semibold inline-flex items-center gap-1 transition"
            >
              <Lock className="w-3.5 h-3.5" /> Lock {viewType}
            </button>
            <button
              onClick={() => handleBulkLock(viewType, false)}
              className="px-3 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold inline-flex items-center gap-1 transition"
            >
              <Unlock className="w-3.5 h-3.5" /> Unlock {viewType}
            </button>
          </div>
        )}
      </div>

      {/* Conflict Alert */}
      {conflictAlert && (
        <div className="bg-rose-50 border border-rose-300 text-rose-900 rounded-2xl p-4 text-sm flex items-start gap-2.5 animate-fadeIn">
          <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold">Modification Blocked by Conflict Validator</div>
            <div className="text-xs mt-0.5">{conflictAlert}</div>
          </div>
        </div>
      )}

      {/* Grid(s) */}
      {!versionId ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center text-slate-500 text-sm">
          No timetable generated yet. Generate one from the &ldquo;Generate Timetable&rdquo; page.
        </div>
      ) : viewType === 'department' ? (
        <div className="space-y-8">
          {divisions.map((div) => {
            const divSessions = sessions.filter((s) => s.division_id === div.id);
            if (divSessions.length === 0) return null;
            const yr = yearMap[div.academic_year_id];
            const divShiftIds = new Set(divSessions.map((s) => s.shift_id));
            const divShifts = shifts.filter((sh) => divShiftIds.has(sh.id));
            return (
              <TimetableGrid
                key={div.id}
                sessions={divSessions}
                shifts={divShifts.length ? divShifts : shifts.slice(0, 1)}
                onSessionClick={openEditModal}
                onDropSession={handleDropSession}
                onToggleLock={handleToggleLock}
                headerInfo={{
                  title: versionInfo?.name || 'Department Timetable',
                  scopeLabel: `Division: ${div.code}`,
                  shiftLabel: divShifts.map((s) => s.name).join(' / '),
                  solverStatus: versionInfo?.solver_status,
                  score: versionInfo?.optimization_score,
                  subtitle: yr ? `${yr.name} • Semester ${yr.semester} • Strength: ${div.strength} Students` : `Strength: ${div.strength} Students`,
                  generatedAt: versionInfo?.created_at ? new Date(versionInfo.created_at).toLocaleDateString() : '',
                }}
              />
            );
          })}
        </div>
      ) : (
        <TimetableGrid
          sessions={filteredSessions}
          shifts={displayShifts}
          onSessionClick={openEditModal}
          onDropSession={handleDropSession}
          onToggleLock={handleToggleLock}
          headerInfo={{
            title: versionInfo?.name || 'Academic Timetable',
            scopeLabel: activeTargetLabel,
            shiftLabel: displayShifts.map((s) => s.name).join(' / '),
            solverStatus: versionInfo?.solver_status,
            score: versionInfo?.optimization_score,
            subtitle: `${filteredSessions.length} Scheduled Session(s) • Official College Table Format`,
            generatedAt: versionInfo?.created_at ? new Date(versionInfo.created_at).toLocaleDateString() : '',
          }}
        />
      )}

      {/* Edit Session Modal */}
      <Modal open={!!editSession} onClose={() => setEditSession(null)} title={`Edit Session: ${editSession?.subject_name || ''}`}>
        {editSession && (
          <form onSubmit={saveEditModal} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Day</label>
                <select value={editForm.day} onChange={(e) => setEditForm({ ...editForm, day: e.target.value })} className="w-full px-3 py-2 border rounded-xl text-sm">
                  {DAYS.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Start Period</label>
                <input type="number" min={1} max={10} value={editForm.period_number} onChange={(e) => setEditForm({ ...editForm, period_number: e.target.value })} className="w-full px-3 py-2 border rounded-xl text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Room / Lab</label>
                <select value={editForm.room_id} onChange={(e) => setEditForm({ ...editForm, room_id: e.target.value })} className="w-full px-3 py-2 border rounded-xl text-sm">
                  {editSession.session_type === 'practical'
                    ? labs.map((l) => <option key={l.id} value={l.id}>{l.lab_code} - {l.name}</option>)
                    : classrooms.map((c) => <option key={c.id} value={c.id}>{c.room_code} - {c.name}</option>)}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1.5">Assigned Teacher(s)</label>
              <div className="max-h-36 overflow-y-auto border rounded-xl p-2 grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {teachers.map((t) => (
                  <label key={t.id} className="flex items-center gap-2 text-xs p-1.5 rounded-lg hover:bg-slate-50 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={editForm.teacher_ids.includes(t.id)}
                      onChange={() => {
                        const has = editForm.teacher_ids.includes(t.id);
                        setEditForm({
                          ...editForm,
                          teacher_ids: has
                            ? editForm.teacher_ids.filter((id) => id !== t.id)
                            : [...editForm.teacher_ids, t.id],
                        });
                      }}
                    />
                    <span>{t.name}</span>
                  </label>
                ))}
              </div>
            </div>

            <label className="flex items-center gap-2 text-sm font-medium">
              <input type="checkbox" checked={editForm.is_locked} onChange={(e) => setEditForm({ ...editForm, is_locked: e.target.checked })} />
              Lock this session during partial regeneration
            </label>

            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                onClick={handleDeleteSession}
                className="px-3 py-2 rounded-xl border border-rose-200 text-rose-600 text-xs font-medium hover:bg-rose-50 inline-flex items-center gap-1 transition"
              >
                <Trash2 className="w-3.5 h-3.5" /> Delete Session
              </button>
              <div className="flex gap-2">
                <button type="button" onClick={() => setEditSession(null)} className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50 transition">Cancel</button>
                <button type="submit" className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-sm font-semibold transition">Save Changes</button>
              </div>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
