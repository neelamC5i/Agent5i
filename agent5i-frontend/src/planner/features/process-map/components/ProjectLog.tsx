"use client";

import { ActivityHistoryPanel } from '@/planner/shared/components/ui/ActivityHistoryPanel';

interface ProjectItem {
  title: string;
  version: string;
}

interface ProjectLogProps {
  projects: ProjectItem[];
  onSelect?: (project: ProjectItem) => void;
}

export function ProjectLog({ projects, onSelect }: ProjectLogProps) {
  return (
    <aside className="w-80 min-w-[280px] max-w-[320px] bg-white border-r border-gray-200 h-[calc(100vh-56px)] overflow-hidden flex-shrink-0 flex flex-col">
      <div className="p-6 flex-1 overflow-y-auto min-h-0">
        <ActivityHistoryPanel
          ariaLabel="Project history"
          emptyState={null}
          isEmpty={projects.length === 0}
          itemGap="0.75rem"
          itemHeight="4.25rem"
          listClassName="space-y-3 pr-1"
          maxVisibleItems={8}
          title={
            <h2 className="text-lg font-bold text-gray-950">
              Project Log
            </h2>
          }
        >
          {projects.map((project, index) => (
            <button
              key={index}
              onClick={() => onSelect?.(project)}
              className="flex min-h-[4.25rem] w-full items-center justify-between gap-3 rounded-xl border border-gray-200 bg-white p-4 text-left shadow-sm transition-all duration-200 hover:border-primary-300 hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-200"
            >
              <span
                className="min-w-0 flex-1 whitespace-normal text-sm font-medium leading-5 text-gray-900 [overflow-wrap:anywhere]"
                title={project.title}
              >
                {project.title}
              </span>
              <span className="inline-flex flex-shrink-0 items-center rounded-full bg-primary-500 px-3 py-1 text-xs font-semibold text-white">
                {project.version}
              </span>
            </button>
          ))}
        </ActivityHistoryPanel>
      </div>
    </aside>
  );
}
