"use client";

import React from "react";
import { TimerIcon } from "@radix-ui/react-icons";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { RecipeList, RecipeSchedule } from "../../../../../types/recipe";
import { formatScheduleLabel, formatScheduleSummary } from "../utils/scheduleFormat";

type ScheduleListPopoverProps = {
  recipe: RecipeList;
  onRemoveSchedule: (recipeId: number, scheduleId: string) => void;
  onAddSchedule: (recipe: RecipeList) => void;
};

export default function ScheduleListPopover({
  recipe,
  onRemoveSchedule,
  onAddSchedule,
}: ScheduleListPopoverProps) {
  const schedules = recipe.schedules ?? [];
  if (schedules.length === 0) return null;

  const summary = formatScheduleSummary(schedules);

  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="inline-flex flex-col items-start gap-0.5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md"
          aria-label={`View ${schedules.length} schedule(s) for ${recipe.name}`}
        >
          <Badge
            variant="secondary"
            className="flex items-center gap-1.5 px-2 py-0.5 bg-amber-50 text-amber-900 border-amber-200 hover:bg-amber-100"
          >
            <TimerIcon width={14} height={14} className="text-amber-600" />
            Scheduled ({schedules.length})
          </Badge>
          {summary && (
            <span className="text-xs text-muted-foreground max-w-[220px] truncate pl-0.5">
              {summary}
            </span>
          )}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" side="right" className="w-72 p-3">
        <h2 className="text-sm font-bold mb-2">Schedules</h2>
        <div className="flex flex-col gap-2 max-h-48 overflow-y-auto">
          {schedules.map((sched: RecipeSchedule) => (
            <div
              key={sched.schedule_id}
              className="flex items-center justify-between gap-2 p-2 bg-primary-foreground rounded shadow-sm"
            >
              <span className="text-sm flex-1">{formatScheduleLabel(sched)}</span>
              <Button
                size="sm"
                variant="ghost"
                className="h-6 w-6 p-0 shrink-0 text-destructive hover:text-destructive"
                onClick={() => onRemoveSchedule(recipe.id, sched.schedule_id)}
                aria-label={`Remove schedule ${formatScheduleLabel(sched)}`}
                title="Remove this schedule"
              >
                ✕
              </Button>
            </div>
          ))}
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="w-full mt-3 text-xs"
          onClick={() => onAddSchedule(recipe)}
        >
          + Add schedule
        </Button>
      </PopoverContent>
    </Popover>
  );
}
