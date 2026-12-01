import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, Loader2 } from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import Modal from '../components/Modal';
import ConfirmDialog from '../components/ConfirmDialog';
import { useToast } from '../components/Toast';

export default function AcademicStructurePage() {
  const { addToast } = useToast();
  const [departments, setDepartments] = useState([]);
  const [years, setYears] = useState([]);
  const [divisions, setDivisions] = useState([]);
  const [shifts, setShifts] = useState([]);
  const [loading, setLoading] = useState(true);

  const [yearModal, setYearModal] = useState(false);
  const [editYear, setEditYear] = useState(null);
  const [yearForm, setYearForm] = useState({ department_id: '', code: '', name: '', semester: 1, shift_id: '', order: 1 });

  const [divModal, setDivModal] = useState(false);
  const [editDiv, setEditDiv] = useState(null);
  const [divForm, setDivForm] = useState({ department_id: '', academic_year_id: '', code: '', name: '', strength: 60, shift_id: '' });

  const [deptModal, setDeptModal] = useState(false);
  const [deptForm, setDeptForm] = useState({ code: '', name: '', hod_name: '', description: '' });

  const [confirmDel, setConfirmDel] = useState(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [dRes, yRes, divRes, shRes] = await Promise.all([
        api.get('/academic/departments'),
        api.get('/academic/years'),
        api.get('/academic/divisions'),
        api.get('/shifts'),
      ]);
      setDepartments(dRes.data);
      setYears(yRes.data);
      setDivisions(divRes.data);
      setShifts(shRes.data);
    } catch (err) {
      addToast(extractErrorMessage(err, 'Failed to load academic structure'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const saveDept = async (e) => {
    e.preventDefault();
    try {
      await api.post('/academic/departments', deptForm);
      addToast('Department created', 'success');
      setDeptModal(false);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const openYearModal = (y = null) => {
    setEditYear(y);
    setYearForm(
      y
        ? { department_id: y.department_id, code: y.code, name: y.name, semester: y.semester, shift_id: y.shift_id || '', order: y.order }
        : { department_id: departments[0]?.id || '', code: '', name: '', semester: 1, shift_id: shifts[0]?.id || '', order: years.length + 1 }
    );
    setYearModal(true);
  };

  const saveYear = async (e) => {
    e.preventDefault();
    try {
      const payload = { ...yearForm, semester: Number(yearForm.semester), order: Number(yearForm.order), shift_id: yearForm.shift_id || null };
      if (editYear) {
        await api.put(`/academic/years/${editYear.id}`, payload);
        addToast('Academic year updated', 'success');
      } else {
        await api.post('/academic/years', payload);
        addToast('Academic year created', 'success');
      }
      setYearModal(false);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const openDivModal = (d = null) => {
    setEditDiv(d);
    setDivForm(
      d
        ? { department_id: d.department_id, academic_year_id: d.academic_year_id, code: d.code, name: d.name, strength: d.strength, shift_id: d.shift_id || '' }
        : { department_id: departments[0]?.id || '', academic_year_id: years[0]?.id || '', code: '', name: '', strength: 60, shift_id: '' }
    );
    setDivModal(true);
  };

  const saveDiv = async (e) => {
    e.preventDefault();
    try {
      const payload = { ...divForm, strength: Number(divForm.strength), shift_id: divForm.shift_id || null };
      if (editDiv) {
        await api.put(`/academic/divisions/${editDiv.id}`, payload);
        addToast('Division updated', 'success');
      } else {
        await api.post('/academic/divisions', payload);
        addToast('Division created', 'success');
      }
      setDivModal(false);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  const handleDelete = async () => {
    if (!confirmDel) return;
    try {
      await api.delete(confirmDel.url);
      addToast(`${confirmDel.label} deleted`, 'success');
      setConfirmDel(null);
      loadAll();
    } catch (err) {
      addToast(extractErrorMessage(err), 'error');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading academic structure...
      </div>
    );
  }

  const shiftMap = Object.fromEntries(shifts.map((s) => [s.id, s.name]));
  const yearMap = Object.fromEntries(years.map((y) => [y.id, y]));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Academic Structure</h1>
          <p className="text-sm text-slate-500">Manage departments, academic years, semesters, divisions, and shift assignments.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setDeptModal(true)} className="px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-sm font-medium hover:bg-slate-50">
            + Department
          </button>
          <button onClick={() => openYearModal()} className="px-3.5 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 inline-flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add Year
          </button>
          <button onClick={() => openDivModal()} className="px-3.5 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 inline-flex items-center gap-1.5">
            <Plus className="w-4 h-4" /> Add Division
          </button>
        </div>
      </div>

      {/* Departments */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-800 mb-3">Departments</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {departments.map((d) => (
            <div key={d.id} className="p-4 rounded-lg border border-slate-200 bg-slate-50/70 flex justify-between items-start">
              <div>
                <div className="font-bold text-slate-900">{d.name} ({d.code})</div>
                <div className="text-xs text-slate-500 mt-0.5">HOD: {d.hod_name || 'Not set'}</div>
                {d.description && <div className="text-xs text-slate-600 mt-1">{d.description}</div>}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Academic Years */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-800">Academic Years ({years.length})</h2>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Code</th>
              <th className="px-4 py-3 text-left">Name</th>
              <th className="px-4 py-3 text-left">Semester</th>
              <th className="px-4 py-3 text-left">Default Shift</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {years.map((y) => (
              <tr key={y.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-semibold text-slate-900">{y.code}</td>
                <td className="px-4 py-3">{y.name}</td>
                <td className="px-4 py-3">Sem {y.semester}</td>
                <td className="px-4 py-3 text-slate-600">{shiftMap[y.shift_id] || 'Default'}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => openYearModal(y)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600">
                    <Pencil className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setConfirmDel({ url: `/academic/years/${y.id}`, label: y.name })}
                    className="p-1.5 rounded hover:bg-rose-50 text-rose-600"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Divisions */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200">
          <h2 className="text-sm font-semibold text-slate-800">Divisions ({divisions.length})</h2>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Division Code</th>
              <th className="px-4 py-3 text-left">Academic Year</th>
              <th className="px-4 py-3 text-left">Strength</th>
              <th className="px-4 py-3 text-left">Assigned Shift</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {divisions.map((div) => {
              const yr = yearMap[div.academic_year_id];
              return (
                <tr key={div.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-semibold text-slate-900">{div.code}</td>
                  <td className="px-4 py-3">{yr ? `${yr.name} (${yr.code})` : div.academic_year_id}</td>
                  <td className="px-4 py-3">{div.strength} students</td>
                  <td className="px-4 py-3 text-slate-600">{shiftMap[div.shift_id || yr?.shift_id] || 'Default'}</td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button onClick={() => openDivModal(div)} className="p-1.5 rounded hover:bg-slate-100 text-slate-600">
                      <Pencil className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => setConfirmDel({ url: `/academic/divisions/${div.id}`, label: div.code })}
                      className="p-1.5 rounded hover:bg-rose-50 text-rose-600"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Modals */}
      <Modal open={deptModal} onClose={() => setDeptModal(false)} title="Create Department">
        <form onSubmit={saveDept} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Code</label>
              <input required value={deptForm.code} onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="AIDS" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">HOD Name</label>
              <input value={deptForm.hod_name} onChange={(e) => setDeptForm({ ...deptForm, hod_name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Department Name</label>
            <input required value={deptForm.name} onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setDeptModal(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save</button>
          </div>
        </form>
      </Modal>

      <Modal open={yearModal} onClose={() => setYearModal(false)} title={editYear ? 'Edit Academic Year' : 'Add Academic Year'}>
        <form onSubmit={saveYear} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Code</label>
              <input required value={yearForm.code} onChange={(e) => setYearForm({ ...yearForm, code: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="FY" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Semester</label>
              <input type="number" min={1} max={10} required value={yearForm.semester} onChange={(e) => setYearForm({ ...yearForm, semester: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Year Name</label>
            <input required value={yearForm.name} onChange={(e) => setYearForm({ ...yearForm, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="First Year" />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Default Shift</label>
              <select value={yearForm.shift_id} onChange={(e) => setYearForm({ ...yearForm, shift_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="">Auto / Default</option>
                {shifts.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Display Order</label>
              <input type="number" min={1} value={yearForm.order} onChange={(e) => setYearForm({ ...yearForm, order: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setYearModal(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save</button>
          </div>
        </form>
      </Modal>

      <Modal open={divModal} onClose={() => setDivModal(false)} title={editDiv ? 'Edit Division' : 'Add Division'}>
        <form onSubmit={saveDiv} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Academic Year</label>
              <select required value={divForm.academic_year_id} onChange={(e) => setDivForm({ ...divForm, academic_year_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                {years.map((y) => (
                  <option key={y.id} value={y.id}>{y.name} ({y.code})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Division Code</label>
              <input required value={divForm.code} onChange={(e) => setDivForm({ ...divForm, code: e.target.value, name: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" placeholder="FY-A" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Student Strength</label>
              <input type="number" min={1} max={300} required value={divForm.strength} onChange={(e) => setDivForm({ ...divForm, strength: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Shift Override</label>
              <select value={divForm.shift_id} onChange={(e) => setDivForm({ ...divForm, shift_id: e.target.value })} className="w-full px-3 py-2 border rounded-lg text-sm">
                <option value="">Inherit from Year</option>
                {shifts.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setDivModal(false)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
            <button type="submit" className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium">Save</button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={!!confirmDel}
        title="Delete Record"
        message={`Are you sure you want to delete "${confirmDel?.label}"? Related child records may also be removed.`}
        onCancel={() => setConfirmDel(null)}
        onConfirm={handleDelete}
      />
    </div>
  );
}
