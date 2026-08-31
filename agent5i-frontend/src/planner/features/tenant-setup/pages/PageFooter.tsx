"use client";

import { Button } from '@/planner/shared/components/ui/Button';

interface PageFooterProps {
  currentStep: number;
  totalSteps: number;
  onNext: () => void | Promise<void>;
  onBack: () => void;
  onSaveAndExit?: () => void | Promise<void>;
  isSaving?: boolean;
  canProceed?: boolean;
}

export function PageFooter({
  currentStep,
  totalSteps,
  onNext,
  onBack,
  onSaveAndExit,
  isSaving = false,
  canProceed = true,
}: PageFooterProps) {
  const handleSaveAndExit = async () => {
    if (onSaveAndExit) {
      await onSaveAndExit();
    }
  };

  const isBackDisabled = currentStep === 1;
  const isNextDisabled = isSaving || !canProceed;

  return (
    <div className="border-t border-gray-200/10 bg-gray-50 py-3 mt-auto">
      <div className="flex items-center justify-between">
        {/* Left: Back button */}
        <div>
          {!isBackDisabled && (
            <button
              type="button"
              onClick={onBack}
              className="text-sm text-gray-600 hover:text-gray-900 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              disabled={isBackDisabled}
            >
              ← Back
            </button>
          )}
        </div>

        {/* Right: Save & Exit and Next buttons */}
        <div className="flex items-center gap-3">
          {onSaveAndExit && (
            <button
              type="button"
              onClick={handleSaveAndExit}
              className="text-sm text-gray-600 hover:text-gray-900 transition-colors"
            >
              Save & Exit
            </button>
          )}
          <Button
            type="button"
            variant="primary"
            onClick={onNext}
            disabled={isNextDisabled}
            className="h-10"
          >
            {isSaving ? 'Saving...' : currentStep === totalSteps ? 'Complete' : 'Next'}
          </Button>
        </div>
      </div>
    </div>
  );
}
