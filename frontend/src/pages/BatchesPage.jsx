import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import { useToast } from '../components/Toast';

export default function BatchesPage() {
  const { addToast } = useToast();
  const [batches, setBatches] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({ division_id: '', academic_year_id: '', code: '', name: '', strength: 20 });

  const load = async () => {
    setLoading(true);
    try {
      const [bRes, dRes] = await Promise.all([api.get('/academic/batches'), api.get('/academic/divisions')]);
      setBatches(bRes.data);
      setDivisions(dRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const div = divisions.find((d) => d.id === form.division_id);
      await api.post('/academic/batches', {
        ...form,
        academic_year_id: div?.academic_year_id || form.academic_year_id,
        strength: Number(form.strength),
      });
      addToast('Practical batch created', 'success');
      setModalOpen(false);
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.delete(`/academic/batches/${id}`);
      addToast('Batch deleted', 'success');
      load();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) return <div className="flex justify-center py-16 text-slate-500"><Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading batches...</div>;

  const divMap = Object.fromEntries(divisions.map((d) => [d.id, d.code]));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Practical Batches</h1>
          <p className="text-sm text-slate-500">Divide classes into practical batches for parallel laboratory scheduling.</p>
        </div>
        <button
          onClick={() => {
            setForm({ division_id: divisions[0]?.id || '', academic_year_id: divisions[0]?.academic_year_id || '', code: '', name: '', strength: 20 });
            setModalOpen(true);
          }}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium inline-flex items-center gap-1.5 hover:bg-blue-700"
        >
          <Plus className="w-4 h-4" /> Add Batch
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Batch Code</th>
              <th className="px-4 py-3 text-left">Name</th>
              <th className="px-4 py-3 text-left">Division</th>
              <th className="px-4 py-3 text-left">Strength</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {batches.map((b) => (
              <tr key={b.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-semibold">{b.code}</td>
                <td className="px-4 py-3">{b.name}</td>
                <td className="px-4 py-3 font-medium">{divMap[b.division_id] || b.division_id}</td>
                <td className="px-4 py-3">{b.strength} students</td>
                <td className="px-4 py-3 text-right">
                  <button onClick={() => handleDelete(b.id)} className="p-1.5 rounded hover:bg-rose-50 text-rose-600"><Trash2 className="w-4 h-4" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Practical Batch">
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Division</label>
            <select required value={form.division_id} onChange={(e) => setForm({ ...form, division_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
              {divisions.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Batch Code</label>
              <input required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="FY-A4" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Display Name</label>
              <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="Batch A4" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Strength</label>
              <input type="number" min={1} value={form.strength} onChange={(e) => setForm({ ...form, strength: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
