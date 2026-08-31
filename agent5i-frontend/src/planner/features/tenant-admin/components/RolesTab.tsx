"use client";

import { useState, FormEvent } from 'react';

import { Button } from '@/planner/shared/components/ui/Button';
import { apiFetch } from '@/planner/api/apiClient';
import type { TenantAdminRoleSummary, TenantAdminRoleListResponse } from '../types';

interface RolesTabProps {
  accessToken: string;
  roles: TenantAdminRoleSummary[];
  onRolesChange: (roles: TenantAdminRoleSummary[]) => void;
}

export default function RolesTab({ accessToken, roles, onRolesChange }: RolesTabProps) {
  const [newRoleName, setNewRoleName] = useState('');
  const [newRoleDepartments, setNewRoleDepartments] = useState('');

  const handleCreateRole = async (e: FormEvent) => {
    e.preventDefault();
    if (!newRoleName) return;
    try {
      const departments = newRoleDepartments.split(',').map((d) => d.trim()).filter(Boolean);
      await apiFetch('/tenant-admin/roles', {
        method: 'POST',
        body: JSON.stringify({ name: newRoleName, brands: [], countries: [], departments, processes: [], dashboards: [] }),
      }, accessToken);
      setNewRoleName('');
      setNewRoleDepartments('');
      const res = await apiFetch<TenantAdminRoleListResponse>('/tenant-admin/roles', {}, accessToken);
      onRolesChange(res.data);
    } catch (err) {
      console.error('Error creating role', err);
    }
  };

  return (
    <div className="space-y-4">
      <form className="flex items-end gap-3" onSubmit={handleCreateRole}>
        <div>
          <label className="block text-xs font-medium text-gray-700 mb-1">Role name</label>
          <input type="text" value={newRoleName} onChange={(e) => setNewRoleName(e.target.value)} className="w-64 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="e.g. India Sales Manager" required />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-700 mb-1">Departments (comma-separated)</label>
          <input type="text" value={newRoleDepartments} onChange={(e) => setNewRoleDepartments(e.target.value)} className="w-72 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="HR, Finance" />
        </div>
        <Button type="submit" size="sm">Create Role</Button>
      </form>

      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <table className="min-w-full text-left text-xs">
          <thead className="bg-gray-50 text-[11px] uppercase tracking-wide text-gray-500">
            <tr>
              <th className="px-4 py-2 font-medium">Role</th>
              <th className="px-4 py-2 font-medium">Scope</th>
              <th className="px-4 py-2 font-medium">Users</th>
            </tr>
          </thead>
          <tbody>
            {roles.map((role) => (
              <tr key={role.id} className="border-t border-gray-100">
                <td className="px-4 py-2 text-gray-900">{role.name}</td>
                <td className="px-4 py-2 text-gray-700">{role.scope_summary || 'All scope'}</td>
                <td className="px-4 py-2 text-gray-700">{role.users_assigned}</td>
              </tr>
            ))}
            {roles.length === 0 && (
              <tr><td colSpan={3} className="px-4 py-6 text-center text-xs text-gray-500">No roles defined yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
