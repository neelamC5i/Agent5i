"use client";

import { useState, useEffect, useRef, FormEvent } from 'react';
import { Eye, EyeOff, ChevronDown } from 'lucide-react';

import { Button } from '@/planner/shared/components/ui/Button';
import { apiFetch } from '@/planner/api/apiClient';
import type {
  TenantAdminUserSummary,
  TenantAdminUserListResponse,
  TenantAdminRoleSummary,
  TenantAdminRoleListResponse,
} from '../types';

interface UsersTabProps {
  accessToken: string;
  roles: TenantAdminRoleSummary[];
  onRolesChange: (roles: TenantAdminRoleSummary[]) => void;
}

export default function UsersTab({ accessToken, roles, onRolesChange }: UsersTabProps) {
  const [users, setUsers] = useState<TenantAdminUserSummary[]>([]);
  const [userSearch, setUserSearch] = useState('');

  const [inviteEmail, setInviteEmail] = useState('');
  const [invitePassword, setInvitePassword] = useState('');
  const [showInvitePassword, setShowInvitePassword] = useState(false);
  const [inviteRoleId, setInviteRoleId] = useState('');
  const [inviteDomain, setInviteDomain] = useState('');
  const [availableDomains, setAvailableDomains] = useState<string[]>([]);
  const [domainDropdownOpen, setDomainDropdownOpen] = useState(false);
  const domainDropdownRef = useRef<HTMLDivElement>(null);

  const [resetPasswordUserId, setResetPasswordUserId] = useState<string | null>(null);
  const [resetPasswordValue, setResetPasswordValue] = useState('');
  const [showResetPassword, setShowResetPassword] = useState(false);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (domainDropdownRef.current && !domainDropdownRef.current.contains(e.target as Node)) {
        setDomainDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    async function loadUsers() {
      const params = new URLSearchParams();
      if (userSearch) params.set('search', userSearch);
      const res = await apiFetch<TenantAdminUserListResponse>(
        `/tenant-admin/users?${params.toString()}`,
        {},
        accessToken,
      );
      setUsers(res.data);
    }
    loadUsers().catch(console.error);
  }, [accessToken, userSearch]);

  useEffect(() => {
    async function loadDomains() {
      const res = await apiFetch<{ domains: string[] }>('/tenant-setup/domains', {}, accessToken);
      setAvailableDomains(res.domains);
    }
    loadDomains().catch(console.error);
  }, [accessToken]);

  const handleInviteUser = async (e: FormEvent) => {
    e.preventDefault();
    if (!inviteEmail || !inviteRoleId) return;
    try {
      const invitePayload: any = {
        email: inviteEmail,
        role_ids: [inviteRoleId],
        domains: inviteDomain ? [inviteDomain] : [],
      };
      if (invitePassword) invitePayload.password = invitePassword;
      await apiFetch('/tenant-admin/users/invite', {
        method: 'POST',
        body: JSON.stringify({ users: [invitePayload] }),
      }, accessToken);
      setInviteEmail('');
      setInvitePassword('');
      setInviteRoleId('');
      setInviteDomain('');
      const [usersRes, rolesRes] = await Promise.all([
        apiFetch<TenantAdminUserListResponse>('/tenant-admin/users', {}, accessToken),
        apiFetch<TenantAdminRoleListResponse>('/tenant-admin/roles', {}, accessToken),
      ]);
      setUsers(usersRes.data);
      onRolesChange(rolesRes.data);
    } catch (err) {
      console.error('Error inviting user', err);
    }
  };

  return (
    <div>
      <div className="mb-4 flex items-center justify-between gap-4">
        <input
          type="search"
          value={userSearch}
          onChange={(e) => setUserSearch(e.target.value)}
          placeholder="Search users by email..."
          className="w-64 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500"
        />
        <form className="flex items-end gap-3" onSubmit={handleInviteUser}>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">Invite Email</label>
            <input type="email" value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} className="w-56 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="user@example.com" required />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">Password</label>
            <div className="relative">
              <input type={showInvitePassword ? 'text' : 'password'} value={invitePassword} onChange={(e) => setInvitePassword(e.target.value)} className="w-44 rounded-md border border-gray-200 px-3 py-2 pr-8 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="Set password" />
              <button type="button" onClick={() => setShowInvitePassword((v) => !v)} className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600" tabIndex={-1}>
                {showInvitePassword ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">Role</label>
            <select value={inviteRoleId} onChange={(e) => setInviteRoleId(e.target.value)} className="w-44 rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" required>
              <option value="">Select role...</option>
              {roles.map((r) => (<option key={r.id} value={r.id}>{r.name}</option>))}
            </select>
          </div>
          <div ref={domainDropdownRef} className="relative">
            <label className="block text-xs font-medium text-gray-700 mb-1">Domain</label>
            <button type="button" onClick={() => setDomainDropdownOpen((prev) => !prev)} className="w-52 rounded-md border border-gray-200 bg-white px-3 py-2 text-xs text-left focus:outline-none focus:ring-2 focus:ring-primary-500 flex items-center justify-between">
              <span className={inviteDomain ? 'text-gray-900 truncate' : 'text-gray-400'}>{inviteDomain || 'Select domain\u2026'}</span>
              <ChevronDown className="h-3 w-3 text-gray-400 shrink-0 ml-1" />
            </button>
            {domainDropdownOpen && (
              <div className="absolute z-20 mt-1 w-52 rounded-md border border-gray-200 bg-white shadow-lg max-h-48 overflow-y-auto py-1">
                {availableDomains.map((d) => (
                  <div key={d} className={`px-3 py-1.5 text-xs cursor-pointer hover:bg-gray-50 ${inviteDomain === d ? 'bg-primary-50 text-primary-700 font-medium' : 'text-gray-700'}`} onClick={() => { setInviteDomain(d); setDomainDropdownOpen(false); }}>{d}</div>
                ))}
              </div>
            )}
          </div>
          <Button type="submit" size="sm">Invite User</Button>
        </form>
      </div>

      <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
        <table className="min-w-full text-left text-xs">
          <thead className="bg-gray-50 text-[11px] uppercase tracking-wide text-gray-500">
            <tr>
              <th className="px-4 py-2 font-medium">Email</th>
              <th className="px-4 py-2 font-medium">Roles</th>
              <th className="px-4 py-2 font-medium">Domains</th>
              <th className="px-4 py-2 font-medium">Status</th>
              <th className="px-4 py-2 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.id} className="border-t border-gray-100">
                <td className="px-4 py-2 text-gray-900">{user.email}</td>
                <td className="px-4 py-2 text-gray-700">{user.roles.map((r) => r.name).join(', ') || '\u2014'}</td>
                <td className="px-4 py-2 text-gray-700">{user.domains && user.domains.length > 0 ? user.domains.join(', ') : '\u2014'}</td>
                <td className="px-4 py-2">
                  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium border ${user.is_active ? 'bg-emerald-50 text-emerald-700 border-emerald-100' : 'bg-gray-100 text-gray-600 border-gray-200'}`}>
                    {user.is_active ? 'Active' : 'Suspended'}
                  </span>
                </td>
                <td className="px-4 py-2 text-right space-x-2">
                  <Button type="button" variant="outline" size="sm" onClick={() => { setResetPasswordUserId(user.id); setResetPasswordValue(''); setShowResetPassword(false); }}>Reset Password</Button>
                  <Button type="button" variant="outline" size="sm" onClick={async () => {
                    try {
                      await apiFetch(`/tenant-admin/users/${user.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !user.is_active }) }, accessToken);
                      setUsers((prev) => prev.map((u) => u.id === user.id ? { ...u, is_active: !u.is_active } : u));
                    } catch (err) { console.error('Error updating user', err); }
                  }}>
                    {user.is_active ? 'Suspend' : 'Activate'}
                  </Button>
                </td>
              </tr>
            ))}
            {users.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-xs text-gray-500">No users found. Invite users to get started.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {resetPasswordUserId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-96 rounded-xl border border-gray-200 bg-white p-6 shadow-xl">
            <h3 className="text-sm font-semibold text-gray-900 mb-1">Reset Password</h3>
            <p className="text-xs text-gray-500 mb-4">Set a new password for <span className="font-medium text-gray-700">{users.find((u) => u.id === resetPasswordUserId)?.email}</span></p>
            <div className="relative mb-4">
              <input type={showResetPassword ? 'text' : 'password'} value={resetPasswordValue} onChange={(e) => setResetPasswordValue(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 pr-9 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="Enter new password" autoFocus />
              <button type="button" onClick={() => setShowResetPassword((v) => !v)} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600" tabIndex={-1}>
                {showResetPassword ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" size="sm" onClick={() => { setResetPasswordUserId(null); setResetPasswordValue(''); }}>Cancel</Button>
              <Button type="button" size="sm" disabled={!resetPasswordValue} onClick={async () => {
                try {
                  await apiFetch(`/tenant-admin/users/${resetPasswordUserId}`, { method: 'PATCH', body: JSON.stringify({ password: resetPasswordValue }) }, accessToken);
                  setResetPasswordUserId(null);
                  setResetPasswordValue('');
                } catch (err) { console.error('Error resetting password', err); }
              }}>Save Password</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
