import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import ConfirmDialog from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';

export default function LaboratoriesPage() {
  const { addToast } = useToast();
  const [labs, setLabs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDel, setConfirmDel] = useState(null);

  const empty = {
    lab_code: '',
    name: '',
    building: 'AI & DS Innovation Wing',
    floor: '2nd Floor',
    capacity: 25,
    room_type: 'computer_lab',
    equipmentText: 'Workstations (25), Projector',
  };
  const [form, setForm] = useState(empty);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get('/laboratories');
      setLabs(res.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openModal = (l = null) => {
    setEditing(l);
    setForm(l ? { ...l, equipmentText: (l.equipment || []).join(', ') } : empty);
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        capacity: Number(form.capacity),
        equipment: form.equipmentText.split(',').map((s) => s.trim()).filter(Boolean),
      };
      delete payload.equipmentText;
      if (editing) {
        await api.put(`/laboratories/${editing.id}`, payload);
        addToast('Laboratory updated', 'success');
      } else {
        await api.post('/laboratories', payload);
        addToast('Laboratory created', 'success');
      }
      setModalOpen(false);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async () => {
    try {
      await api.delete(`/laboratories/${confirmDel.id}`);
      addToast('Laboratory deleted', 'success');
      setConfirmDel(null);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading laboratories...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Laboratories</h1>
          <p className="text-sm text-slate-500">Configure computer, electronics, and specialized labs for practical sessions.</p>
        </div>
        <button onClick={() => openModal()} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 hover:bg-blue-700">
          <Plus className="w-4 h-4" /> Add Laboratory
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Lab Code</th>
              <th className="px-4 py-3 text-left">Name</th>
              <th className="px-4 py-3 text-left">Location</th>
              <th className="px-4 py-3 text-left">Lab Type</th>
              <th className="px-4 py-3 text-left">Capacity</th>
              <th className="px-4 py-3 text-left">Equipment</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {labs.map((l) => (
              <tr key={l.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold">{l.lab_code}</td>
                <td className="px-4 py-3 font-medium">{l.name}</td>
                <td className="px-4 py-3 text-slate-600">{l.building}, {l.floor}</td>
                <td className="px-4 py-3 capitalize">{l.room_type.replace('_', ' ')}</td>
                <td className="px-4 py-3">{l.capacity} students</td>
                <td className="px-4 py-3 text-xs text-slate-500">{(l.equipment || []).join(', ')}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openModal(l)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600"><Pencil className="w-4 h-4" /></button>
                  <button onClick={() => setConfirmDel(l)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600"><Trash2 className="w-4 h-4" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Laboratory' : 'Add Laboratory'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Lab Code</label>
              <input required value={form.lab_code} onChange={(e) => setForm({ ...form, lab_code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="LAB-C4" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Lab Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Building</label>
              <input value={form.building} onChange={(e) => setForm({ ...form, building: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Floor</label>
              <input value={form.floor} onChange={(e) => setForm({ ...form, floor: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Capacity</label>
              <input type="number" min={5} value={form.capacity} onChange={(e) => setForm({ ...form, capacity: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Lab Type</label>
              <select value={form.room_type} onChange={(e) => setForm({ ...form, room_type: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="computer_lab">Computer Lab</option>
                <option value="electronics_lab">Electronics Lab</option>
                <option value="specialized_lab">Specialized Lab</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Equipment (comma separated)</label>
              <input value={form.equipmentText} onChange={(e) => setForm({ ...form, equipmentText: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog open={!!confirmDel} title="Delete Laboratory" message={`Delete laboratory "${confirmDel?.name}"?`} onCancel={() => setConfirmDel(null)} onConfirm={handleDelete} />
    </div>
  );
}
