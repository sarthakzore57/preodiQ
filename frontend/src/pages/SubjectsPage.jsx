import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import ConfirmDialog from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';

export default function SubjectsPage() {
  const { addToast } = useToast();
  const [subjects, setSubjects] = useState([]);
  const [years, setYears] = useState([]);
  const [yearFilter, setYearFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDel, setConfirmDel] = useState(null);

  const emptyForm = {
    code: '',
    name: '',
    academic_year_id: '',
    semester: 1,
    subject_type: 'theory',
    theory_sessions_per_week: 3,
    practical_sessions_per_week: 0,
    lecture_duration_periods: 1,
    practical_duration_periods: 2,
    required_classroom_type: 'general_classroom',
    required_lab_type: '',
    is_elective: false,
    priority: 1,
    difficulty_level: 'normal',
    full_division_practical: false,
  };
  const [form, setForm] = useState(emptyForm);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [sRes, yRes] = await Promise.all([api.get('/subjects'), api.get('/academic/years')]);
      setSubjects(sRes.data);
      setYears(yRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openModal = (subj = null) => {
    setEditing(subj);
    setForm(
      subj
        ? { ...emptyForm, ...subj, required_lab_type: subj.required_lab_type || '' }
        : { ...emptyForm, academic_year_id: years[0]?.id || '', semester: years[0]?.semester || 1 }
    );
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        semester: Number(form.semester),
        theory_sessions_per_week: Number(form.theory_sessions_per_week),
        practical_sessions_per_week: Number(form.practical_sessions_per_week),
        lecture_duration_periods: Number(form.lecture_duration_periods),
        practical_duration_periods: Number(form.practical_duration_periods),
        priority: Number(form.priority),
        required_lab_type: form.required_lab_type || null,
      };
      if (editing) {
        await api.put(`/subjects/${editing.id}`, payload);
        addToast('Subject updated', 'success');
      } else {
        await api.post('/subjects', payload);
        addToast('Subject created', 'success');
      }
      setModalOpen(false);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async () => {
    try {
      await api.delete(`/subjects/${confirmDel.id}`);
      addToast('Subject deleted', 'success');
      setConfirmDel(null);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const yearMap = Object.fromEntries(years.map((y) => [y.id, y]));
  const filtered = yearFilter ? subjects.filter((s) => s.academic_year_id === yearFilter) : subjects;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading subjects...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Subjects Master</h1>
          <p className="text-sm text-slate-500">Configure theory, practical, combined, and elective subject specifications.</p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={yearFilter}
            onChange={(e) => setYearFilter(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
          >
            <option value="">All Academic Years</option>
            {years.map((y) => (
              <option key={y.id} value={y.id}>{y.name} ({y.code})</option>
            ))}
          </select>
          <button onClick={() => openModal()} className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 inline-flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add Subject
          </button>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Code</th>
              <th className="px-4 py-3 text-left">Subject Name</th>
              <th className="px-4 py-3 text-left">Year</th>
              <th className="px-4 py-3 text-left">Type</th>
              <th className="px-4 py-3 text-left">Theory / Wk</th>
              <th className="px-4 py-3 text-left">Practical / Wk</th>
              <th className="px-4 py-3 text-left">Lab Type</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {filtered.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold text-slate-900">{s.code}</td>
                <td className="px-4 py-3 font-medium">
                  {s.name}
                  {s.is_elective && (
                    <span className="ml-2 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-violet-100 text-violet-700">Elective</span>
                  )}
                </td>
                <td className="px-4 py-3">{yearMap[s.academic_year_id]?.code || '-'} (Sem {s.semester})</td>
                <td className="px-4 py-3 capitalize">{s.subject_type}</td>
                <td className="px-4 py-3">{s.theory_sessions_per_week} ({s.lecture_duration_periods}p)</td>
                <td className="px-4 py-3">{s.practical_sessions_per_week} ({s.practical_duration_periods}p)</td>
                <td className="px-4 py-3 text-xs text-slate-500">{s.required_lab_type || '-'}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openModal(s)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600">
                    <Pencil className="w-4 h-4" />
                  </button>
                  <button onClick={() => setConfirmDel(s)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Subject' : 'Add Subject'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Subject Code</label>
              <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="TY-ML" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Subject Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="Machine Learning" />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Academic Year</label>
              <select required value={form.academic_year_id} onChange={(e) => setForm({ ...form, academic_year_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                {years.map((y) => (
                  <option key={y.id} value={y.id}>{y.name} ({y.code})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Semester</label>
              <input type="number" min={1} max={10} value={form.semester} onChange={(e) => setForm({ ...form, semester: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Type</label>
              <select value={form.subject_type} onChange={(e) => setForm({ ...form, subject_type: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="theory">Theory</option>
                <option value="practical">Practical</option>
                <option value="combined">Combined</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-4 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Theory / Wk</label>
              <input type="number" min={0} value={form.theory_sessions_per_week} onChange={(e) => setForm({ ...form, theory_sessions_per_week: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Lecture Dur.</label>
              <input type="number" min={1} max={4} value={form.lecture_duration_periods} onChange={(e) => setForm({ ...form, lecture_duration_periods: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Practical / Wk</label>
              <input type="number" min={0} value={form.practical_sessions_per_week} onChange={(e) => setForm({ ...form, practical_sessions_per_week: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Prac. Dur.</label>
              <input type="number" min={1} max={6} value={form.practical_duration_periods} onChange={(e) => setForm({ ...form, practical_duration_periods: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Required Classroom Type</label>
              <select value={form.required_classroom_type} onChange={(e) => setForm({ ...form, required_classroom_type: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="general_classroom">General Classroom</option>
                <option value="seminar_room">Seminar Room</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Required Lab Type</label>
              <select value={form.required_lab_type} onChange={(e) => setForm({ ...form, required_lab_type: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="">None / Any Lab</option>
                <option value="computer_lab">Computer Lab</option>
                <option value="electronics_lab">Electronics Lab</option>
                <option value="specialized_lab">Specialized Lab</option>
              </select>
            </div>
          </div>

          <div className="flex items-center gap-6 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.is_elective} onChange={(e) => setForm({ ...form, is_elective: e.target.checked })} />
              Elective Subject
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.full_division_practical} onChange={(e) => setForm({ ...form, full_division_practical: e.target.checked })} />
              Full-Division Practical
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save Subject</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!confirmDel}
        title="Delete Subject"
        message={`Delete subject "${confirmDel?.name}"? Associated allocations will also be removed.`}
        onCancel={() => setConfirmDel(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
