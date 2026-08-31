import { ChevronDown, ChevronRight, Users, Bot, Wrench, Network, GitBranch } from "lucide-react";
import ImageWithFallback from "@/components/ImageWithFallback";
import { Badge } from "@/components/ui/badge";

interface NodeHeaderProps {
  data: any;
  onOpenNodeToolbar: () => void;
  onDeleteClick: () => void;
  // Pattern-specific props
  isPatternExpanded?: boolean;
  onTogglePatternWorkers?: () => void;
}

const NodeHeader = ({ 
  data, 
  onOpenNodeToolbar, 
  isPatternExpanded = false,
  onTogglePatternWorkers
}: NodeHeaderProps) => {
  
  const isSupervisorPattern = data?.agent_type === "custom-supervisor" && data?.workers_config;
  const isSequentialPattern = data?.agent_type === "custom-sequential" && data?.nodes_config;
  const isPattern = isSupervisorPattern || isSequentialPattern;
  
  const workerCount = data?.workers_config?.length || data?.nodes_config?.length || 0;

  const getTypeIcon = () => {
    if (isSupervisorPattern) return <Network className="h-5 w-5 text-purple-500" />;
    if (isSequentialPattern) return <GitBranch className="h-5 w-5 text-blue-500" />;
    if (data?.type === 'tools') return <Wrench className="h-5 w-5 text-emerald-500" />;
    return <Bot className="h-5 w-5 text-primary" />;
  };
  
  return (
    <div className="space-y-2">
      <div
        className="flex items-center gap-3 cursor-pointer"
        onClick={() => {
          onOpenNodeToolbar();
        }}
      >
        {/* Avatar */}
        <div className="h-10 w-10 rounded-lg flex items-center justify-center shrink-0 bg-muted/50 border border-border/50 overflow-hidden">
          {data.image_url ? (
            <ImageWithFallback
              src={data.image_url}
              alt={data?.name}
              fallbackText={data?.name}
              className="h-full w-full object-cover"
            />
          ) : (
            getTypeIcon()
          )}
        </div>

        {/* Name & meta */}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-card-foreground truncate leading-tight">{data?.name}</p>
          <div className="flex items-center gap-1.5 mt-0.5">
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0 h-4 font-normal">
              Step {data?.step}
            </Badge>
            {isPattern && (
              <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-4 font-normal gap-0.5">
                <Users className="h-2.5 w-2.5" />
                {workerCount}
              </Badge>
            )}
          </div>
        </div>
      </div>

      {/* Pattern expand toggle */}
      {isPattern && onTogglePatternWorkers && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onTogglePatternWorkers();
          }}
          className="flex items-center gap-1 w-full px-2 py-1 text-xs bg-muted/50 hover:bg-muted rounded-md transition-colors text-muted-foreground"
        >
          <Users className="h-3 w-3" />
          <span>{isSupervisorPattern ? 'Workers' : 'Steps'} ({workerCount})</span>
          {isPatternExpanded ? <ChevronDown className="h-3 w-3 ml-auto" /> : <ChevronRight className="h-3 w-3 ml-auto" />}
        </button>
      )}
    </div>
  );
};
export default NodeHeader;
