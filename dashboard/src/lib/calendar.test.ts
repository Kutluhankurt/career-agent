import { describe, expect, it } from "vitest";
import type { CalendarDay } from "../api/types";
import { calendarStats, heatLevel } from "./calendar";

const day = (date: string, seconds: number, name = "A"): CalendarDay => ({
  date, active_seconds: seconds, session_count: seconds ? 1 : 0, source: "career",
  projects: seconds ? [{ id: name, name, color: 1, active_seconds: seconds }] : [],
});

describe("calendar", () => {
  it("grades a day by time worked", () => {
    expect([0, 60, 3600, 7200, 14400].map(heatLevel)).toEqual([0, 1, 2, 3, 4]);
  });
  it("counts active days, the longest streak, this week and projects", () => {
    // 2026-10-14 is a Wednesday, so the week starts on the 12th.
    const s = calendarStats([day("2026-10-10", 60), day("2026-10-11", 60), day("2026-10-12", 60), day("2026-10-13", 0), day("2026-10-14", 120, "B")], "2026-10-14");
    expect(s).toMatchObject({ active30: 4, active90: 4, streak: 3, weekSeconds: 180 });
    expect(s.projects.map((p) => [p.name, p.days, p.seconds, p.last])).toEqual([["B", 1, 120, "2026-10-14"], ["A", 3, 180, "2026-10-12"]]);
  });
});
