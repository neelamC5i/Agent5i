"use client";

import { useState, FormEvent } from 'react';
import { useRouter } from 'next/navigation';

import { Button } from '@/planner/shared/components/ui/Button';
import { StatusBanner } from '@/planner/shared/components/ui/StatusBanner';
import { apiFetch } from '@/planner/api/apiClient';
import { cookieUtils } from '@/lib/cookieUtils';

interface CreateTenantResponse {
  id: string;
  name: string;
  subscription_tier: string | null;
}

export default function C5iAdminView() {
  const router = useRouter();
  const accessToken = cookieUtils.get('access-token');

  const [name, setName] = useState('');
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPassword, setAdminPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleCreateTenant = async (event: FormEvent) => {
    event.preventDefault();
    setMessage(null);
    setError(null);
    setIsSubmitting(true);

    try {
      const payload = {
        name,
        primary_admin_email: adminEmail,
        primary_admin_password: adminPassword,
      };

      const data = await apiFetch<CreateTenantResponse>('/admin/tenants', {
        method: 'POST',
        body: JSON.stringify(payload),
      }, accessToken ?? undefined);

      setMessage(`Tenant "${data.name}" created. Tenant admin can now log in and complete setup.`);
      setName('');
      setAdminEmail('');
      setAdminPassword('');
    } catch (err: any) {
      const detail = err?.details?.detail || 'Unable to create tenant.';
      setError(detail);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="p-8">
        <header className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-950">Tenant Administration</h1>
            <p className="text-gray-500 mt-1">Manage tenants and platform configuration</p>
          </div>
          <Button variant="outline" onClick={() => router.push('/planner/dashboard')}>Back to Dashboard</Button>
        </header>

        <div className="grid grid-cols-3 gap-6 mb-8">
          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm col-span-2">
            <h2 className="text-lg font-semibold text-gray-950 mb-2">Create Tenant</h2>
            <p className="text-sm text-gray-500 mb-4">
              Create a new tenant and tenant admin. The tenant admin will configure industries and domains after logging in.
            </p>

            <StatusBanner message={message} variant="success" className="mb-3" />
            <StatusBanner message={error} variant="error" className="mb-3" />

            <form onSubmit={handleCreateTenant} className="grid grid-cols-2 gap-4">
              <div className="col-span-2">
                <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="tenant-name">
                  Tenant Name
                </label>
                <input
                  id="tenant-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="Unilever"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="admin-email">
                  Tenant Admin Email
                </label>
                <input
                  id="admin-email"
                  type="email"
                  value={adminEmail}
                  onChange={(e) => setAdminEmail(e.target.value)}
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="admin@unilever.com"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="admin-password">
                  Tenant Admin Password
                </label>
                <input
                  id="admin-password"
                  type="password"
                  value={adminPassword}
                  onChange={(e) => setAdminPassword(e.target.value)}
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="Choose a secure password"
                  required
                />
                <p className="mt-1 text-xs text-gray-400">
                  Tenant admin will configure industries and domains after logging in.
                </p>
              </div>

              <div className="col-span-2 flex justify-end mt-2">
                <Button type="submit" disabled={isSubmitting || !accessToken}>
                  {isSubmitting ? 'Creating...' : 'Create Tenant'}
                </Button>
              </div>
            </form>
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <p className="text-sm text-gray-500">Total Tenants</p>
            <p className="text-3xl font-bold text-gray-950 mt-2">0</p>
          </div>
        </div>

        <main className="grid grid-cols-4 gap-6">
          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <p className="text-sm text-gray-500">Active Users</p>
            <p className="text-3xl font-bold text-gray-950 mt-2">0</p>
          </div>
          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <p className="text-sm text-gray-500">Industries</p>
            <p className="text-3xl font-bold text-gray-950 mt-2">9</p>
          </div>
          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <p className="text-sm text-gray-500">Domains</p>
            <p className="text-3xl font-bold text-gray-950 mt-2">10</p>
          </div>
        </main>
      </div>
    </div>
  );
}
