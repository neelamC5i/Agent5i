import React from 'react';
import { Breadcrumb, BreadcrumbItem, BreadcrumbLink, BreadcrumbList, BreadcrumbSeparator } from '@/components/ui/breadcrumb';
import { useRouter } from 'next/navigation';

interface FlowBreadcrumbProps {
  agentFlowName?: string | undefined;
  hasUnsavedChanges: boolean;
}

const FlowBreadcrumb: React.FC<FlowBreadcrumbProps> = ({ 
  agentFlowName, 
  hasUnsavedChanges,
}) => {

  const router = useRouter();
  return (
    <Breadcrumb>
      <BreadcrumbList>
        <BreadcrumbItem onClick={() => router.push("/recipe/inactive")} className="cursor-pointer">
          <BreadcrumbLink>Orchestrator</BreadcrumbLink>
        </BreadcrumbItem>
        <BreadcrumbSeparator />
        <BreadcrumbItem className="cursor-pointer">
          <BreadcrumbLink className="text-primary text-md font-semibold max-w-[500px] truncate">
            {agentFlowName || 'Create Orchestrator'}
          </BreadcrumbLink>
          {hasUnsavedChanges && <span className="text-xs text-muted-foreground">*</span>}
        </BreadcrumbItem>
      </BreadcrumbList>
    </Breadcrumb>
  );
};

export default FlowBreadcrumb;