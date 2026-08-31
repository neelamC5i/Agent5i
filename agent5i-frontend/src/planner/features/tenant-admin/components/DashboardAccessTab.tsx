"use client";

import { useState, useEffect } from 'react';

import { Button } from '@/planner/shared/components/ui/Button';
import { apiFetch } from '@/planner/api/apiClient';
import type {
  TenantAdminRoleSummary,
  DashboardAccessItem,
  RoleDashboardAccessResponse,
} from '../types';

interface DashboardAccessTabProps {
  accessToken: string;
  roles: TenantAdminRoleSummary[];
}

export default function DashboardAccessTab({ accessToken, roles }: DashboardAccessTabProps) {
  const [selectedRoleId, setSelectedRoleId] = useState<string | null>(roles[0]?.id ?? null);
  const [dashboardAccess, setDashboardAccess] = useState<DashboardAccessItem[]>([]);

  useEffect(() => {
    if (!selectedRoleId) return;
    apiFetch<RoleDashboardAccessResponse>(`/tenant-admin/roles/${selectedRoleId}/dashboards`, {}, accessToken)
      .then((res) => setDashboardAccess(res.dashboards))
      .catch(console.error);
  }, [accessToken, selectedRoleId]);

  const handleSave = async () => {
    if (!selectedRoleId) return;
    try {
      const enabledIds = dashboardAccess.filter((d) => d.enabled && !d.locked).map((d) => d.id);
      const res = await apiFetch<RoleDashboardAccessResponse>(
        `/tenant-admin/roles/${selectedRoleId}/dashboards`,
        { method: 'PUT', body: JSON.stringify({ dashboard_ids: enabledIds }) },
        accessToken,
      );
      setDashboardAccess(res.dashboards);
    } catch (err) {
      console.error('Error saving dashboard access', err);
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
              <th className="px-4 py-2 font-medium">Dashboard</th>
              <th className="px-4 py-2 font-medium">Enabled</th>
            </tr>
          </thead>
          <tbody>
            {dashboardAccess.map((d) => (
              <tr key={d.id} className="border-t border-gray-100">
                <td className="px-4 py-2 text-gray-900">{d.name}</td>
                <td className="px-4 py-2">
                  <input type="checkbox" checked={d.enabled} disabled={d.locked} onChange={() => setDashboardAccess((prev) => prev.map((x) => x.id === d.id ? { ...x, enabled: !x.enabled } : x))} />
                </td>
              </tr>
            ))}
            {dashboardAccess.length === 0 && (
              <tr><td colSpan={2} className="px-4 py-6 text-center text-xs text-gray-500">No dashboards defined for this tenant.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
