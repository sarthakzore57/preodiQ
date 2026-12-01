import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Sparkles, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

export default function ElectivesPage() {
  const { addToast } = useToast();
  const [electives, setElectives] = useState([]);
  const [years, setYears] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [classrooms, setClassrooms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    code: '',
    name: '',
    academic_year_id: '',
    division_ids: [],
    sessions_per_week: 3,
    duration_periods: 1,
    synchronize_divisions: true,
    options: [],
  });

  const load = async () => {
    setLoading(true);
    try {
      const [eRes, yRes, dRes, sRes, tRes, cRes] = await Promise.all([
        api.get('/electives'),
        api.get('/academic/years'),
        api.get('/academic/divisions'),
        api.get('/subjects'),
        api.get('/teachers'),
        api.get('/classrooms'),
      ]);
      setElectives(eRes.data);
      setYears(yRes.data);
      setDivisions(dRes.data);
      setSubjects(sRes.data);
      setTeachers(tRes.data);
      setClassrooms(cRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const toggleSync = async (eg) => {
    try {
      await api.put(`/electives/${eg.id}`, { synchronize_divisions: !eg.synchronize_divisions });
      addToast(`Synchronization ${!eg.synchronize_divisions ? 'enabled' : 'disabled'} for ${eg.name}`, 'success');
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post('/electives', {
        ...form,
        sessions_per_week: Number(form.sessions_per_week),
        duration_periods: Number(form.duration_periods),
      });
      addToast('Elective group created', 'success');
      setModalOpen(false);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/electives/${id}`);
      addToast('Elective group deleted', 'success');
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading electives...</div>;

  const yearMap = Object.fromEntries(years.map((y) => [y.id, y.code]));
  const divMap = Object.fromEntries(divisions.map((d) => [d.id, d.code]));
  const subjMap = Object.fromEntries(subjects.map((s) => [s.id, s.name]));
  const teacherMap = Object.fromEntries(teachers.map((t) => [t.id, t.name]));
  const roomMap = Object.fromEntries(classrooms.map((c) => [c.id, c.room_code]));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Elective Groups &amp; Synchronization</h1>
          <p className="text-sm text-slate-500">Schedule parallel elective tracks simultaneously across participating divisions without clashes.</p>
        </div>
        <button
          onClick={() => {
            const yr = years[2] || years[0];
            const yrDivs = divisions.filter((d) => d.academic_year_id === yr?.id).map((d) => d.id);
            setForm({
              code: '',
              name: '',
              academic_year_id: yr?.id || '',
              division_ids: yrDivs,
              sessions_per_week: 2,
              duration_periods: 1,
              synchronize_divisions: true,
              options: [],
            });
            setModalOpen(true);
          }}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 hover:bg-blue-700"
        >
          <Plus className="w-4 h-4" /> Add Elective Group
        </button>
      </div>

      <div className="space-y-4">
        {electives.map((eg) => (
          <div key={eg.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
              <div>
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-violet-600" />
                  <h3 className="font-bold text-slate-900">{eg.name}</h3>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-xs font-mono">{eg.code}</span>
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  Year: {yearMap[eg.academic_year_id] || '-'} &bull; Divisions: {(eg.division_ids || []).map((id) => divMap[id] || id).join(', ')} &bull; {eg.sessions_per_week} sessions/wk ({eg.duration_periods}p)
                </div>
              </div>
              <div className="flex items-center gap-3">
                <button
                  onClick={() => toggleSync(eg)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                    eg.synchronize_divisions
                      ? 'bg-violet-50 border-violet-300 text-violet-800'
                      : 'bg-slate-50 border-slate-300 text-slate-600'
                  }`}
                >
                  {eg.synchronize_divisions ? 'Hard Sync Enabled' : 'Sync Disabled'}
                </button>
                <button onClick={() => handleDelete(eg.id)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {(eg.options || []).map((opt, idx) => (
                <div key={idx} className="p-3 rounded-lg bg-violet-50/50 border border-violet-200 text-xs">
                  <div className="font-semibold text-violet-950">{opt.student_group_name}</div>
                  <div className="text-slate-700 mt-1">{subjMap[opt.subject_id] || opt.subject_id}</div>
                  <div className="text-slate-500 mt-0.5">
                    Teacher: {(opt.teacher_ids || []).map((id) => teacherMap[id] || id).join(', ')}
                  </div>
                  <div className="text-slate-500">Room: {roomMap[opt.classroom_id] || 'Auto'}</div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Elective Group">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Code</label>
              <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="TY-EL2" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Academic Year</label>
              <select
                value={form.academic_year_id}
                onChange={(e) => {
                  const yid = e.target.value;
                  setForm({
                    ...form,
                    academic_year_id: yid,
                    division_ids: divisions.filter((d) => d.academic_year_id === yid).map((d) => d.id),
                  });
                }}
                className="w-full px-3 py-2 border rounded-lg text-sm"
              >
                {years.map((y) => <option key={y.id} value={y.id}>{y.code}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Sessions / Wk</label>
              <input type="number" min={1} value={form.sessions_per_week} onChange={(e) => setForm({ ...form, sessions_per_week: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Duration (Periods)</label>
              <input type="number" min={1} value={form.duration_periods} onChange={(e) => setForm({ ...form, duration_periods: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.synchronize_divisions} onChange={(e) => setForm({ ...form, synchronize_divisions: e.target.checked })} />
            Synchronize all participating divisions into the exact same time slot
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save Elective Group</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
