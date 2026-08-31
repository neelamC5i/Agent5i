"use client";

import { createContext, useCallback, useContext, useRef, useState } from "react";

export type PlatformPageKind =
  | "orchestration_create"
  | "orchestration_edit"
  | "agent"
  | "orchestration_list"
  | "home"
  | "other";

export interface WorkflowPayload {
  nodes: unknown[];
  edges: unknown[];
  stickyNotes?: unknown[];
}

export interface PlatformPageContext {
  page: PlatformPageKind;
  pathname?: string;
  label?: string;
  recipeId?: string | number;
  recipeName?: string;
  agentId?: string | number;
  agentName?: string;
  workflow?: WorkflowPayload | null;
  selectedNodeId?: string | null;
  selectedStep?: string | null;
  unsavedChanges?: boolean;
}

export type PageSelectionPatch = {
  selectedNodeId?: string | null;
  selectedStep?: string | null;
  unsavedChanges?: boolean;
};

type WorkflowApplyHandler = (workflow: WorkflowPayload) => void;

interface PlatformChatContextValue {
  pageContext: PlatformPageContext | null;
  setPageContext: (ctx: PlatformPageContext | null) => void;
  updatePageSelection: (patch: PageSelectionPatch) => void;
  workflow: WorkflowPayload | null;
  setWorkflow: (wf: WorkflowPayload | object | null) => void;
  registerWorkflowApplyHandler: (handler: WorkflowApplyHandler | null) => void;
  applyWorkflowFromChat: (workflow: WorkflowPayload) => void;
  registerPlatformChatClose: (handler: (() => void) | null) => void;
  closePlatformChat: () => void;
}

const PlatformChatContext = createContext<PlatformChatContextValue>({
  pageContext: null,
  setPageContext: () => undefined,
  updatePageSelection: () => undefined,
  workflow: null,
  setWorkflow: () => undefined,
  registerWorkflowApplyHandler: () => undefined,
  applyWorkflowFromChat: () => undefined,
  registerPlatformChatClose: () => undefined,
  closePlatformChat: () => undefined,
});

export function WorkflowContextProvider({ children }: { children: React.ReactNode }) {
  const [pageContext, setPageContextState] = useState<PlatformPageContext | null>(null);
  const workflowApplyRef = useRef<WorkflowApplyHandler | null>(null);
  const platformChatCloseRef = useRef<(() => void) | null>(null);

  const setPageContext = useCallback((ctx: PlatformPageContext | null) => {
    setPageContextState(ctx);
  }, []);

  const updatePageSelection = useCallback((patch: PageSelectionPatch) => {
    setPageContextState((prev) => {
      if (!prev) return prev;
      const hasChange =
        (patch.selectedNodeId !== undefined &&
          patch.selectedNodeId !== prev.selectedNodeId) ||
        (patch.selectedStep !== undefined &&
          patch.selectedStep !== prev.selectedStep) ||
        (patch.unsavedChanges !== undefined &&
          patch.unsavedChanges !== prev.unsavedChanges);
      if (!hasChange) return prev;
      return { ...prev, ...patch };
    });
  }, []);

  const setWorkflow = useCallback((wf: WorkflowPayload | object | null) => {
    setPageContextState((prev) => {
      if (!wf) return prev ? { ...prev, workflow: null } : null;
      const workflow = wf as WorkflowPayload;
      if (!prev) return { page: "other", workflow };
      return { ...prev, workflow };
    });
  }, []);

  const registerWorkflowApplyHandler = useCallback((handler: WorkflowApplyHandler | null) => {
    workflowApplyRef.current = handler;
  }, []);

  const applyWorkflowFromChat = useCallback((workflow: WorkflowPayload) => {
    setPageContextState((prev) =>
      prev ? { ...prev, workflow } : { page: "other", workflow }
    );
    workflowApplyRef.current?.(workflow);
  }, []);

  const registerPlatformChatClose = useCallback((handler: (() => void) | null) => {
    platformChatCloseRef.current = handler;
  }, []);

  const closePlatformChat = useCallback(() => {
    platformChatCloseRef.current?.();
  }, []);

  const workflow = pageContext?.workflow ?? null;

  return (
    <PlatformChatContext.Provider
      value={{
        pageContext,
        setPageContext,
        updatePageSelection,
        workflow,
        setWorkflow,
        registerWorkflowApplyHandler,
        applyWorkflowFromChat,
        registerPlatformChatClose,
        closePlatformChat,
      }}
    >
      {children}
    </PlatformChatContext.Provider>
  );
}

export function useWorkflowContext() {
  return useContext(PlatformChatContext);
}
