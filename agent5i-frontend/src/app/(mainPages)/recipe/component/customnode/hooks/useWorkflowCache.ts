import React from 'react';

export interface WorkflowMetadata {
  workflowId: string;
  created: number | null;
  lastUpdated: number | null;
  stepCount: number;
  hasData: boolean;
}

export interface StepData {
  data: any; // Output data
  inputs?: any; // Input data that was used for this step
  timestamp: number;
  nodeId?: string;
  updated?: number;
}

export interface WorkflowCacheData {
  created: number;
  lastUpdated: number;
  steps: Record<string, StepData>;
}

/**
 * Custom hook for managing workflow execution cache in localStorage
 */
export const useWorkflowCache = () => {
  // Get unique session ID for new workflows
  const [sessionId] = React.useState(() => `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`);

  // Get consistent workflow ID from URL
  const getWorkflowId = React.useCallback(() => {
    try {
      const currentPath = window.location.pathname;
      
      // Extract ID from URL patterns:
      // /recipe/inactive/edit/194 -> workflow ID: 194
      // /recipe/inactive/flow -> workflow ID: unique session ID (for new workflows)
      const editMatch = currentPath.match(/\/recipe\/[^/]+\/edit\/(\d+)/);
      if (editMatch) {
        return `workflow_${editMatch[1]}`;
      }
      
      // For new workflow flow page, use unique session-based identifier
      if (currentPath.includes('/recipe/') && currentPath.includes('/flow')) {
        return `workflow_new_${sessionId}`;
      }
      
      // Fallback - use path hash for any other cases
      return `workflow_${Math.abs(currentPath.split('').reduce((a, b) => {
        a = ((a << 5) - a) + b.charCodeAt(0);
        return a & a;
      }, 0))}`;
    } catch (error) {
      console.warn('Failed to generate workflow ID from URL:', error);
      return `workflow_fallback_${Date.now()}`;
    }
  }, [sessionId]);

  // Determine if workflow is new (should use sessionStorage) or saved (should use localStorage)
  const isNewWorkflow = React.useCallback((workflowId: string) => {
    return workflowId.includes('workflow_new_');
  }, []);

  // Get appropriate storage based on workflow type
  const getStorage = React.useCallback((workflowId: string) => {
    return isNewWorkflow(workflowId) ? sessionStorage : localStorage;
  }, [isNewWorkflow]);

  // Cache execution data in localStorage/sessionStorage with hierarchical structure
  const cacheExecutionData = React.useCallback((stepNumber: number, data: any, nodeId?: string, inputs?: any) => {
    // console.log('cacheExecutionData called with:', {
    //   stepNumber,
    //   data: data ? 'has data' : 'no data',
    //   nodeId,
    //   inputs: inputs ? 'has inputs' : 'no inputs',
    //   inputsKeys: inputs ? Object.keys(inputs) : []
    // });
    
    try {
      const wfId = getWorkflowId();
      const storage = getStorage(wfId);
      const cacheKey = `workflow_executions`;
      // console.log('Caching to:', { wfId, cacheKey, storageType: isNewWorkflow(wfId) ? 'sessionStorage' : 'localStorage' });
      
      // Get existing workflow executions
      const existingCache = storage.getItem(cacheKey);
      let workflowExecutions: Record<string, WorkflowCacheData> = {};
      
      // console.log('Existing cache:', existingCache);
      
      if (existingCache) {
        workflowExecutions = JSON.parse(existingCache);
      }
      
      // console.log('Parsed workflowExecutions:', workflowExecutions);
      
      // Initialize workflow if it doesn't exist
      if (!workflowExecutions[wfId]) {
        workflowExecutions[wfId] = {
          created: Date.now(),
          lastUpdated: Date.now(),
          steps: {}
        };
        // console.log('Initialized new workflow:', wfId);
      }
      
      // Update workflow timestamp
      workflowExecutions[wfId].lastUpdated = Date.now();
      
      // Update step data with both inputs and outputs
      const existingStep = workflowExecutions[wfId].steps[stepNumber];
      const stepData = {
        data,
        inputs: inputs || (existingStep?.inputs), // Preserve existing inputs if new inputs are undefined
        timestamp: Date.now(),
        nodeId,
        updated: Date.now()
      };
      
      workflowExecutions[wfId].steps[stepNumber] = stepData;
      
      // console.log('About to save step data:', {
      //   stepNumber,
      //   stepData,
      //   hasExistingStep: !!existingStep,
      //   existingInputs: existingStep?.inputs ? 'has existing inputs' : 'no existing inputs',
      //   newInputs: inputs ? 'has new inputs' : 'no new inputs',
      //   finalInputs: stepData.inputs ? 'final has inputs' : 'final no inputs'
      // });
      
      // Save to appropriate storage
      const finalData = JSON.stringify(workflowExecutions);
      storage.setItem(cacheKey, finalData);
      // console.log('Saved to storage:', { cacheKey, dataLength: finalData.length, storageType: isNewWorkflow(wfId) ? 'sessionStorage' : 'localStorage' });
      
      // Verify the save
      // const verification = storage.getItem(cacheKey);
      // console.log('Verification check:', {
      //   saved: !!verification,
      //   parsedBack: verification ? JSON.parse(verification) : null
      // });
      
    } catch (error) {
      console.error('Failed to cache execution data:', error);
    }
  }, [getWorkflowId, getStorage, isNewWorkflow]);

  // Get cached execution data for a specific step
  const getCachedExecutionData = React.useCallback((stepNumber: number) => {
    try {
      const wfId = getWorkflowId();
      const storage = getStorage(wfId);
      const cacheKey = `workflow_executions`;
      const cached = storage.getItem(cacheKey);
      
      if (cached) {
        const workflowExecutions = JSON.parse(cached);
        const workflowData = workflowExecutions[wfId];
        
        if (workflowData && workflowData.steps[stepNumber]) {
          return workflowData.steps[stepNumber].data;
        }
      }
    } catch (error) {
      console.warn('Failed to get cached execution data:', error);
    }
    return null;
  }, [getWorkflowId, getStorage]);

  // Cache multi-step results from API response
  const cacheMultiStepResults = React.useCallback((result: any) => {
    try {
      if (typeof result === 'object' && result !== null) {
        // Check if result contains step-based data like { "1": "output1", "2": "output2" }
        const stepKeys = Object.keys(result).filter(key => /^\d+$/.test(key));
        
        if (stepKeys.length > 0) {
          stepKeys.forEach(stepKey => {
            const stepNumber = parseInt(stepKey, 10);
            // Note: Multi-step results from API don't have input context, so inputs will be null
            cacheExecutionData(stepNumber, result[stepKey], undefined, undefined);
          });
        }
      }
    } catch (error) {
      console.warn('Failed to cache multi-step results:', error);
    }
  }, [cacheExecutionData]);

  // Clear execution data for current workflow
  const clearExecutionData = React.useCallback(() => {
    try {
      const wfId = getWorkflowId();
      const storage = getStorage(wfId);
      const cacheKey = `workflow_executions`;
      const existingCache = storage.getItem(cacheKey);
      
      if (existingCache) {
        const workflowExecutions = JSON.parse(existingCache);
        
        // Remove the current workflow's data
        if (workflowExecutions[wfId]) {
          delete workflowExecutions[wfId];
          storage.setItem(cacheKey, JSON.stringify(workflowExecutions));
        }
      }
    } catch (error) {
      console.warn('Failed to clear execution data:', error);
    }
  }, [getWorkflowId, getStorage]);

  // Get all cached step results up to current step
  const getAllCachedSteps = React.useCallback((currentStep: number): Record<number, any> => {
    try {
      const wfId = getWorkflowId();
      const storage = getStorage(wfId);
      const cacheKey = `workflow_executions`;
      // console.log('getAllCachedSteps called:', { currentStep, wfId, cacheKey, storageType: isNewWorkflow(wfId) ? 'sessionStorage' : 'localStorage' });
      
      const cached = storage.getItem(cacheKey);
      // console.log('Cache data:', cached);
      
      if (cached) {
        const workflowExecutions = JSON.parse(cached);
        const workflowData = workflowExecutions[wfId];
        // console.log('Parsed cache data:', { workflowExecutions, workflowData });
        
        if (workflowData && workflowData.steps) {
          const result: Record<number, any> = {};
          Object.entries(workflowData.steps).forEach(([stepKey, stepData]) => {
            const stepNum = parseInt(stepKey, 10);
            if (stepNum <= currentStep) {
              result[stepNum] = stepData; // Return full stepData object
            }
          });
          // console.log('Returning cache result:', result);
          return result;
        }
      }
      
      // console.log('No cache data found, returning empty object');
    } catch (error) {
      console.warn('Failed to get all cached steps:', error);
    }
    return {};
  }, [getWorkflowId, getStorage, isNewWorkflow]);

  // Get workflow metadata
  const getWorkflowMetadata = React.useCallback((): WorkflowMetadata => {
    try {
      const wfId = getWorkflowId();
      const cacheKey = `workflow_executions`;
      const cached = localStorage.getItem(cacheKey);
      
      if (cached) {
        const workflowExecutions = JSON.parse(cached);
        const workflowData = workflowExecutions[wfId];
        
        if (workflowData) {
          return {
            workflowId: wfId,
            created: workflowData.created,
            lastUpdated: workflowData.lastUpdated,
            stepCount: Object.keys(workflowData.steps || {}).length,
            hasData: Object.keys(workflowData.steps || {}).length > 0
          };
        }
      }
      
      return {
        workflowId: wfId,
        created: null,
        lastUpdated: null,
        stepCount: 0,
        hasData: false
      };
    } catch (error) {
      console.warn('Failed to get workflow metadata:', error);
      return { workflowId: 'unknown', created: null, lastUpdated: null, stepCount: 0, hasData: false };
    }
  }, [getWorkflowId, getStorage]);

  // Cleanup old workflow data (optional utility)
  const cleanupOldWorkflows = React.useCallback((maxAgeHours: number = 24) => {
    try {
      const cacheKey = `workflow_executions`;
      const cached = localStorage.getItem(cacheKey);
      
      if (cached) {
        const workflowExecutions = JSON.parse(cached);
        const cutoffTime = Date.now() - (maxAgeHours * 60 * 60 * 1000);
        
        Object.keys(workflowExecutions).forEach(workflowId => {
          const workflowData = workflowExecutions[workflowId];
          if (workflowData.lastUpdated < cutoffTime) {
            delete workflowExecutions[workflowId];
          }
        });
        
        localStorage.setItem(cacheKey, JSON.stringify(workflowExecutions));
      }
    } catch (error) {
      console.warn('Failed to cleanup old workflows:', error);
    }
  }, []);

  // Debug: Log the current workflow ID for verification
  const currentWorkflowId = getWorkflowId();
  React.useEffect(() => {
    // console.log('NodeToolbar - Current Workflow ID:', currentWorkflowId, 'from URL:', window.location.pathname);
  }, [currentWorkflowId]);

  return {
    workflowId: currentWorkflowId,
    cacheExecutionData,
    getCachedExecutionData,
    cacheMultiStepResults,
    clearExecutionData,
    getAllCachedSteps,
    getWorkflowMetadata,
    cleanupOldWorkflows
  };
};