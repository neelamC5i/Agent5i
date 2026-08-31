"use client";

import React, { useState, useEffect, useMemo } from 'react';
import { CheckCircle2, Loader2, AlertCircle } from 'lucide-react';

interface EditorLoadingScreenProps {
  responseData: any | null;
  loadingState: {
    recipe?: boolean;
    agents: boolean;
    tools: boolean;
    customAgents: boolean;
    workflow?: boolean;
  };
  loadingErrors: string[];
  setLoadingErrors: (errors: string[]) => void;
  onComplete?: () => void;
}

const EditorLoadingScreen: React.FC<EditorLoadingScreenProps> = ({ 
  responseData, 
  loadingState, 
  loadingErrors,
  setLoadingErrors,
  onComplete 
}) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [stepStatus, setStepStatus] = useState<Array<'pending' | 'loading' | 'complete' | 'error'>>([
    'loading', 'pending', 'pending', 'pending', 'pending', 'pending'
  ]);

  // Use useMemo to prevent steps array from being recreated on each render
  const steps = useMemo(() => {
    const baseSteps = [
      { id: 0, label: "Initializing canvas...", minDisplayTime: 500 },
      { id: 1, label: "Loading agent templates...", apiDependency: 'agents', minDisplayTime: 300 },
      { id: 2, label: "Loading tool templates...", apiDependency: 'tools', minDisplayTime: 300 },
      { id: 3, label: responseData ? "Importing workflow data..." : "Preparing empty canvas...", 
        apiDependency: loadingState.workflow !== undefined ? 'workflow' : undefined, 
        minDisplayTime: 400 
      },
      { id: 4, label: "Initializing editor tools...", minDisplayTime: 300 },
      { id: 5, label: "Ready!", minDisplayTime: 200 }
    ];

    // Special case for recipe loading (only in edit mode)
    if (loadingState.recipe !== undefined) {
      baseSteps.splice(1, 0, { 
        id: 0.5, 
        label: "Loading recipe data...", 
        apiDependency: 'recipe', 
        minDisplayTime: 400 
      });
    }

    return baseSteps;
  }, [responseData, loadingState.workflow, loadingState.recipe]);

  useEffect(() => {
    let timer: NodeJS.Timeout;
    
    // Initial step (always starts)
    const advanceStep = (step: number) => {
      if (step >= steps.length) {
        // All steps are complete, notify parent
        if (onComplete) onComplete();
        return;
      }

      // Mark current step as loading
      setStepStatus(prevStatus => {
        const newStatus = [...prevStatus];
        newStatus[step] = 'loading';
        return newStatus;
      });
      setCurrentStep(step);

      const currentStep = steps[step];
      const minDisplayTime = currentStep.minDisplayTime || 300;
      
      // If this step depends on an API call
      if (currentStep.apiDependency) {
        const dependency = currentStep.apiDependency as keyof typeof loadingState;
        
        // Check for errors related to this step
        const hasError = loadingErrors.some(err => 
          err.toLowerCase().includes(dependency.toString().toLowerCase())
        );
        
        // If API call completed (either success or error)
        if (loadingState[dependency] === false || hasError) {
          timer = setTimeout(() => {
            // Mark step as complete or error
            setStepStatus(prevStatus => {
              const newStatus = [...prevStatus];
              newStatus[step] = hasError ? 'error' : 'complete';
              return newStatus;
            });
            
            // Move to next step after a short delay if there was an error
            if (hasError) {
              setTimeout(() => advanceStep(step + 1), 300);
            } else {
              advanceStep(step + 1);
            }
          }, minDisplayTime);
        } else {
          // Add a timeout to prevent getting stuck forever
          const timeoutDuration = 10000; // 10 seconds
          timer = setTimeout(() => {
            console.warn(`Step ${step} (${dependency}) timed out`);
            
            setStepStatus(prevStatus => {
              const newStatus = [...prevStatus];
              newStatus[step] = 'error';
              return newStatus;
            });
            
            // Add a generic error if none exists for this step
            // Check if an error message for this dependency already exists
            const errorExists = loadingErrors.some(err => 
              err.toLowerCase().includes(dependency.toString().toLowerCase())
            );
            
            if (!hasError && !errorExists) {
              const newError = `${dependency.toString().charAt(0).toUpperCase() + dependency.toString().slice(1)} loading timed out`;
              setLoadingErrors([...loadingErrors, newError]);
            }
            
            // Continue anyway
            setTimeout(() => advanceStep(step + 1), 300);
          }, timeoutDuration);
        }
      }
      else {
        // Step doesn't depend on API, just wait the minimum time
        timer = setTimeout(() => {
          // Mark step as complete
          setStepStatus(prevStatus => {
            const newStatus = [...prevStatus];
            newStatus[step] = 'complete';
            return newStatus;
          });
          
          // Move to next step
          advanceStep(step + 1);
        }, minDisplayTime);
      }
    };

    // Start with the first step
    advanceStep(0);
    
    return () => {
      clearTimeout(timer);
    };
  }, [loadingState, loadingErrors, steps, onComplete]);

  // Calculate progress percentage
  const completedSteps = stepStatus.filter(s => s === 'complete' || s === 'error').length;
  const totalSteps = steps.length;
  const progressPercent = ((completedSteps / (totalSteps - 1)) * 100);

  return (
    <div className="flex items-center justify-center w-full h-[90vh] bg-background">
      <div className="w-full max-w-md p-8 space-y-8 bg-card rounded-lg shadow-lg border border-border">
        <div className="space-y-2 text-center">
          <h2 className="text-2xl font-bold tracking-tight">Preparing Flow Editor</h2>
          <p className="text-sm text-muted-foreground">
            Please wait while we set up your workflow environment
          </p>
        </div>
        
        <div className="h-1 w-full bg-secondary rounded-full overflow-hidden">
          <div 
            className="h-full bg-primary transition-all duration-300 ease-in-out"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
        
        <div className="space-y-3">
          {steps.map((step, index) => (
            <div 
              key={step.id}
              className={`flex items-center justify-between ${
                index > currentStep ? 'opacity-40' : 'opacity-100'
              }`}
            >
              <span className="text-sm">{step.label}</span>
              <div className="flex items-center justify-center">
                {stepStatus[index] === 'loading' && (
                  <Loader2 size={18} className="animate-spin text-primary" />
                )}
                {stepStatus[index] === 'complete' && (
                  <CheckCircle2 size={18} className="text-primary" />
                )}
                {stepStatus[index] === 'error' && (
                  <AlertCircle size={18} className="text-destructive" />
                )}
                {stepStatus[index] === 'pending' && (
                  <div className="w-[18px] h-[18px] rounded-full border-2 border-muted" />
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Show errors if any */}
        {loadingErrors.length > 0 && (
          <div className="text-xs text-destructive bg-destructive/10 p-2 rounded-md mt-2">
            <p className="font-semibold">Some resources failed to load:</p>
            <ul className="list-disc list-inside mt-1">
              {loadingErrors.map((error, index) => (
                <li key={index}>{error}</li>
              ))}
            </ul>
            <p className="mt-1">The editor will continue loading with limited functionality.</p>
          </div>
        )}

        {stepStatus[steps.length - 1] === 'loading' && (
          <p className="text-center text-sm text-muted-foreground animate-pulse">
            Finalizing setup...
          </p>
        )}
        
        {stepStatus[steps.length - 1] === 'complete' && (
          <p className="text-center text-sm text-primary animate-pulse">
            Launching editor...
          </p>
        )}

        {/* Add a skip button for emergencies */}
        {(loadingErrors.length > 0 || stepStatus.some(s => s === 'error')) && (
          <div className="text-center">
            <button 
              onClick={onComplete}
              className="text-xs text-primary underline hover:text-primary/80"
            >
              Skip loading and proceed to editor
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default EditorLoadingScreen;