import { Workflow } from "../../types/recipe";

/** Node count for list cards (supports trimmed list API payloads). */
export function workflowNodeCount(workflow?: Workflow | null): number {
  if (!workflow) {
    return 0;
  }
  if (typeof workflow.total_nodes === "number") {
    return workflow.total_nodes;
  }
  return workflow.nodes?.length ?? 0;
}
