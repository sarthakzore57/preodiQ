import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import ConfirmDialog from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';

export default function ClassroomsPage() {
  const { addToast } = useToast();
  const [rooms, setRooms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [confirmDel, setConfirmDel] = useState(null);

  const empty = {
    room_code: '',
    name: '',
    building: 'Main Academic Block',
    floor: '1st Floor',
    capacity: 65,
    room_type: 'general_classroom',
    equipment: [],
    equipmentText: 'Projector, Whiteboard',
  };
  const [form, setForm] = useState(empty);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get('/classrooms');
      setRooms(res.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openModal = (r = null) => {
    setEditing(r);
    setForm(
      r
        ? { ...r, equipmentText: (r.equipment || []).join(', ') }
        : empty
    );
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
        await api.put(`/classrooms/${editing.id}`, payload);
        addToast('Classroom updated', 'success');
      } else {
        await api.post('/classrooms', payload);
        addToast('Classroom created', 'success');
      }
      setModalOpen(false);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async () => {
    try {
      await api.delete(`/classrooms/${confirmDel.id}`);
      addToast('Classroom deleted', 'success');
      setConfirmDel(null);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading classrooms...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Classrooms</h1>
          <p className="text-sm text-slate-500">Manage lecture halls, seminar rooms, capacities, and equipment.</p>
        </div>
        <button onClick={() => openModal()} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 hover:bg-blue-700">
          <Plus className="w-4 h-4" /> Add Classroom
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Code</th>
              <th className="px-4 py-3 text-left">Name</th>
              <th className="px-4 py-3 text-left">Location</th>
              <th className="px-4 py-3 text-left">Type</th>
              <th className="px-4 py-3 text-left">Capacity</th>
              <th className="px-4 py-3 text-left">Equipment</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {rooms.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold">{r.room_code}</td>
                <td className="px-4 py-3 font-medium">{r.name}</td>
                <td className="px-4 py-3 text-slate-600">{r.building}, {r.floor}</td>
                <td className="px-4 py-3 capitalize">{r.room_type.replace('_', ' ')}</td>
                <td className="px-4 py-3">{r.capacity} seats</td>
                <td className="px-4 py-3 text-xs text-slate-500">{(r.equipment || []).join(', ')}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openModal(r)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600"><Pencil className="w-4 h-4" /></button>
                  <button onClick={() => setConfirmDel(r)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600"><Trash2 className="w-4 h-4" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Classroom' : 'Add Classroom'}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Room Code</label>
              <input required value={form.room_code} onChange={(e) => setForm({ ...form, room_code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="CR-108" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Room Name</label>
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
              <label className="block text-xs font-medium text-slate-700 mb-1">Room Type</label>
              <select value={form.room_type} onChange={(e) => setForm({ ...form, room_type: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="general_classroom">General Classroom</option>
                <option value="seminar_room">Seminar Room</option>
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

      <ConfirmDialog open={!!confirmDel} title="Delete Classroom" message={`Delete classroom "${confirmDel?.name}"?`} onCancel={() => setConfirmDel(null)} onConfirm={handleDelete} />
    </div>
  );
}
