import { useState } from 'react';
import { Download, Package, Plus, RotateCcw, Trash2, Upload, X } from 'lucide-react';
import { createShipment, deleteShipment, resetDemoData, shipmentTemplateUrl, uploadShipmentsFile } from '../api/client.js';

export default function ShipmentsView({ shipments = [], nodes = [], onReload }) {
  const [badgeFilter, setBadgeFilter] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [showAdd, setShowAdd] = useState(false);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetMsg, setResetMsg] = useState('');
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    reference_name: '',
    origin_code: 'CNSHA',
    dest_code: 'NLRTM',
    cargo_type: 'standard',
    weight_tonnes: 12,
    cargo_value_usd: 350000,
    sla_max_hours: 720,
    sla_penalty_per_day_usd: 8000,
    budget_cap_usd: 55000,
    requires_cold_chain: false,
    is_hazmat: false,
    priority: 'high',
  });

  const filtered = shipments.filter((s) => !badgeFilter || s.badge === badgeFilter);

  const handleFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError('');
    setUploadResult(null);
    try {
      const res = await uploadShipmentsFile(file);
      setUploadResult(res);
      await onReload();
    } catch (err) {
      setError(err.message || 'Upload failed.');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const handleDelete = async (id) => {
    try {
      await deleteShipment(id);
      await onReload();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleResetDemo = async () => {
    setResetting(true);
    setError('');
    setResetMsg('');
    try {
      const res = await resetDemoData();
      setResetMsg(`Restored ${res.restored_model_shipments} MODEL starter orders (USER uploads kept).`);
      await onReload();
    } catch (err) {
      setError(err.message || 'Could not reset starter orders.');
    } finally {
      setResetting(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      await createShipment({
        ...form,
        weight_tonnes: Number(form.weight_tonnes),
        cargo_value_usd: Number(form.cargo_value_usd),
        sla_max_hours: Number(form.sla_max_hours),
        sla_penalty_per_day_usd: Number(form.sla_penalty_per_day_usd),
        budget_cap_usd: Number(form.budget_cap_usd),
      });
      setShowAdd(false);
      setForm((f) => ({ ...f, reference_name: '' }));
      await onReload();
    } catch (err) {
      setError(err.message || 'Could not create order.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold tracking-tight" style={{ color: 'var(--rm-text)' }}>Your Orders (Shipments)</h2>
          <p className="text-xs" style={{ color: 'var(--rm-text-muted)' }}>
            Starter examples are tagged <strong>MODEL</strong>. Upload your own CSV or JSON file to analyze real shipments (tagged <strong>USER</strong>).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleResetDemo}
            disabled={resetting}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition hover:opacity-85 disabled:opacity-50"
            style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text-muted)' }}
            title="Restore starter MODEL orders to their original routes without removing USER uploads"
          >
            <RotateCcw className={`h-3.5 w-3.5 ${resetting ? 'animate-spin' : ''}`} />
            {resetting ? 'Resetting...' : 'Reset Demo'}
          </button>
          <button
            onClick={() => setShowAdd(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-bold transition hover:opacity-85"
            style={{ borderColor: 'var(--rm-accent)', backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' }}
          >
            <Plus className="h-3.5 w-3.5" /> Add Order
          </button>
          <a
            href={shipmentTemplateUrl()}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-semibold"
            style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface)', color: 'var(--rm-text)' }}
          >
            <Download className="h-3.5 w-3.5" /> CSV Template
          </a>
          <label className="rm-btn-primary inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold">
            <Upload className="h-3.5 w-3.5" />
            {uploading ? 'Uploading...' : 'Upload CSV / JSON'}
            <input type="file" accept=".csv,.json" className="hidden" onChange={handleFile} />
          </label>
        </div>
      </div>

      {resetMsg && (
        <div
          className="rounded-xl border px-4 py-2.5 text-xs font-semibold"
          style={{ backgroundColor: 'var(--rm-emerald-soft)', borderColor: 'var(--rm-emerald)', color: 'var(--rm-emerald)' }}
        >
          {resetMsg}
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={() => setShowAdd(false)} />
          <form onSubmit={handleCreate} className="rm-card relative z-10 w-full max-w-lg rounded-2xl p-5 space-y-4 text-xs">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--rm-border)' }}>
              <h3 className="text-base font-bold" style={{ color: 'var(--rm-text)' }}>Add Real Order (Tagged USER)</h3>
              <button type="button" onClick={() => setShowAdd(false)} style={{ color: 'var(--rm-text-muted)' }}><X className="h-4 w-4" /></button>
            </div>
            <label className="block space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
              Order Name
              <input required value={form.reference_name} onChange={(e) => setForm({ ...form, reference_name: e.target.value })} placeholder="e.g. Q1 Semiconductor Restock" className="w-full rounded-lg border px-3 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                From Hub
                <select value={form.origin_code} onChange={(e) => setForm({ ...form, origin_code: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
                  {nodes.map((n) => <option key={n.code} value={n.code}>{n.code} · {n.name.replace(/^Port of /, '')}</option>)}
                </select>
              </label>
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                To Hub
                <select value={form.dest_code} onChange={(e) => setForm({ ...form, dest_code: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
                  {nodes.map((n) => <option key={n.code} value={n.code}>{n.code} · {n.name.replace(/^Port of /, '')}</option>)}
                </select>
              </label>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                Weight (t)
                <input type="number" min="0.1" step="0.1" required value={form.weight_tonnes} onChange={(e) => setForm({ ...form, weight_tonnes: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
              </label>
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                Value ($)
                <input type="number" min="0" required value={form.cargo_value_usd} onChange={(e) => setForm({ ...form, cargo_value_usd: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
              </label>
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                Budget ($)
                <input type="number" min="1" required value={form.budget_cap_usd} onChange={(e) => setForm({ ...form, budget_cap_usd: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
              </label>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                SLA Max (hrs)
                <input type="number" min="1" required value={form.sla_max_hours} onChange={(e) => setForm({ ...form, sla_max_hours: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
              </label>
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                Fine/day ($)
                <input type="number" min="0" required value={form.sla_penalty_per_day_usd} onChange={(e) => setForm({ ...form, sla_penalty_per_day_usd: e.target.value })} className="w-full rounded-lg border px-2.5 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }} />
              </label>
              <label className="space-y-1 font-semibold" style={{ color: 'var(--rm-text)' }}>
                Cargo Type
                <select value={form.cargo_type} onChange={(e) => setForm({ ...form, cargo_type: e.target.value })} className="w-full rounded-lg border px-2 py-2" style={{ borderColor: 'var(--rm-border-strong)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text)' }}>
                  <option value="standard">Standard</option>
                  <option value="semiconductors">Semiconductors</option>
                  <option value="pharma_cold_chain">Pharma Cold-Chain</option>
                  <option value="automotive">Automotive</option>
                  <option value="hazmat">Hazmat</option>
                </select>
              </label>
            </div>
            <div className="flex flex-wrap items-center gap-4 pt-1">
              <label className="inline-flex cursor-pointer items-center gap-1.5 font-semibold" style={{ color: 'var(--rm-text)' }}>
                <input type="checkbox" checked={form.requires_cold_chain} onChange={(e) => setForm({ ...form, requires_cold_chain: e.target.checked })} style={{ accentColor: 'var(--rm-accent)' }} /> Cold-Chain
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5 font-semibold" style={{ color: 'var(--rm-text)' }}>
                <input type="checkbox" checked={form.is_hazmat} onChange={(e) => setForm({ ...form, is_hazmat: e.target.checked })} style={{ accentColor: 'var(--rm-rose)' }} /> Hazmat
              </label>
            </div>
            <div className="flex justify-end gap-2 border-t pt-3" style={{ borderColor: 'var(--rm-border)' }}>
              <button type="button" onClick={() => setShowAdd(false)} className="rounded-lg border px-4 py-2 font-semibold" style={{ borderColor: 'var(--rm-border-strong)', color: 'var(--rm-text)' }}>Cancel</button>
              <button type="submit" disabled={saving} className="rm-btn-primary rounded-lg px-4 py-2 font-bold disabled:opacity-50">{saving ? 'Saving...' : 'Create Order'}</button>
            </div>
          </form>
        </div>
      )}

      {error && (
        <div className="rounded-xl border px-4 py-3 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-rose-soft)', borderColor: 'var(--rm-rose)', color: 'var(--rm-rose)' }}>
          {error}
        </div>
      )}

      {uploadResult && (
        <div className="rounded-xl border px-4 py-3 text-xs font-semibold" style={{ backgroundColor: 'var(--rm-emerald-soft)', borderColor: 'var(--rm-emerald)', color: 'var(--rm-emerald)' }}>
          Imported {uploadResult.imported_count} order(s){uploadResult.rejected_count > 0 ? ` · Rejected ${uploadResult.rejected_count}` : ''}.
        </div>
      )}

      <div className="flex items-center gap-2 text-xs">
        {[
          { id: '', label: `All (${shipments.length})` },
          { id: 'USER', label: 'Uploaded (USER)' },
          { id: 'MODEL', label: 'Sample Orders (MODEL)' },
        ].map((item) => (
          <button
            key={item.id || 'all'}
            onClick={() => setBadgeFilter(item.id)}
            className="rounded-lg border px-3 py-1.5 font-bold transition"
            style={
              badgeFilter === item.id
                ? { backgroundColor: 'var(--rm-accent-soft)', borderColor: 'var(--rm-accent)', color: 'var(--rm-accent-text)' }
                : { backgroundColor: 'var(--rm-surface)', borderColor: 'var(--rm-border)', color: 'var(--rm-text-muted)' }
            }
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="rm-card min-w-0 overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead className="border-b text-[11px] uppercase tracking-wider" style={{ borderColor: 'var(--rm-border)', backgroundColor: 'var(--rm-surface-2)', color: 'var(--rm-text-subtle)' }}>
              <tr>
                <th className="px-4 py-3">Order</th>
                <th className="px-4 py-3">From → To</th>
                <th className="px-4 py-3">Cargo</th>
                <th className="px-4 py-3">Weight / Value</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3 text-right">Delete</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: 'var(--rm-border)' }}>
              {filtered.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <Package className="h-3.5 w-3.5" style={{ color: 'var(--rm-text-subtle)' }} />
                      <div>
                        <p className="font-mono text-[11px] font-bold" style={{ color: 'var(--rm-accent-text)' }}>{s.id}</p>
                        <p className="font-semibold" style={{ color: 'var(--rm-text)' }}>{s.reference_name}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] font-semibold" style={{ color: 'var(--rm-text-muted)' }}>{s.origin_code} → {s.dest_code}</td>
                  <td className="px-4 py-3">
                    <span className="capitalize font-medium" style={{ color: 'var(--rm-text)' }}>{s.cargo_type.replace(/_/g, ' ')}</span>
                    <div className="mt-0.5 flex gap-1">
                      {s.requires_cold_chain && <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-accent-soft)', color: 'var(--rm-accent-text)' }}>Cold-Chain</span>}
                      {s.is_hazmat && <span className="rounded px-1.5 py-0.5 text-[9px] font-bold" style={{ backgroundColor: 'var(--rm-rose-soft)', color: 'var(--rm-rose)' }}>Hazmat</span>}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-medium" style={{ color: 'var(--rm-text-muted)' }}>{s.weight_tonnes}t · ${Number(s.cargo_value_usd).toLocaleString()}</td>
                  <td className="px-4 py-3">
                    <span
                      className="rounded px-2 py-0.5 text-[10px] font-bold uppercase"
                      style={{
                        backgroundColor: s.status === 'rerouted' ? 'var(--rm-emerald-soft)' : s.status === 'held' ? 'var(--rm-amber-soft)' : 'var(--rm-surface-2)',
                        color: s.status === 'rerouted' ? 'var(--rm-emerald)' : s.status === 'held' ? 'var(--rm-amber)' : 'var(--rm-text-muted)',
                      }}
                    >
                      {s.status.replace('_', ' ')}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded px-1.5 py-0.5 text-[10px] font-bold" style={{ backgroundColor: s.badge === 'USER' ? 'var(--rm-plum-soft)' : 'var(--rm-amber-soft)', color: s.badge === 'USER' ? 'var(--rm-plum)' : 'var(--rm-amber)' }}>
                      {s.badge}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button onClick={() => handleDelete(s.id)} className="rounded p-1.5 transition hover:opacity-70" style={{ color: 'var(--rm-rose)' }} title="Remove order">
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
