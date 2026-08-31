import type { RecipeSchedule } from "../../../../../types/recipe";

/** Backend numeric indices (MO=1 … SU=0) and name tokens. */
const NUMERIC_DAY_MAP: Record<string, string> = {
  "0": "Sun",
  "1": "Mon",
  "2": "Tue",
  "3": "Wed",
  "4": "Thu",
  "5": "Fri",
  "6": "Sat",
};

const NAME_DAY_MAP: Record<string, string> = {
  sun: "Sun",
  mon: "Mon",
  tue: "Tue",
  wed: "Wed",
  thu: "Thu",
  fri: "Fri",
  sat: "Sat",
  mo: "Mon",
  tu: "Tue",
  we: "Wed",
  th: "Thu",
  fr: "Fri",
  sa: "Sat",
  su: "Sun",
};

const DAY_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export const SCHEDULE_TIMEZONE_LABEL = "IST";

export function parseDayTokens(dayOfWeek: string | null | undefined): string[] {
  if (!dayOfWeek?.trim()) return [];

  return dayOfWeek
    .split(",")
    .map((token) => token.trim().toLowerCase())
    .filter(Boolean)
    .map((token) => {
      if (NUMERIC_DAY_MAP[token]) return NUMERIC_DAY_MAP[token];
      if (NAME_DAY_MAP[token]) return NAME_DAY_MAP[token];
      const upper = token.slice(0, 3);
      return NAME_DAY_MAP[upper] ?? token.charAt(0).toUpperCase() + token.slice(1, 3);
    })
    .sort((a, b) => DAY_ORDER.indexOf(a) - DAY_ORDER.indexOf(b));
}

export function formatTime12h(hour: number, minute: number): string {
  const h = hour % 12 || 12;
  const m = String(minute).padStart(2, "0");
  const ampm = hour >= 12 ? "PM" : "AM";
  return `${h}:${m} ${ampm}`;
}

export function formatDaysLabel(days: string[]): string {
  if (days.length === 0) return "";
  if (days.length === 7) return "Every day";
  if (
    days.length === 5 &&
    ["Mon", "Tue", "Wed", "Thu", "Fri"].every((d) => days.includes(d))
  ) {
    return "Weekdays";
  }
  return days.join(", ");
}

export function formatScheduleLabel(sched: RecipeSchedule): string {
  const days = parseDayTokens(sched.day_of_week);
  const time = formatTime12h(sched.hour, sched.minute);
  const daysPart = formatDaysLabel(days);

  if (!daysPart) return `${time} (${SCHEDULE_TIMEZONE_LABEL})`;
  return `${daysPart} at ${time} (${SCHEDULE_TIMEZONE_LABEL})`;
}

export function formatScheduleSummary(schedules: RecipeSchedule[]): string {
  if (!schedules?.length) return "";

  if (schedules.length > 1) {
    const first = formatScheduleLabel(schedules[0]);
    return `${schedules.length} schedules · ${first}${schedules.length > 1 ? ", …" : ""}`;
  }

  return formatScheduleLabel(schedules[0]);
}

export function validateScheduleTime(time: string): { valid: boolean; hour?: number; minute?: number } {
  if (!time?.trim()) return { valid: false };

  const match = /^(\d{1,2}):(\d{2})$/.exec(time);
  if (!match) return { valid: false };

  const hour = parseInt(match[1], 10);
  const minute = parseInt(match[2], 10);

  if (Number.isNaN(hour) || Number.isNaN(minute)) return { valid: false };
  if (hour < 0 || hour > 23 || minute < 0 || minute > 59) return { valid: false };

  return { valid: true, hour, minute };
}

export function buildSchedulePreview(
  selectedDays: string[],
  selectedTime: string
): string {
  const timeCheck = validateScheduleTime(selectedTime);
  const dayLabels = selectedDays.map((d) => d); // Mon, Tue, …

  if (!timeCheck.valid || dayLabels.length === 0) {
    return "Select at least one day and a valid time.";
  }

  const daysPart = formatDaysLabel(dayLabels);
  const time = formatTime12h(timeCheck.hour!, timeCheck.minute!);
  return `Every ${daysPart} at ${time} ${SCHEDULE_TIMEZONE_LABEL}`;
}
