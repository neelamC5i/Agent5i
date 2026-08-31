"use client";

import { useState, useEffect, FormEvent } from 'react';

import { Button } from '@/planner/shared/components/ui/Button';
import { ChipSelector } from '@/planner/shared/components/ui/ChipSelector';
import { StatusBanner } from '@/planner/shared/components/ui/StatusBanner';
import { apiFetch } from '@/planner/api/apiClient';
import { cookieUtils } from '@/lib/cookieUtils';
import { SUPPORTED_INDUSTRIES, DEPARTMENTS } from '@/planner/shared/constants/domains';

interface TenantInfo {
  id: string;
  name: string;
  subscription_tier: string | null;
  industries: string[] | null;
  business_domains: string[] | null;
  processes: string[] | null;
  brands: string[] | null;
  sites: string[] | null;
  departments: string[] | null;
}

export default function TenantConfigView() {
  const accessToken = cookieUtils.get('access-token');

  const [, setTenantInfo] = useState<TenantInfo | null>(null);
  const [selectedIndustries, setSelectedIndustries] = useState<string[]>([]);
  const [selectedDomains, setSelectedDomains] = useState<string[]>([]);
  const [processesText, setProcessesText] = useState('');
  const [brandsText, setBrandsText] = useState('');
  const [sitesText, setSitesText] = useState('');
  const [selectedDepartments, setSelectedDepartments] = useState<string[]>([]);
  const [isSaving, setIsSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    async function loadTenantInfo() {
      if (!accessToken) return;
      try {
        const tenant = await apiFetch<TenantInfo>('/tenant-setup/tenant', {}, accessToken);
        setTenantInfo(tenant);
        setSelectedIndustries(tenant.industries || []);
        setSelectedDomains(tenant.business_domains || []);
        setProcessesText((tenant.processes || []).join(', '));
        setBrandsText((tenant.brands || []).join(', '));
        setSitesText((tenant.sites || []).join(', '));
        setSelectedDepartments(tenant.departments || []);
      } catch (err: any) {
        console.error('Error loading tenant info:', err);
      }
    }
    loadTenantInfo();
  }, [accessToken]);

  const handleSaveTenantConfig = async (event: FormEvent) => {
    event.preventDefault();
    setSaveMessage(null);
    setSaveError(null);
    setIsSaving(true);

    try {
      const processes = processesText.split(',').map((p) => p.trim()).filter(Boolean);
      const brands = brandsText.split(',').map((b) => b.trim()).filter(Boolean);
      const sites = sitesText.split(',').map((s) => s.trim()).filter(Boolean);

      const payload: any = {};
      if (selectedIndustries.length > 0) payload.industries = selectedIndustries;
      if (selectedDomains.length > 0) payload.business_domains = selectedDomains;
      if (processes.length > 0) payload.processes = processes;
      if (brands.length > 0) payload.brands = brands;
      if (sites.length > 0) payload.sites = sites;
      if (selectedDepartments.length > 0) payload.departments = selectedDepartments;

      const updated = await apiFetch<TenantInfo>('/tenant-setup/tenant', {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }, accessToken);

      setTenantInfo(updated);
      setSaveMessage('Tenant configuration saved successfully!');
    } catch (err: any) {
      setSaveError(err?.details?.detail || 'Unable to save configuration');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="p-8">
        <header className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-950">Tenant Configuration</h1>
            <p className="text-gray-500 mt-1">Configure your industries, domains, processes, brands, sites, and departments</p>
          </div>
        </header>

        <StatusBanner message={saveMessage} variant="success" className="mb-4" />
        <StatusBanner message={saveError} variant="error" className="mb-4" />

        <form onSubmit={handleSaveTenantConfig} className="space-y-6">
          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-950 mb-4">Industries</h2>
            <ChipSelector
              items={SUPPORTED_INDUSTRIES}
              selected={selectedIndustries}
              onChange={setSelectedIndustries}
            />
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-950 mb-4">Business Domains</h2>
            <ChipSelector
              items={DEPARTMENTS}
              selected={selectedDomains}
              onChange={setSelectedDomains}
            />
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-950 mb-4">Processes</h2>
            <input
              type="text"
              value={processesText}
              onChange={(e) => setProcessesText(e.target.value)}
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              placeholder="Order Fulfillment, Customer Onboarding, Invoice Processing (comma-separated)"
            />
            <p className="mt-2 text-xs text-gray-500">Enter process names separated by commas</p>
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-950 mb-4">Brands</h2>
            <input
              type="text"
              value={brandsText}
              onChange={(e) => setBrandsText(e.target.value)}
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              placeholder="Dove, Lux, Lifebuoy (comma-separated)"
            />
            <p className="mt-2 text-xs text-gray-500">Enter brand names separated by commas</p>
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-950 mb-4">Sites</h2>
            <input
              type="text"
              value={sitesText}
              onChange={(e) => setSitesText(e.target.value)}
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              placeholder="Mumbai, Delhi, Bangalore (comma-separated)"
            />
            <p className="mt-2 text-xs text-gray-500">Enter site/location names separated by commas</p>
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-950 mb-4">Departments</h2>
            <ChipSelector
              items={DEPARTMENTS}
              selected={selectedDepartments}
              onChange={setSelectedDepartments}
            />
          </div>

          <div className="flex justify-end">
            <Button type="submit" disabled={isSaving}>
              {isSaving ? 'Saving...' : 'Save Configuration'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
