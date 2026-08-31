"use client";

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';

import { Button } from '@/planner/shared/components/ui/Button';
import { PageFooter } from '@/planner/features/tenant-setup/pages/PageFooter';
import { apiFetch } from '@/planner/api/apiClient';
import { cookieUtils } from '@/lib/cookieUtils';
import { SUPPORTED_INDUSTRIES, DEPARTMENTS } from '@/planner/shared/constants/domains';
import type { WizardStatus } from '@/planner/shared/types/user';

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

interface CreatedRole {
  id: string;
  name: string;
}

const STEPS = [
  { id: 1, title: 'SSO Configuration', description: 'Connect your identity provider' },
  { id: 2, title: 'Select Industries and Domains', description: 'Choose industries and business domains' },
  { id: 3, title: 'Scope Model', description: 'Define your organizational structure' },
  { id: 4, title: 'Create Roles', description: 'Configure access permissions' },
  { id: 5, title: 'Invite Users', description: 'Add your team members' },
];

export default function TenantWizardView() {
  const router = useRouter();
  const accessToken = cookieUtils.get('access-token');

  const [currentStep, setCurrentStep] = useState(1);
  const [selectedIndustries, setSelectedIndustries] = useState<string[]>([]);
  const [selectedDomains, setSelectedDomains] = useState<string[]>([]);
  const [processesText, setProcessesText] = useState('');
  const [brandsText, setBrandsText] = useState('');
  const [sitesText, setSitesText] = useState('');
  const [selectedDepartments, setSelectedDepartments] = useState<string[]>([]);

  const [ssoProvider, setSsoProvider] = useState<'azure' | 'google' | 'okta' | ''>('');
  const [ssoConfigTenantDomain, setSsoConfigTenantDomain] = useState('');
  const [roleName, setRoleName] = useState('');
  const [roleBrands, setRoleBrands] = useState('');
  const [roleCountries, setRoleCountries] = useState('');
  const [roleDepartments, setRoleDepartments] = useState('');
  const [createdRoles, setCreatedRoles] = useState<CreatedRole[]>([]);
  const [inviteEmails, setInviteEmails] = useState('');
  const [inviteRoleId, setInviteRoleId] = useState('');
  const [wizardMessage, setWizardMessage] = useState<string | null>(null);
  const [wizardError, setWizardError] = useState<string | null>(null);
  const [isWizardSaving, setIsWizardSaving] = useState(false);

  useEffect(() => {
    async function loadInitialData() {
      if (!accessToken) return;
      try {
        const wizard = await apiFetch<WizardStatus>('/tenant-setup/wizard/status', {}, accessToken);
        if (wizard.is_complete) {
          router.replace('/planner/tenant/admin');
          return;
        }
        const stepNumber = parseInt(wizard.current_step, 10);
        if (stepNumber >= 1 && stepNumber <= 5) setCurrentStep(stepNumber);
      } catch {
        setCurrentStep(1);
      }

      try {
        const tenant = await apiFetch<TenantInfo>('/tenant-setup/tenant', {}, accessToken);
        setSelectedIndustries(tenant.industries || []);
        setSelectedDomains(tenant.business_domains || []);
        setProcessesText((tenant.processes || []).join(', '));
        setBrandsText((tenant.brands || []).join(', '));
        setSitesText((tenant.sites || []).join(', '));
        setSelectedDepartments(tenant.departments || []);
      } catch {
        // tenant info not yet available
      }
    }
    loadInitialData();
  }, [accessToken, router]);

  const resetWizardMessages = () => {
    setWizardMessage(null);
    setWizardError(null);
  };

  const handleWizardStep1 = async () => {
    resetWizardMessages();
    if (!accessToken || !ssoProvider) return;
    setIsWizardSaving(true);
    try {
      await apiFetch<WizardStatus>('/tenant-setup/wizard/step1', {
        method: 'POST',
        body: JSON.stringify({ provider: ssoProvider, config: { tenantDomain: ssoConfigTenantDomain } }),
      }, accessToken);
      setCurrentStep(2);
      setWizardMessage('SSO configuration saved.');
    } catch (err: any) {
      setWizardError(err?.details?.detail || 'Unable to save SSO configuration');
    } finally {
      setIsWizardSaving(false);
    }
  };

  const handleWizardStep2 = async () => {
    resetWizardMessages();
    if (!accessToken) { setWizardError('Please log in to continue'); return; }
    if (selectedIndustries.length === 0) { setWizardError('Please select at least one industry'); return; }
    if (selectedDomains.length === 0) { setWizardError('Please select at least one business domain'); return; }
    setIsWizardSaving(true);
    try {
      const processes = processesText.split(',').map((p) => p.trim()).filter(Boolean);
      await apiFetch<WizardStatus>('/tenant-setup/wizard/step2', {
        method: 'POST',
        body: JSON.stringify({ industries: selectedIndustries, business_domains: selectedDomains, processes: processes.length > 0 ? processes : undefined }),
      }, accessToken);
      setCurrentStep(3);
      setWizardMessage('Industries, domains, and processes saved.');
    } catch (err: any) {
      setWizardError(err?.details?.detail || 'Unable to save selection');
    } finally {
      setIsWizardSaving(false);
    }
  };

  const handleWizardStep3 = async () => {
    resetWizardMessages();
    if (!accessToken) return;
    setIsWizardSaving(true);
    try {
      const brands = brandsText.split(',').map((b) => b.trim()).filter(Boolean);
      const sites = sitesText.split(',').map((s) => s.trim()).filter(Boolean);
      await apiFetch<WizardStatus>('/tenant-setup/wizard/step3', {
        method: 'POST',
        body: JSON.stringify({ departments: selectedDepartments, brands: brands.length > 0 ? brands : undefined, sites: sites.length > 0 ? sites : undefined }),
      }, accessToken);
      setCurrentStep(4);
      setWizardMessage('Scope model, brands, and sites saved.');
    } catch (err: any) {
      setWizardError(err?.details?.detail || 'Unable to save scope model');
    } finally {
      setIsWizardSaving(false);
    }
  };

  const handleWizardStep4 = async () => {
    resetWizardMessages();
    if (!accessToken) return;
    setIsWizardSaving(true);
    const brands = roleBrands.split(',').map((v) => v.trim()).filter(Boolean);
    const countries = roleCountries.split(',').map((v) => v.trim()).filter(Boolean);
    const departments = roleDepartments.split(',').map((v) => v.trim()).filter(Boolean);
    try {
      const data = await apiFetch<{ roles: CreatedRole[] }>('/tenant-setup/wizard/step4', {
        method: 'POST',
        body: JSON.stringify({ roles: [{ name: roleName, brands, countries, departments }] }),
      }, accessToken);
      setCreatedRoles(data.roles);
      if (data.roles.length > 0) setInviteRoleId(data.roles[0].id);
      setCurrentStep(5);
      setWizardMessage('Role created.');
    } catch (err: any) {
      setWizardError(err?.details?.detail || 'Unable to create role');
    } finally {
      setIsWizardSaving(false);
    }
  };

  const handleWizardStep5 = async () => {
    resetWizardMessages();
    if (!accessToken || !inviteRoleId) return;
    setIsWizardSaving(true);
    const emails = inviteEmails.split(',').map((v) => v.trim()).filter(Boolean);
    try {
      await apiFetch('/tenant-setup/wizard/step5', {
        method: 'POST',
        body: JSON.stringify({ users: emails.map((email) => ({ email, role_ids: [inviteRoleId] })) }),
      }, accessToken);
      await apiFetch<WizardStatus>('/tenant-setup/wizard/complete', { method: 'POST' }, accessToken);
      setWizardMessage('Users invited and setup completed!');
      setTimeout(() => router.push('/planner/tenant/admin'), 1500);
    } catch (err: any) {
      setWizardError(err?.details?.detail || 'Unable to invite users');
    } finally {
      setIsWizardSaving(false);
    }
  };

  const activeStep = currentStep;

  const getWizardCanProceed = () => {
    switch (activeStep) {
      case 1: return !!ssoProvider && !!accessToken;
      case 2: return selectedIndustries.length > 0 && selectedDomains.length > 0 && !!accessToken;
      case 3: return selectedDepartments.length > 0 && !!accessToken;
      case 4: return !!roleName && !!accessToken;
      case 5: return !!inviteRoleId && inviteEmails.trim().length > 0 && !!accessToken;
      default: return true;
    }
  };

  const handleWizardNext = async () => {
    try {
      switch (activeStep) {
        case 1: await handleWizardStep1(); break;
        case 2: await handleWizardStep2(); break;
        case 3: await handleWizardStep3(); break;
        case 4: await handleWizardStep4(); break;
        case 5: await handleWizardStep5(); break;
      }
    } catch {
      if (!wizardError) setWizardError('An unexpected error occurred. Please try again.');
    }
  };

  const handleWizardBack = () => {
    if (activeStep > 1) { setCurrentStep(activeStep - 1); resetWizardMessages(); }
  };

  const handleWizardSaveAndExit = async () => {
    await handleWizardNext();
    router.push('/planner/dashboard');
  };

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50 flex flex-col overflow-x-hidden">
      <div className="p-8 flex flex-col flex-1 min-w-0 overflow-x-hidden">
        <header className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold text-gray-950">Complete Your Setup</h1>
            <p className="text-gray-500 mt-1">Complete the setup wizard to configure your tenant</p>
          </div>
        </header>

        {/* Progress Steps */}
        <div className="mb-8">
          <div className="flex items-center justify-center">
            {STEPS.map((step, index) => {
              const active = activeStep >= step.id;
              return (
                <div key={step.id} className="flex items-center">
                  <div className={`w-10 h-10 rounded-full flex items-center justify-center text-sm font-medium ${active ? 'bg-primary-500 text-white' : 'bg-gray-200 text-gray-500'}`}>
                    {step.id}
                  </div>
                  {index < STEPS.length - 1 && (
                    <div className={`w-16 h-0.5 mx-2 ${activeStep > step.id ? 'bg-primary-500' : 'bg-gray-200'}`} />
                  )}
                </div>
              );
            })}
          </div>
          <div className="flex items-start justify-center mt-2">
            {[
              { line1: 'SSO', line2: 'configuration' },
              { line1: 'Industries and', line2: 'Domains' },
              { line1: 'Scopes', line2: '' },
              { line1: 'Roles', line2: '' },
              { line1: 'Users', line2: '' },
            ].map((label, index) => {
              const active = activeStep >= index + 1;
              return (
                <div key={index} className="flex items-center">
                  <div className={`w-10 text-xs text-center ${active ? 'text-gray-900 font-medium' : 'text-gray-500'}`}>
                    <div>{label.line1}</div>
                    {label.line2 && <div>{label.line2}</div>}
                  </div>
                  {index < 4 && <div className="w-16 mx-2" />}
                </div>
              );
            })}
          </div>
        </div>

        {wizardMessage && (
          <div className="mb-4 rounded-md border border-success-500/30 bg-success-500/5 px-3 py-2 text-sm text-success-500">{wizardMessage}</div>
        )}
        {wizardError && (
          <div className="mb-4 rounded-md border border-error-500/30 bg-error-500/5 px-3 py-2 text-sm text-error-500">{wizardError}</div>
        )}

        <div className="flex flex-col flex-1">
          {/* Step 1 */}
          {activeStep === 1 && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <h2 className="text-xl font-semibold text-gray-950 mb-2">{STEPS[0].title}</h2>
              <p className="text-sm text-gray-500 mb-6">{STEPS[0].description}</p>
              <form className="space-y-4">
                <div className="grid grid-cols-3 gap-3">
                  {(['azure', 'google', 'okta'] as const).map((provider) => (
                    <Button key={provider} type="button" variant={ssoProvider === provider ? 'primary' : 'outline'} onClick={() => setSsoProvider(provider)}>
                      {provider === 'azure' ? 'Azure AD' : provider === 'google' ? 'Google Workspace' : 'Okta'}
                    </Button>
                  ))}
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="tenant-domain">Tenant domain</label>
                  <input id="tenant-domain" type="text" value={ssoConfigTenantDomain} onChange={(e) => setSsoConfigTenantDomain(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="contoso.com" />
                </div>
              </form>
            </div>
          )}

          {/* Step 2 */}
          {activeStep === 2 && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <h2 className="text-xl font-semibold text-gray-950 mb-2">{STEPS[1].title}</h2>
              <p className="text-sm text-gray-500 mb-6">{STEPS[1].description}</p>
              <div className="grid grid-cols-3 gap-6">
                <div className="col-span-2">
                  <form className="space-y-6" onSubmit={(e) => e.preventDefault()}>
                    <div>
                      <p className="text-sm font-medium text-gray-700 mb-2">Industries ({selectedIndustries.length})</p>
                      <div className="grid grid-cols-3 gap-2">
                        {SUPPORTED_INDUSTRIES.map((item) => {
                          const checked = selectedIndustries.includes(item);
                          return (
                            <button key={item} type="button" onClick={() => setSelectedIndustries((prev) => checked ? prev.filter((v) => v !== item) : [...prev, item])} className={`text-sm px-3 py-2 rounded-md border ${checked ? 'border-primary-500 bg-primary-500 text-white' : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'}`}>{item}</button>
                          );
                        })}
                      </div>
                    </div>
                    <div>
                      <p className="text-sm font-medium text-gray-700 mb-2">Business Domains ({selectedDomains.length})</p>
                      <div className="grid grid-cols-3 gap-2">
                        {DEPARTMENTS.map((item) => {
                          const checked = selectedDomains.includes(item);
                          return (
                            <button key={item} type="button" onClick={() => setSelectedDomains((prev) => checked ? prev.filter((v) => v !== item) : [...prev, item])} className={`text-sm px-3 py-2 rounded-md border ${checked ? 'border-primary-500 bg-primary-500 text-white' : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'}`}>{item}</button>
                          );
                        })}
                      </div>
                    </div>
                  </form>
                </div>
                <div className="col-span-1">
                  <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 sticky top-4">
                    <p className="text-sm font-medium text-gray-700 mb-3">Configuration Summary</p>
                    <div className="mb-3">
                      <p className="text-xs text-gray-600 mb-1">Industries</p>
                      <div className="flex flex-wrap gap-2">
                        {selectedIndustries.length > 0 ? selectedIndustries.map((i) => (<span key={i} className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-primary-100 text-primary-800">{i}</span>)) : <span className="text-xs text-gray-400">None selected</span>}
                      </div>
                    </div>
                    <div>
                      <p className="text-xs text-gray-600 mb-1">Domains</p>
                      <div className="flex flex-wrap gap-2">
                        {selectedDomains.length > 0 ? selectedDomains.map((d) => (<span key={d} className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-primary-100 text-primary-800">{d}</span>)) : <span className="text-xs text-gray-400">None selected</span>}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Step 3 */}
          {activeStep === 3 && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <h2 className="text-xl font-semibold text-gray-950 mb-2">{STEPS[2].title}</h2>
              <p className="text-sm text-gray-500 mb-6">{STEPS[2].description}</p>
              <form className="space-y-6">
                <div>
                  <p className="text-sm font-medium text-gray-700 mb-2">Departments</p>
                  <div className="grid grid-cols-3 gap-2">
                    {DEPARTMENTS.map((item) => {
                      const checked = selectedDepartments.includes(item);
                      return (
                        <button key={item} type="button" onClick={() => setSelectedDepartments((prev) => checked ? prev.filter((v) => v !== item) : [...prev, item])} className={`text-sm px-3 py-2 rounded-md border ${checked ? 'border-primary-500 bg-primary-500 text-white' : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'}`}>{item}</button>
                      );
                    })}
                  </div>
                </div>
                <div>
                  <p className="text-sm font-medium text-gray-700 mb-2">Brands</p>
                  <input type="text" value={brandsText} onChange={(e) => setBrandsText(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="Dove, Lux, Lifebuoy (comma-separated)" />
                </div>
                <div>
                  <p className="text-sm font-medium text-gray-700 mb-2">Sites</p>
                  <input type="text" value={sitesText} onChange={(e) => setSitesText(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="Mumbai, Delhi, Bangalore (comma-separated)" />
                </div>
              </form>
            </div>
          )}

          {/* Step 4 */}
          {activeStep === 4 && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <h2 className="text-xl font-semibold text-gray-950 mb-2">{STEPS[3].title}</h2>
              <p className="text-sm text-gray-500 mb-6">{STEPS[3].description}</p>
              <form className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="role-name">Role name</label>
                  <input id="role-name" type="text" value={roleName} onChange={(e) => setRoleName(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="Dove India HR" required />
                </div>
                <div className="grid grid-cols-3 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="role-brands">Brands</label>
                    <input id="role-brands" type="text" value={roleBrands} onChange={(e) => setRoleBrands(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="Dove" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="role-countries">Countries</label>
                    <input id="role-countries" type="text" value={roleCountries} onChange={(e) => setRoleCountries(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="India" />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="role-departments">Departments</label>
                    <input id="role-departments" type="text" value={roleDepartments} onChange={(e) => setRoleDepartments(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="HR" />
                  </div>
                </div>
              </form>
            </div>
          )}

          {/* Step 5 */}
          {activeStep === 5 && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 shadow-sm">
              <h2 className="text-xl font-semibold text-gray-950 mb-2">{STEPS[4].title}</h2>
              <p className="text-sm text-gray-500 mb-6">{STEPS[4].description}</p>
              <form className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="invite-emails">User emails</label>
                  <input id="invite-emails" type="text" value={inviteEmails} onChange={(e) => setInviteEmails(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500" placeholder="user1@company.com, user2@company.com" />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="invite-role">Role</label>
                  <select id="invite-role" value={inviteRoleId} onChange={(e) => setInviteRoleId(e.target.value)} className="w-full rounded-md border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 bg-white">
                    <option value="">Select a role</option>
                    {createdRoles.map((role) => (<option key={role.id} value={role.id}>{role.name}</option>))}
                  </select>
                </div>
              </form>
            </div>
          )}
        </div>

        <PageFooter
          currentStep={activeStep}
          totalSteps={STEPS.length}
          onNext={handleWizardNext}
          onBack={handleWizardBack}
          onSaveAndExit={handleWizardSaveAndExit}
          isSaving={isWizardSaving}
          canProceed={getWizardCanProceed()}
        />
      </div>
    </div>
  );
}
