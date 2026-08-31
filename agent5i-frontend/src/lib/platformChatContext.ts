import type { PlatformPageContext, PlatformPageKind } from "@/context/WorkflowContext";

/** API payload shape (snake_case) sent to POST /platform-chat/ */
export interface ApiPageContext {
  page: PlatformPageKind;
  pathname?: string;
  recipe_id?: string | number;
  recipe_name?: string;
  agent_id?: string | number;
  agent_name?: string;
  workflow?: {
    nodes: unknown[];
    edges: unknown[];
    stickyNotes?: unknown[];
  } | null;
  selected_node_id?: string | null;
  selected_step?: string | null;
  unsaved_changes?: boolean;
}

export function inferPageContext(pathname: string): Partial<PlatformPageContext> {
  if (pathname.startsWith("/recipe/inactive/flow")) {
    return { page: "orchestration_create", label: "New orchestration" };
  }
  if (/^\/recipe\/inactive\/edit\/[^/]+/.test(pathname)) {
    return { page: "orchestration_edit", label: "Orchestration editor" };
  }
  if (pathname.startsWith("/agent/")) {
    return { page: "agent", label: "Agent playground" };
  }
  if (pathname.startsWith("/recipe/")) {
    return { page: "orchestration_list", label: "Orchestrations" };
  }
  if (pathname === "/home" || pathname === "/") {
    return { page: "home", label: "Home" };
  }
  return { page: "other", label: "Platform" };
}

export function mergePageContext(
  pathname: string,
  pageContext: PlatformPageContext | null
): PlatformPageContext {
  const inferred = inferPageContext(pathname);
  const base: PlatformPageContext = {
    page: (inferred.page as PlatformPageKind) ?? "other",
    pathname,
    label: inferred.label,
  };
  if (!pageContext) return base;
  return {
    ...base,
    ...pageContext,
    pathname,
    workflow: pageContext.workflow ?? undefined,
  };
}

export function toApiPageContext(ctx: PlatformPageContext): ApiPageContext {
  const api: ApiPageContext = {
    page: ctx.page,
    pathname: ctx.pathname,
  };
  if (ctx.recipeId != null) api.recipe_id = ctx.recipeId;
  if (ctx.recipeName) api.recipe_name = ctx.recipeName;
  if (ctx.agentId != null) api.agent_id = ctx.agentId;
  if (ctx.agentName) api.agent_name = ctx.agentName;
  if (ctx.workflow) {
    api.workflow = ctx.workflow;
  }
  if (ctx.selectedNodeId != null) api.selected_node_id = ctx.selectedNodeId;
  if (ctx.selectedStep) api.selected_step = ctx.selectedStep;
  if (ctx.unsavedChanges) api.unsaved_changes = true;
  return api;
}
