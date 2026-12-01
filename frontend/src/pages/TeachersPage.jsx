import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import ConfirmDialog from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export default function TeachersPage() {
  const { addToast } = useToast();
  const [teachers, setTeachers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDel, setConfirmDel] = useState(null);

  const emptyForm = {
    teacher_id: '',
    name: '',
    department_id: '',
    email: '',
    phone: '',
    available_days: [...DAYS],
    max_sessions_per_day: 4,
    max_sessions_per_week: 20,
    max_consecutive_sessions: 2,
    unavailable_slots: [],
    preferred_slots: [],
  };
  const [form, setForm] = useState(emptyForm);
  const [newUnavail, setNewUnavail] = useState({ day: 'Monday', period_number: 1, reason: '' });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [tRes, dRes] = await Promise.all([api.get('/teachers'), api.get('/academic/departments')]);
      setTeachers(tRes.data);
      setDepartments(dRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openModal = (t = null) => {
    setEditing(t);
    setForm(
      t
        ? { ...emptyForm, ...t }
        : { ...emptyForm, department_id: departments[0]?.id || '' }
    );
    setModalOpen(true);
  };

  const toggleDay = (day) => {
    const exists = form.available_days.includes(day);
    setForm({
      ...form,
      available_days: exists ? form.available_days.filter((d) => d !== day) : [...form.available_days, day],
    });
  };

  const addUnavailSlot = () => {
    setForm({
      ...form,
      unavailable_slots: [
        ...(form.unavailable_slots || []),
        { day: newUnavail.day, period_number: Number(newUnavail.period_number), reason: newUnavail.reason },
      ],
    });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        max_sessions_per_day: Number(form.max_sessions_per_day),
        max_sessions_per_week: Number(form.max_sessions_per_week),
        max_consecutive_sessions: Number(form.max_consecutive_sessions),
      };
      if (editing) {
        await api.put(`/teachers/${editing.id}`, payload);
        addToast('Teacher updated', 'success');
      } else {
        await api.post('/teachers', payload);
        addToast('Teacher added', 'success');
      }
      setModalOpen(false);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async () => {
    try {
      await api.delete(`/teachers/${confirmDel.id}`);
      addToast('Teacher deleted', 'success');
      setConfirmDel(null);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading faculty directory...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Teachers &amp; Availability</h1>
          <p className="text-sm text-slate-500">Manage faculty profiles, workload limits, available days, and blocked slots.</p>
        </div>
        <button onClick={() => openModal()} className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 inline-flex items-center gap-1.5">
          <Plus className="w-4 h-4" /> Add Teacher
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">ID</th>
              <th className="px-4 py-3 text-left">Faculty Name</th>
              <th className="px-4 py-3 text-left">Email</th>
              <th className="px-4 py-3 text-left">Limits (Day / Wk / Consec)</th>
              <th className="px-4 py-3 text-left">Unavailable Restrictions</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {teachers.map((t) => (
              <tr key={t.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold text-slate-900">{t.teacher_id}</td>
                <td className="px-4 py-3 font-medium text-slate-900">{t.name}</td>
                <td className="px-4 py-3 text-slate-600">{t.email}</td>
                <td className="px-4 py-3">
                  {t.max_sessions_per_day}/day &bull; {t.max_sessions_per_week}/wk &bull; {t.max_consecutive_sessions} consec
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {t.available_days?.length < 6 && <span className="mr-2 text-amber-700">{t.available_days.length} days</span>}
                  {t.unavailable_slots?.length > 0
                    ? t.unavailable_slots.map((u, idx) => `${u.day.slice(0, 3)} P${u.period_number || 'All'}`).join(', ')
                    : 'None'}
                </td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openModal(t)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600">
                    <Pencil className="w-4 h-4" />
                  </button>
                  <button onClick={() => setConfirmDel(t)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Teacher' : 'Add Teacher'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Teacher ID</label>
              <input required value={form.teacher_id} onChange={(e) => setForm({ ...form, teacher_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="T021" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Email</label>
              <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Phone (optional)</label>
              <input value={form.phone || ''} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Max / Day</label>
              <input type="number" min={1} max={12} value={form.max_sessions_per_day} onChange={(e) => setForm({ ...form, max_sessions_per_day: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Max / Week</label>
              <input type="number" min={1} max={50} value={form.max_sessions_per_week} onChange={(e) => setForm({ ...form, max_sessions_per_week: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Max Consecutive</label>
              <input type="number" min={1} max={8} value={form.max_consecutive_sessions} onChange={(e) => setForm({ ...form, max_consecutive_sessions: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">Available Days</label>
            <div className="flex flex-wrap gap-2">
              {DAYS.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => toggleDay(d)}
                  className={`px-3 py-1 rounded-full text-xs font-medium border ${
                    form.available_days.includes(d)
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-white text-slate-600 border-slate-300'
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>

          <div className="border-t pt-3">
            <label className="block text-xs font-medium text-slate-700 mb-1.5">Unavailable Time Slots</label>
            <div className="flex gap-2 mb-2">
              <select value={newUnavail.day} onChange={(e) => setNewUnavail({ ...newUnavail, day: e.target.value })} className="px-2 py-1.5 border rounded-lg text-xs">
                {DAYS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
              <input type="number" min={1} max={10} value={newUnavail.period_number} onChange={(e) => setNewUnavail({ ...newUnavail, period_number: e.target.value })} className="w-20 px-2 py-1.5 border rounded-lg text-xs" placeholder="Period" />
              <input value={newUnavail.reason} onChange={(e) => setNewUnavail({ ...newUnavail, reason: e.target.value })} className="flex-1 px-2 py-1.5 border rounded-lg text-xs" placeholder="Reason" />
              <button type="button" onClick={addUnavailSlot} className="px-3 py-1.5 bg-slate-800 text-white rounded-lg text-xs">Add</button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {(form.unavailable_slots || []).map((u, idx) => (
                <span key={idx} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-rose-50 text-rose-800 text-xs">
                  {u.day} P{u.period_number || 'All'}
                  <button
                    type="button"
                    onClick={() => setForm({ ...form, unavailable_slots: form.unavailable_slots.filter((_, i) => i !== idx) })}
                    className="text-rose-600 font-bold"
                  >
                    &times;
                  </button>
                </span>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save Teacher</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!confirmDel}
        title="Delete Teacher"
        message={`Delete teacher "${confirmDel?.name}"?`}
        onCancel={() => setConfirmDel(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
