"use client";

import { useState, useEffect } from 'react';

import { Button } from '@/planner/shared/components/ui/Button';
import { apiFetch } from '@/planner/api/apiClient';
import type {
  TenantAdminRoleSummary,
  ProcessNodeSchema,
  RoleProcessMapAccessResponse,
} from '../types';

interface ProcessMapsTabProps {
  accessToken: string;
  roles: TenantAdminRoleSummary[];
}

export default function ProcessMapsTab({ accessToken, roles }: ProcessMapsTabProps) {
  const [selectedRoleId, setSelectedRoleId] = useState<string | null>(roles[0]?.id ?? null);
  const [processAccess, setProcessAccess] = useState<ProcessNodeSchema[]>([]);

  useEffect(() => {
    if (!selectedRoleId) return;
    apiFetch<RoleProcessMapAccessResponse>(`/tenant-admin/roles/${selectedRoleId}/process-maps`, {}, accessToken)
      .then((res) => setProcessAccess(res.tree))
      .catch(console.error);
  }, [accessToken, selectedRoleId]);

  const handleSave = async () => {
    if (!selectedRoleId) return;
    try {
      const enabledIds: string[] = [];
      processAccess.forEach((node) => { if (node.enabled) enabledIds.push(node.id); });
      const res = await apiFetch<RoleProcessMapAccessResponse>(
        `/tenant-admin/roles/${selectedRoleId}/process-maps`,
        { method: 'PUT', body: JSON.stringify({ process_ids: enabledIds }) },
        accessToken,
      );
      setProcessAccess(res.tree);
    } catch (err) {
      console.error('Error saving process access', err);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <label className="text-xs font-medium text-gray-700">Role</label>
        <select value={selectedRoleId ?? ''} onChange={(e) => setSelectedRoleId(e.target.value || null)} className="w-64 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500">
          {roles.map((r) => (<option key={r.id} value={r.id}>{r.name}</option>))}
        </select>
        <Button type="button" size="sm" onClick={handleSave}>Save Access</Button>
      </div>

      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <table className="min-w-full text-left text-xs">
          <thead className="bg-gray-50 text-[11px] uppercase tracking-wide text-gray-500">
            <tr>
              <th className="px-4 py-2 font-medium">Process</th>
              <th className="px-4 py-2 font-medium">Enabled</th>
            </tr>
          </thead>
          <tbody>
            {processAccess.map((p) => (
              <tr key={p.id} className="border-t border-gray-100">
                <td className="px-4 py-2 text-gray-900">{p.name}</td>
                <td className="px-4 py-2">
                  <input type="checkbox" checked={p.enabled} onChange={() => setProcessAccess((prev) => prev.map((x) => x.id === p.id ? { ...x, enabled: !x.enabled } : x))} />
                </td>
              </tr>
            ))}
            {processAccess.length === 0 && (
              <tr><td colSpan={2} className="px-4 py-6 text-center text-xs text-gray-500">No processes configured for this tenant.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
