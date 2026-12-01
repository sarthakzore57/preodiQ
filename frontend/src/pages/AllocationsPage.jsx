import React, { useEffect, useState } from 'react';
import { Plus, Trash2, AlertTriangle, CheckCircle2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

export default function AllocationsPage() {
  const { addToast } = useToast();
  const [allocations, setAllocations] = useState([]);
  const [summary, setSummary] = useState({ missing_allocations: [], teacher_workloads: [] });
  const [subjects, setSubjects] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [batches, setBatches] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [labs, setLabs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    subject_id: '',
    academic_year_id: '',
    division_id: '',
    batch_id: '',
    session_category: 'theory',
    teacher_ids: [],
    preferred_room_id: '',
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [aRes, sumRes, sRes, dRes, bRes, tRes, lRes] = await Promise.all([
        api.get('/allocations'),
        api.get('/allocations/summary'),
        api.get('/subjects'),
        api.get('/academic/divisions'),
        api.get('/academic/batches'),
        api.get('/teachers'),
        api.get('/laboratories'),
      ]);
      setAllocations(aRes.data);
      setSummary(sumRes.data);
      setSubjects(sRes.data);
      setDivisions(dRes.data);
      setBatches(bRes.data);
      setTeachers(tRes.data);
      setLabs(lRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const toggleTeacher = (tid) => {
    const exists = form.teacher_ids.includes(tid);
    setForm({
      ...form,
      teacher_ids: exists ? form.teacher_ids.filter((t) => t !== tid) : [...form.teacher_ids, tid],
    });
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const subj = subjects.find((s) => s.id === form.subject_id);
      await api.post('/allocations', {
        ...form,
        academic_year_id: subj?.academic_year_id || form.academic_year_id,
        batch_id: form.batch_id || null,
        preferred_room_id: form.preferred_room_id || null,
      });
      addToast('Allocation created', 'success');
      setModalOpen(false);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/allocations/${id}`);
      addToast('Allocation removed', 'success');
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading allocations...
      </div>
    );
  }

  const divBatches = batches.filter((b) => b.division_id === form.division_id);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Subject &ndash; Teacher Allocations</h1>
          <p className="text-sm text-slate-500">Map Subject &rarr; Year &rarr; Division &rarr; Batch &rarr; Teacher(s) including joint teaching.</p>
        </div>
        <button
          onClick={() => {
            setForm({
              subject_id: subjects[0]?.id || '',
              academic_year_id: subjects[0]?.academic_year_id || '',
              division_id: divisions[0]?.id || '',
              batch_id: '',
              session_category: 'theory',
              teacher_ids: teachers[0] ? [teachers[0].id] : [],
              preferred_room_id: '',
            });
            setModalOpen(true);
          }}
          className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 inline-flex items-center gap-1.5"
        >
          <Plus className="w-4 h-4" /> New Allocation
        </button>
      </div>

      {/* Missing Allocations Alert */}
      {summary.missing_allocations.length > 0 ? (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
          <div className="flex items-center gap-2 font-semibold text-amber-900 text-sm mb-2">
            <AlertTriangle className="w-4 h-4 text-amber-600" />
            {summary.missing_allocations.length} Missing Teacher Allocation(s) Detected
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2 text-xs text-amber-800">
            {summary.missing_allocations.slice(0, 9).map((m, idx) => (
              <div key={idx} className="bg-white/70 px-3 py-1.5 rounded border border-amber-200">
                {m.division_code} {m.batch_code ? `(${m.batch_code})` : ''} &bull; {m.subject_name} ({m.session_category})
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3.5 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          All applicable subjects, divisions, and practical batches have valid teacher allocations.
        </div>
      )}

      {/* Teacher Workload Summary */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-800 mb-3">Allocated Teacher Weekly Workload</h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-2.5 text-xs">
          {summary.teacher_workloads.map((w) => (
            <div
              key={w.teacher_id}
              className={`p-2.5 rounded-lg border ${
                w.overloaded ? 'bg-rose-50 border-rose-200 text-rose-900' : 'bg-slate-50 border-slate-200 text-slate-800'
              }`}
            >
              <div className="font-semibold truncate">{w.name}</div>
              <div className="mt-1">
                <span className="font-bold">{w.allocated_periods}</span> / {w.max_sessions_per_week} periods
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Allocations Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Division / Batch</th>
              <th className="px-4 py-3 text-left">Subject</th>
              <th className="px-4 py-3 text-left">Category</th>
              <th className="px-4 py-3 text-left">Assigned Teacher(s)</th>
              <th className="px-4 py-3 text-left">Weekly Req.</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {allocations.map((a) => (
              <tr key={a.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-semibold text-slate-900">
                  {a.division_code} {a.batch_code ? <span className="text-xs font-normal text-slate-500">({a.batch_code})</span> : ''}
                </td>
                <td className="px-4 py-3">
                  <span className="font-mono text-xs text-slate-500 mr-1.5">{a.subject_code}</span>
                  {a.subject_name}
                </td>
                <td className="px-4 py-3 capitalize">{a.session_category}</td>
                <td className="px-4 py-3">
                  {(a.teacher_names || []).join(', ')}
                  {a.is_joint_teaching && (
                    <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-100 text-amber-800">Joint</span>
                  )}
                </td>
                <td className="px-4 py-3">{a.effective_sessions_per_week} &times; {a.effective_duration_periods}p</td>
                <td className="px-4 py-3 text-right">
                  <button onClick={() => handleDelete(a.id)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Subject Allocation">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Subject</label>
              <select required value={form.subject_id} onChange={(e) => setForm({ ...form, subject_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>{s.code} - {s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Session Category</label>
              <select value={form.session_category} onChange={(e) => setForm({ ...form, session_category: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="theory">Theory</option>
                <option value="practical">Practical</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Division</label>
              <select required value={form.division_id} onChange={(e) => setForm({ ...form, division_id: e.target.value, batch_id: '' })} className="w-full px-3 py-2 border rounded-lg text-sm">
                {divisions.map((d) => (
                  <option key={d.id} value={d.id}>{d.code}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Practical Batch (Optional)</label>
              <select value={form.batch_id} onChange={(e) => setForm({ ...form, batch_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="">Full Division</option>
                {divBatches.map((b) => (
                  <option key={b.id} value={b.id}>{b.code}</option>
                ))}
              </select>
            </div>
          </div>

          {form.session_category === 'practical' && (
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Preferred / Required Laboratory (Optional)</label>
              <select value={form.preferred_room_id} onChange={(e) => setForm({ ...form, preferred_room_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="">Auto-Select Compatible Lab</option>
                {labs.map((l) => (
                  <option key={l.id} value={l.id}>{l.lab_code} - {l.name}</option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">Assign Teacher(s) — select multiple for joint teaching</label>
            <div className="max-h-40 overflow-y-auto border rounded-lg p-2 grid grid-cols-2 gap-1.5">
              {teachers.map((t) => (
                <label key={t.id} className="flex items-center gap-2 text-xs p-1 rounded hover:bg-slate-50 cursor-pointer">
                  <input type="checkbox" checked={form.teacher_ids.includes(t.id)} onChange={() => toggleTeacher(t.id)} />
                  <span>{t.name}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Create Allocation</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
