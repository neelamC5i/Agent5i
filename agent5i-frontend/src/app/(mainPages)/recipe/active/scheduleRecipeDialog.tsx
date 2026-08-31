"use client";
import React, { useEffect, useMemo, useState } from "react";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { useToast } from "@/hooks/use-toast";
import { scheduleRecipe } from "@/app/services/recipe";
import {
  buildSchedulePreview,
  SCHEDULE_TIMEZONE_LABEL,
  validateScheduleTime,
} from "../utils/scheduleFormat";
import type { RecipeList } from "../../../../../types/recipe";

const daysOfWeek = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"];
const DEFAULT_TIME = "12:00";

type SchedularDialogProps = {
  openScheduler: boolean;
  setOpenScheduler: (open: boolean) => void;
  selectedRecipe: RecipeList | null;
  setApiStatus: React.Dispatch<React.SetStateAction<boolean>>;
};

const SchedularDialog = ({
  openScheduler,
  setOpenScheduler,
  selectedRecipe,
  setApiStatus,
}: SchedularDialogProps) => {
  const { toast } = useToast();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [selectedTime, setSelectedTime] = useState<string>(DEFAULT_TIME);
  const [selectedDays, setSelectedDays] = useState<string[]>([]);
  const [dayError, setDayError] = useState<string | null>(null);

  useEffect(() => {
    if (openScheduler) {
      setSelectedTime(DEFAULT_TIME);
      setSelectedDays([]);
      setDayError(null);
    }
  }, [openScheduler]);

  const timeCheck = useMemo(() => validateScheduleTime(selectedTime), [selectedTime]);
  const isFormValid = timeCheck.valid && selectedDays.length > 0;
  const preview = useMemo(
    () => buildSchedulePreview(selectedDays, selectedTime),
    [selectedDays, selectedTime]
  );

  const handleDayToggle = (day: string) => {
    setSelectedDays((prev) => {
      const next = prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day];
      if (next.length > 0) setDayError(null);
      return next;
    });
  };

  const handleSubmit = async () => {
    if (!timeCheck.valid) {
      toast({
        title: "Error!",
        description: "Please select a valid time.",
        variant: "destructive",
        duration: 2000,
      });
      return;
    }

    if (selectedDays.length === 0) {
      setDayError("Select at least one day of the week.");
      return;
    }

    setIsSubmitting(true);

    const trigger = {
      hour: timeCheck.hour!,
      minute: timeCheck.minute!,
      day_of_week: selectedDays.map((day) => day.toLowerCase()).join(","),
    };

    const payload = JSON.stringify({
      id: selectedRecipe?.id,
      trigger,
    });

    try {
      const response = await scheduleRecipe(payload);
      if (response.ok) {
        setApiStatus((prev) => !prev);
        toast({
          title: "Schedule Saved",
          description: "Your schedule has been successfully created.",
          variant: "success",
          duration: 2000,
        });
        setOpenScheduler(false);
      } else {
        let description = "There was an error scheduling the recipe.";
        try {
          const result = await response.json();
          if (result?.message) description = result.message;
          if (result?.errors?.day_of_week) {
            description = result.errors.day_of_week;
            setDayError(result.errors.day_of_week);
          } else if (result?.errors?.time) {
            description = result.errors.time;
          }
        } catch {
          /* use default message */
        }
        toast({
          title: "Failed to schedule",
          description,
          variant: "destructive",
          duration: 3000,
        });
      }
    } catch {
      toast({
        title: "Failed to schedule",
        description: "There was an error scheduling the recipe.",
        variant: "destructive",
        duration: 2000,
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={openScheduler} onOpenChange={setOpenScheduler}>
      <DialogContent className="sm:max-w-[425px] bg-popover">
        <DialogHeader>
          <DialogTitle className="text-muted-foreground font-bold text-xl">
            Schedule Orchestrator
          </DialogTitle>
        </DialogHeader>

        <div className="flex flex-col gap-4 py-4">
          <div className="flex flex-col">
            <Label className="text-muted-foreground font-medium mb-1">
              Select Time <span className="text-destructive">*</span>
            </Label>
            <input
              type="time"
              value={selectedTime}
              onChange={(e) => setSelectedTime(e.target.value)}
              className="w-full border rounded-lg px-3 py-2"
              required
            />
            <p className="text-xs text-muted-foreground mt-1">
              Runs weekly in Asia/Kolkata ({SCHEDULE_TIMEZONE_LABEL})
            </p>
          </div>

          <div className="flex flex-col">
            <div className="flex items-center justify-between mb-2">
              <Label className="text-muted-foreground font-medium">
                Repeat on Days <span className="text-destructive">*</span>
              </Label>
              <div className="flex gap-1">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-7 text-xs px-2"
                  onClick={() => {
                    setSelectedDays(WEEKDAYS);
                    setDayError(null);
                  }}
                >
                  Weekdays
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-7 text-xs px-2"
                  onClick={() => {
                    setSelectedDays([...daysOfWeek]);
                    setDayError(null);
                  }}
                >
                  All days
                </Button>
              </div>
            </div>
            <div className="flex gap-2 flex-wrap">
              {daysOfWeek.map((day) => (
                <Button
                  key={day}
                  type="button"
                  variant={selectedDays.includes(day) ? "default" : "outline"}
                  onClick={() => handleDayToggle(day)}
                  className="px-3 py-1 text-xs"
                >
                  {day}
                </Button>
              ))}
            </div>
            {dayError && <p className="text-xs text-destructive mt-1">{dayError}</p>}
          </div>

          <div className="rounded-lg border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
            {preview}
          </div>
        </div>

        <DialogFooter>
          <Button
            type="button"
            className="bg-primary rounded-xl"
            onClick={handleSubmit}
            disabled={!isFormValid || isSubmitting}
          >
            {isSubmitting ? "Saving..." : "Schedule Orchestrator"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default SchedularDialog;
