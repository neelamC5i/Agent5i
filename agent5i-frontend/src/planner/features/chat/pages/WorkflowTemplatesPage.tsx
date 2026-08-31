"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';

import { useUserScope } from '@/planner/shared/hooks/useUserScope';

interface WorkflowTemplate {
  id: string;
  title: string;
  description: string;
}

const workflowTemplates: WorkflowTemplate[] = [
  {
    id: 'employee-onboarding',
    title: 'Create Employee Onboarding Workflow',
    description: 'Automated process for new hire setup and orientation'
  },
  {
    id: 'appraisal-process',
    title: 'Design Appraisal Process',
    description: 'Performance review and feedback workflow'
  },
  {
    id: 'attendance-automation',
    title: 'Attendance Automation Map',
    description: 'Track and manage employee time and attendance'
  },
  {
    id: 'invoice-processing',
    title: 'Invoice Processing Workflow',
    description: 'Streamline invoice approval and payment'
  },
  {
    id: 'start-scratch',
    title: 'Start from Scratch',
    description: 'Build a custom workflow tailored to your needs'
  }
];

export default function WorkflowTemplates() {
  const router = useRouter();
  const { isLoading: loading } = useUserScope();
  const [selectedTemplate, setSelectedTemplate] = useState<string | null>(null);

  const handleBack = () => {
    router.push('/planner/dashboard');
  };

  const handleContinue = () => {
    router.push('/planner/chat');
  };

  if (loading) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Loading…</p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="flex items-center justify-center py-12 px-4">
      <div className="w-full max-w-3xl">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-2xl font-semibold text-gray-950 mb-2">
            Select a Workflow Template
          </h1>
          <p className="text-sm text-gray-600">
            Choose a pre-configured workflow or start from scratch
          </p>
        </div>

        {/* Template Cards */}
        <div className="space-y-4 mb-8">
          {workflowTemplates.map((template) => (
            <button
              key={template.id}
              onClick={() => setSelectedTemplate(template.id)}
              className={`w-full text-left bg-white rounded-lg border-2 p-5 transition-all duration-200 hover:border-primary-300 hover:shadow-md ${
                selectedTemplate === template.id
                  ? 'border-primary-500 bg-primary-50'
                  : 'border-gray-200'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex-1">
                  <h3 className="text-base font-semibold text-gray-950 mb-1">
                    {template.title}
                  </h3>
                  <p className="text-sm text-gray-600">
                    {template.description}
                  </p>
                </div>
                <div className="ml-4">
                  <div
                    className={`w-5 h-5 rounded-full border-2 flex items-center justify-center transition-colors ${
                      selectedTemplate === template.id
                        ? 'border-primary-500 bg-primary-500'
                        : 'border-gray-300 bg-white'
                    }`}
                  >
                    {selectedTemplate === template.id && (
                      <div className="w-2 h-2 rounded-full bg-white" />
                    )}
                  </div>
                </div>
              </div>
            </button>
          ))}
        </div>

        {/* Footer Buttons */}
        <div className="flex items-center justify-end gap-4">
          <button
            onClick={handleBack}
            className="px-6 py-2.5 rounded-lg border border-gray-300 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
          >
            Back
          </button>
          <button
            onClick={handleContinue}
            className="px-6 py-2.5 rounded-lg bg-primary-500 text-sm font-semibold text-white hover:bg-primary-600 transition-colors shadow-sm"
          >
            Continue
          </button>
        </div>
      </div>
      </div>
    </div>
  );
}
