"use client";

import { useEffect, useState } from 'react';
import {
  Users,
  Shield,
  LayoutDashboard,
  Workflow,
  History,
  Settings as SettingsIcon,
} from 'lucide-react';

import { apiFetch } from '@/planner/api/apiClient';
import { cookieUtils } from '@/lib/cookieUtils';
import { useSetupGuard } from '@/planner/features/tenant-admin/hooks/useSetupGuard';

import UsersTab from '@/planner/features/tenant-admin/components/UsersTab';
import RolesTab from '@/planner/features/tenant-admin/components/RolesTab';
import DashboardAccessTab from '@/planner/features/tenant-admin/components/DashboardAccessTab';
import ProcessMapsTab from '@/planner/features/tenant-admin/components/ProcessMapsTab';
import AuditLogsTab from '@/planner/features/tenant-admin/components/AuditLogsTab';
import SettingsTab from '@/planner/features/tenant-admin/components/SettingsTab';
import type { TenantAdminTab, TenantAdminRoleSummary, TenantAdminRoleListResponse } from '@/planner/features/tenant-admin/types';

const NAV_ITEMS: { id: TenantAdminTab; label: string; icon: typeof Users }[] = [
  { id: 'users', label: 'Users', icon: Users },
  { id: 'roles', label: 'Roles & scopes', icon: Shield },
  { id: 'dashboards', label: 'Dashboard access', icon: LayoutDashboard },
  { id: 'process-maps', label: 'Process maps', icon: Workflow },
  { id: 'audit-logs', label: 'Audit logs', icon: History },
  { id: 'settings', label: 'Tenant settings', icon: SettingsIcon },
];

export default function TenantAdminDashboard() {
  const accessToken = cookieUtils.get('access-token');
  const isReady = useSetupGuard();

  const [activeTab, setActiveTab] = useState<TenantAdminTab>('users');
  const [roles, setRoles] = useState<TenantAdminRoleSummary[]>([]);

  useEffect(() => {
    if (!accessToken || !isReady) return;
    apiFetch<TenantAdminRoleListResponse>('/tenant-admin/roles', {}, accessToken)
      .then((res) => setRoles(res.data))
      .catch(console.error);
  }, [accessToken, isReady]);

  if (!accessToken) {
    return (
      <div className="min-h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Sign in to access tenant admin dashboard.</p>
      </div>
    );
  }

  if (!isReady) {
    return (
      <div className="min-h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Checking tenant setup...</p>
      </div>
    );
  }

  const renderTab = () => {
    switch (activeTab) {
      case 'users':
        return <UsersTab accessToken={accessToken} roles={roles} onRolesChange={setRoles} />;
      case 'roles':
        return <RolesTab accessToken={accessToken} roles={roles} onRolesChange={setRoles} />;
      case 'dashboards':
        return <DashboardAccessTab accessToken={accessToken} roles={roles} />;
      case 'process-maps':
        return <ProcessMapsTab accessToken={accessToken} roles={roles} />;
      case 'audit-logs':
        return <AuditLogsTab accessToken={accessToken} />;
      case 'settings':
        return <SettingsTab accessToken={accessToken} />;
    }
  };

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="flex">
        <aside className="w-60 border-r border-gray-200 bg-white px-4 py-6 flex flex-col gap-4">
          <div className="mb-4">
            <div className="text-xs font-semibold text-gray-500 mb-1">Tenant Admin</div>
            <div className="text-sm font-bold text-gray-900">Configuration</div>
          </div>
          <nav className="space-y-1 text-xs">
            {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left ${
                  activeTab === id
                    ? 'bg-primary-50 text-primary-700 font-medium'
                    : 'text-gray-700 hover:bg-gray-50'
                }`}
              >
                <Icon className="h-3.5 w-3.5" /> {label}
              </button>
            ))}
          </nav>
        </aside>

        <main className="flex-1 p-8">
          <header className="mb-4 flex items-center justify-between">
            <div>
              <h1 className="text-xl font-semibold text-gray-950">Tenant Admin Dashboard</h1>
              <p className="mt-1 text-xs text-gray-500">Manage users, roles, access, subscription, and settings for your tenant.</p>
            </div>
          </header>
          {renderTab()}
        </main>
      </div>
    </div>
  );
}
