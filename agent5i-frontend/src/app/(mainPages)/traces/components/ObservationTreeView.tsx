import React from "react";
import { Badge } from "@/components/ui/badge";
import { ChevronDown, ChevronRight } from "lucide-react";
import { TraceObservation, getObservationTypeInfo } from "@/app/services/traces";
import { ObservationTreeNode } from "../utils";
import { formatDuration, formatCost } from "../utils";

interface ObservationTreeViewProps {
  tree: ObservationTreeNode[];
  selectedId: string | null;
  collapsedNodes: Set<string>;
  onSelect: (observation: TraceObservation) => void;
  onToggleCollapse: (id: string) => void;
}

interface TreeNodeProps {
  node: ObservationTreeNode;
  selectedId: string | null;
  collapsedNodes: Set<string>;
  onSelect: (observation: TraceObservation) => void;
  onToggleCollapse: (id: string) => void;
}

const TreeNode: React.FC<TreeNodeProps> = ({
  node,
  selectedId,
  collapsedNodes,
  onSelect,
  onToggleCollapse,
}) => {
  const { observation, children } = node;
  const typeInfo = getObservationTypeInfo(observation.type);
  const isSelected = selectedId === observation.id;
  const isCollapsed = collapsedNodes.has(observation.id);
  const hasChildren = children.length > 0;
  const tokenTotal = observation.total_tokens ?? 0;

  return (
    <div >
      {/* Node row */}
      <div
        className={`flex items-start gap-1 px-2 py-1.5 rounded-md cursor-pointer text-xs transition-colors whitespace-nowrap
          ${isSelected ? "bg-primary/10 border border-primary/30" : "hover:bg-muted/60"}`}
        style={{ paddingLeft: `${node.depth * 10 + 8}px` }}
        onClick={() => onSelect(observation)}
      >
        {/* Collapse toggle */}
        <button
          className="shrink-0 mt-0.5 p-0 bg-transparent border-none cursor-pointer"
          onClick={(e) => {
            e.stopPropagation();
            if (hasChildren) onToggleCollapse(observation.id);
          }}
          style={{ width: 16, visibility: hasChildren ? "visible" : "hidden" }}
        >
          {isCollapsed ? (
            <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
          ) : (
            <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
          )}
        </button>

        {/* Type icon */}
        <span className="shrink-0 mt-0.5">{typeInfo.icon}</span>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="font-medium truncate">{observation.name}</span>
            {observation.model && (
              <Badge variant="secondary" className="text-[10px] px-1 py-0 h-4">
                {observation.model}
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-2 mt-0.5 text-muted-foreground text-[10px]">
            <span>{formatDuration(observation.start_time, observation.end_time)}</span>
            {tokenTotal > 0 && (
              <span>
                {observation.prompt_tokens ?? 0} → {observation.completion_tokens ?? 0} (∑ {tokenTotal})
              </span>
            )}
            {observation.calculated_total_cost > 0 && (
              <span>{formatCost(observation.calculated_total_cost)}</span>
            )}
          </div>
        </div>

        {/* Type badge */}
        <Badge
          variant="outline"
          className={`${typeInfo.textColor} text-[10px] px-1 py-0 h-4 shrink-0`}
        >
          {typeInfo.label}
        </Badge>
      </div>

      {/* Children */}
      {hasChildren && !isCollapsed && (
        <div className="relative">
          {/* Vertical connector line */}
          <div
            className="absolute border-l border-muted-foreground/20"
            style={{
              left: `${node.depth * 16 + 16}px`,
              top: 0,
              bottom: 0,
            }}
          />
          {children.map((child) => (
            <TreeNode
              key={child.observation.id}
              node={child}
              selectedId={selectedId}
              collapsedNodes={collapsedNodes}
              onSelect={onSelect}
              onToggleCollapse={onToggleCollapse}
            />
          ))}
        </div>
      )}
    </div>
  );
};

export const ObservationTreeView: React.FC<ObservationTreeViewProps> = ({
  tree,
  selectedId,
  collapsedNodes,
  onSelect,
  onToggleCollapse,
}) => {
  return (
    <div className="space-y-0.5">
      {tree.map((node) => (
        <TreeNode
          key={node.observation.id}
          node={node}
          selectedId={selectedId}
          collapsedNodes={collapsedNodes}
          onSelect={onSelect}
          onToggleCollapse={onToggleCollapse}
        />
      ))}
    </div>
  );
};
