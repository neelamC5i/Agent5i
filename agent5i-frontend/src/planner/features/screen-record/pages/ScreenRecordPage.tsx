"use client";

import { useRouter } from 'next/navigation';

import { useUserScope } from '@/planner/shared/hooks/useUserScope';

export default function ScreenRecord() {
  const router = useRouter();
  const { isLoading: loading } = useUserScope();

  const handleBack = () => {
    router.push('/planner/dashboard');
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
          <div className="text-center mb-8">
            <h1 className="text-2xl font-semibold text-gray-950 mb-2">
              Screen Recording Feature Under Development
            </h1>
            <p className="text-sm text-gray-600">
              This feature is currently being developed and will be available soon.
            </p>
          </div>

          <div className="flex items-center justify-center gap-4">
            <button
              onClick={handleBack}
              className="px-6 py-2.5 rounded-lg border border-gray-300 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors"
            >
              Back
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
