import type { CalendarDay } from "../api/types";
import { addDays, parseDateKey } from "./format";

/** 0 none, 1 under 30 min, 2 under 90 min, 3 under 3 h, 4 more. */
export function heatLevel(seconds: number): number {
  const m = seconds / 60;
  return m <= 0 ? 0 : m < 30 ? 1 : m < 90 ? 2 : m < 180 ? 3 : 4;
}

export interface CalendarProject { name: string | null; color: number | null; days: number; seconds: number; last: string }

/** `days` are consecutive, oldest first, ending on `end`. */
export function calendarStats(days: CalendarDay[], end: string) {
  const active = days.filter((d) => d.active_seconds > 0);
  const since = (n: number) => active.filter((d) => d.date > addDays(end, -n)).length;
  let streak = 0;
  let run = 0;
  for (const d of days) {
    run = d.active_seconds > 0 ? run + 1 : 0;
    streak = Math.max(streak, run);
  }
  const monday = addDays(end, -((parseDateKey(end).getDay() + 6) % 7));
  const byName = new Map<string | null, CalendarProject>();
  for (const d of active) {
    for (const p of d.projects) {
      const row = byName.get(p.name) ?? { name: p.name, color: p.color, days: 0, seconds: 0, last: d.date };
      byName.set(p.name, { ...row, color: p.color ?? row.color, days: row.days + 1, seconds: row.seconds + p.active_seconds, last: d.date });
    }
  }
  return {
    active30: since(30),
    active90: since(90),
    streak,
    weekSeconds: active.filter((d) => d.date >= monday).reduce((n, d) => n + d.active_seconds, 0),
    projects: [...byName.values()].sort((a, b) => b.last.localeCompare(a.last) || b.seconds - a.seconds),
  };
}
