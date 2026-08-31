"use client";

import { FormEvent, useEffect, useState } from 'react';

import { Button } from '@/planner/shared/components/ui/Button';
import { Card } from '@/planner/shared/components/ui/Card';
import { apiFetch } from '@/planner/api/apiClient';
import { cookieUtils } from '@/lib/cookieUtils';
import { useUserScope } from '@/planner/shared/hooks/useUserScope';

// TODO: If a tenant-admin setup guard hook is ported, import it here
// import { useSetupGuard } from '@/planner/features/tenant-admin/hooks/useSetupGuard';

const getAccessToken = () =>
  (typeof window !== 'undefined' && cookieUtils.get('access-token')) || '';

interface DashboardItem {
  id: string;
  name: string;
  brand: string | null;
  country: string | null;
  department: string | null;
}

interface DashboardsResponse {
  data: DashboardItem[];
  scope: any;
}

export default function TenantDashboard() {
  const accessToken = getAccessToken();
  // TODO: Re-enable setup guard once tenant-admin feature is ported
  const isSetupComplete = true; // useSetupGuard();
  const { data: userScope } = useUserScope();

  const [dashboards, setDashboards] = useState<DashboardItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [createUserEmail, setCreateUserEmail] = useState('');
  const [createUserPassword, setCreateUserPassword] = useState('');
  const [createUserMessage, setCreateUserMessage] = useState<string | null>(null);
  const [createUserError, setCreateUserError] = useState<string | null>(null);
  const [isCreatingUser, setIsCreatingUser] = useState(false);

  useEffect(() => {
    async function load() {
      if (!accessToken || !isSetupComplete) {
        setLoading(false);
        return;
      }
      try {
        const dashData = await apiFetch<DashboardsResponse>(
          '/dashboards/',
          {},
          accessToken,
        );
        setDashboards(dashData.data);
      } catch (err: any) {
        setError(err?.details?.detail || 'Unable to load dashboards');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [accessToken, isSetupComplete]);

  if (!accessToken) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Sign in to view dashboards.</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Loading dashboards…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <div className="max-w-md bg-white border border-error-500/20 rounded-xl shadow-sm p-6">
          <p className="text-sm text-error-500 mb-3">{error}</p>
          <p className="text-xs text-gray-500">Check your access rights or try again later.</p>
        </div>
      </div>
    );
  }

  const scope = userScope?.scope;

  const handleCreateUser = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!accessToken) return;
    setCreateUserMessage(null);
    setCreateUserError(null);
    setIsCreatingUser(true);

    try {
      await apiFetch('/tenant-setup/users', {
        method: 'POST',
        body: JSON.stringify({
          email: createUserEmail,
          password: createUserPassword,
        }),
      }, accessToken);

      setCreateUserMessage(`User ${createUserEmail} created.`);
      setCreateUserEmail('');
      setCreateUserPassword('');
    } catch (err: any) {
      const detail = err?.details?.detail || 'Unable to create user.';
      setCreateUserError(detail);
    } finally {
      setIsCreatingUser(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="p-8">
      <header className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-950">Dashboards</h1>
          <p className="text-sm text-gray-500 mt-1">RBAC-filtered view for your scope.</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-right text-xs text-gray-500">
            <div className="font-medium text-gray-700">{userScope?.email}</div>
            <div>
              Tenant:
              <span className="ml-1 font-mono">{scope?.tenant_id ?? 'n/a'}</span>
            </div>
            {userScope?.is_tenant_admin && (
              <div className="mt-1 inline-flex items-center rounded-full bg-primary-50 px-2 py-0.5 text-[10px] font-medium text-primary-700 border border-primary-100">
                Tenant Admin
              </div>
            )}
          </div>
        </div>
      </header>

      {scope && (
        <div className="mb-6 rounded-lg border border-primary-500/20 bg-primary-50 px-4 py-3 text-xs text-primary-900 flex items-center justify-between">
          <div>
            <div className="font-semibold mb-1">Active scope</div>
            <div className="flex flex-wrap gap-3">
              <span>
                Brands:
                <span className="ml-1 font-mono">{scope.brands.join(', ') || 'All'}</span>
              </span>
              <span>
                Countries:
                <span className="ml-1 font-mono">{scope.countries.join(', ') || 'All'}</span>
              </span>
              <span>
                Departments:
                <span className="ml-1 font-mono">{scope.departments.join(', ') || 'All'}</span>
              </span>
            </div>
          </div>
          <Button variant="ghost" size="sm">
            View scope policy
          </Button>
        </div>
      )}

      {userScope?.is_tenant_admin && (
        <section className="mb-6 grid grid-cols-3 gap-4">
          <div className="col-span-1 bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
            <h2 className="text-sm font-semibold text-gray-900 mb-2">Create User</h2>
            <p className="text-xs text-gray-500 mb-3">
              Create a regular user in your tenant using email and password.
            </p>

            {createUserMessage && (
              <div className="mb-2 rounded-md border border-success-500/30 bg-success-500/5 px-3 py-2 text-[11px] text-success-600">
                {createUserMessage}
              </div>
            )}

            {createUserError && (
              <div className="mb-2 rounded-md border border-error-500/30 bg-error-500/5 px-3 py-2 text-[11px] text-error-600">
                {createUserError}
              </div>
            )}

            <form onSubmit={handleCreateUser} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1" htmlFor="create-user-email">
                  User Email
                </label>
                <input
                  id="create-user-email"
                  type="email"
                  value={createUserEmail}
                  onChange={(e) => setCreateUserEmail(e.target.value)}
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="user@example.com"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1" htmlFor="create-user-password">
                  Temporary Password
                </label>
                <input
                  id="create-user-password"
                  type="password"
                  value={createUserPassword}
                  onChange={(e) => setCreateUserPassword(e.target.value)}
                  className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500"
                  placeholder="Choose a secure password"
                  required
                />
                <p className="mt-1 text-[10px] text-gray-400">
                  Share these credentials securely with the user. They can log in at {typeof window !== 'undefined' ? window.location.origin : ''}.
                </p>
              </div>

              <div className="flex justify-end">
                <Button type="submit" size="sm" disabled={isCreatingUser || !accessToken}>
                  {isCreatingUser ? 'Creating...' : 'Create User'}
                </Button>
              </div>
            </form>
          </div>
        </section>
      )}

      <main className="grid grid-cols-3 gap-4">
        {dashboards.map((dash) => (
          <Card
            key={dash.id}
            variant="glass"
            className="p-4 flex flex-col justify-between"
          >
            <div>
              <h2 className="text-sm font-semibold text-gray-900 mb-1">{dash.name}</h2>
              <p className="text-xs text-gray-500">
                {dash.brand || 'All brands'} • {dash.country || 'All countries'} •{' '}
                {dash.department || 'All departments'}
              </p>
            </div>
            <div className="mt-3 flex justify-end">
              <Button variant="outline" size="sm">
                Open
              </Button>
            </div>
          </Card>
        ))}

        {!dashboards.length && (
          <div className="col-span-3 flex items-center justify-center">
            <div className="text-center text-sm text-gray-500">
              <p>No dashboards available for your current scope.</p>
            </div>
          </div>
        )}
      </main>
      </div>
    </div>
  );
}
