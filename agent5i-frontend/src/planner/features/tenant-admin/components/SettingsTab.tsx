"use client";

import { useState, useEffect, FormEvent } from 'react';

import { Button } from '@/planner/shared/components/ui/Button';
import { apiFetch } from '@/planner/api/apiClient';
import type { TenantSettingsResponse } from '../types';

interface SettingsTabProps {
  accessToken: string;
}

export default function SettingsTab({ accessToken }: SettingsTabProps) {
  const [settings, setSettings] = useState<TenantSettingsResponse | null>(null);
  const [primaryDomain, setPrimaryDomain] = useState('');
  const [supportEmail, setSupportEmail] = useState('');
  const [brandingColor, setBrandingColor] = useState('');
  const [dataRetentionDays, setDataRetentionDays] = useState('');

  useEffect(() => {
    apiFetch<TenantSettingsResponse>('/tenant-admin/settings', {}, accessToken)
      .then((s) => {
        setSettings(s);
        setPrimaryDomain(s.primary_domain ?? '');
        setSupportEmail(s.support_email ?? '');
        setBrandingColor(s.branding_primary_color ?? '#6366F1');
        setDataRetentionDays(s.data_retention_days != null ? String(s.data_retention_days) : '');
      })
      .catch(console.error);
  }, [accessToken]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const payload: any = {
        primary_domain: primaryDomain || null,
        support_email: supportEmail || null,
        branding_primary_color: brandingColor || null,
        data_retention_days: dataRetentionDays.trim() === '' ? null : Number(dataRetentionDays),
      };
      const updated = await apiFetch<TenantSettingsResponse>('/tenant-admin/settings', { method: 'PATCH', body: JSON.stringify(payload) }, accessToken);
      setSettings(updated);
    } catch (err) {
      console.error('Error updating settings', err);
    }
  };

  return (
    <form className="space-y-4 max-w-xl" onSubmit={handleSave}>
      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Tenant Name</label>
        <input type="text" value={settings?.tenant_name ?? ''} disabled className="w-full rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-xs text-gray-500" />
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Primary Domain</label>
        <input type="text" value={primaryDomain} onChange={(e) => setPrimaryDomain(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="example.com" />
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Support Email</label>
        <input type="email" value={supportEmail} onChange={(e) => setSupportEmail(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="support@example.com" />
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Primary Brand Color</label>
        <input type="text" value={brandingColor} onChange={(e) => setBrandingColor(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="#6366F1" />
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-700 mb-1">Data Retention (days)</label>
        <input type="number" min={0} value={dataRetentionDays} onChange={(e) => setDataRetentionDays(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="e.g. 365" />
      </div>
      <div className="flex justify-end">
        <Button type="submit" size="sm">Save Settings</Button>
      </div>
    </form>
  );
}
