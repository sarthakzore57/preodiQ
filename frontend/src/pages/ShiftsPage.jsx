import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Clock, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

export default function ShiftsPage() {
  const { addToast } = useToast();
  const [shifts, setShifts] = useState([]);
  const [years, setYears] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);

  const empty = {
    code: '',
    name: '',
    start_time: '07:30',
    end_time: '12:30',
    working_days: [...DAYS],
    lecture_duration_minutes: 55,
    num_periods: 5,
    breaks: [{ name: 'Short Break', after_period: 3, duration_minutes: 25 }],
    assigned_year_ids: [],
  };
  const [form, setForm] = useState(empty);

  const load = async () => {
    setLoading(true);
    try {
      const [sRes, yRes] = await Promise.all([api.get('/shifts'), api.get('/academic/years')]);
      setShifts(sRes.data);
      setYears(yRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openModal = (sh = null) => {
    setEditing(sh);
    setForm(sh ? { ...empty, ...sh } : empty);
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        lecture_duration_minutes: Number(form.lecture_duration_minutes),
        num_periods: Number(form.num_periods),
        breaks: (form.breaks || []).map((b) => ({
          ...b,
          after_period: Number(b.after_period),
          duration_minutes: Number(b.duration_minutes),
        })),
      };
      delete payload.period_slots;
      if (editing) {
        await api.put(`/shifts/${editing.id}`, payload);
        addToast('Shift updated', 'success');
      } else {
        await api.post('/shifts', payload);
        addToast('Shift created', 'success');
      }
      setModalOpen(false);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/shifts/${id}`);
      addToast('Shift deleted', 'success');
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading shifts...</div>;

  const yearMap = Object.fromEntries(years.map((y) => [y.id, y.code]));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Shifts &amp; Timings</h1>
          <p className="text-sm text-slate-500">Configure multi-shift schedules, period durations, breaks, and assigned academic years.</p>
        </div>
        <button onClick={() => openModal()} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 hover:bg-blue-700">
          <Plus className="w-4 h-4" /> Add Shift
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {shifts.map((sh) => (
          <div key={sh.id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-start justify-between mb-3">
              <div>
                <div className="flex items-center gap-2">
                  <Clock className="w-4 h-4 text-blue-600" />
                  <h3 className="font-bold text-slate-900">{sh.name}</h3>
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  Code: <span className="font-mono">{sh.code}</span> &bull; {sh.start_time} &ndash; {sh.end_time} &bull; {sh.num_periods} periods ({sh.lecture_duration_minutes} min)
                </div>
                <div className="text-xs text-slate-600 mt-1">
                  Assigned Years: {(sh.assigned_year_ids || []).map((id) => yearMap[id] || id).join(', ') || 'None'}
                </div>
              </div>
              <div className="flex gap-1">
                <button onClick={() => openModal(sh)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600"><Pencil className="w-4 h-4" /></button>
                <button onClick={() => handleDelete(sh.id)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600"><Trash2 className="w-4 h-4" /></button>
              </div>
            </div>

            <div className="border-t pt-3 space-y-1.5 text-xs">
              {(sh.period_slots || []).map((ps, idx) => (
                <div key={idx} className={`flex justify-between px-3 py-1.5 rounded ${ps.is_break ? 'bg-amber-50 text-amber-800 font-medium' : 'bg-slate-50 text-slate-700'}`}>
                  <span>{ps.label || (ps.is_break ? 'Break' : `Period ${ps.period_number}`)}</span>
                  <span>{ps.start_time} &ndash; {ps.end_time}</span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Shift' : 'Create Shift'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Shift Code</label>
              <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Shift Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-4 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Start Time</label>
              <input required value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="07:30" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">End Time</label>
              <input required value={form.end_time} onChange={(e) => setForm({ ...form, end_time: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="12:30" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Periods</label>
              <input type="number" min={1} max={12} value={form.num_periods} onChange={(e) => setForm({ ...form, num_periods: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Dur. (min)</label>
              <input type="number" min={20} max={180} value={form.lecture_duration_minutes} onChange={(e) => setForm({ ...form, lecture_duration_minutes: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save Shift</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
