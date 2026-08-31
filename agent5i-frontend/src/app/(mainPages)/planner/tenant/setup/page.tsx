"use client";

import { PageFooter } from '@/planner/features/tenant-setup/pages/PageFooter';

export default function TenantSetupPage() {
  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <div className="flex-1 p-8">
        <h1 className="text-xl font-semibold text-gray-950 mb-2">Tenant Setup</h1>
        <p className="text-sm text-gray-500 mb-6">Complete the setup wizard to configure your tenant.</p>
        {/* Wizard steps will be rendered here */}
      </div>
      <PageFooter
        currentStep={1}
        totalSteps={4}
        onNext={() => {}}
        onBack={() => {}}
      />
    </div>
  );
}
