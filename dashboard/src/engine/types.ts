/** The CV record, stored by Career Agent as JSON and checked by the server when it is written. */
export type Status = "draft" | "reviewed" | "verified" | "published" | "rejected";

export type Evidence =
  | { type: "git_commit"; repository: string; commit: string; date?: string; subject?: string }
  | { type: "url"; url: string; label?: string }
  | { type: "file"; path: string; label?: string }
  | { type: "note"; text: string };

export interface CareerEvent {
  id: string;
  type?: string;
  title: string;
  summary: string;
  skills: string[];
  project?: string;
  evidence: Evidence[];
  impact: { metric: string | null; verified: boolean };
  status: Status;
  source: string;
  period?: { start: string; end: string };
  createdAt: string;
}

export interface Project {
  id: string;
  name: string;
  description: string;
  url?: string;
  repository?: string;
  visibility: "public" | "private";
  featured: boolean;
  /** Set when the work was done for an employer listed under experience; the CV then shows it there. */
  organization?: string;
  story?: Partial<Record<"problem" | "responsibility" | "approach" | "implementation" | "outcome", string>>;
}

export interface Profile {
  person: { name: string; headline: string; summary: string; location?: string; email?: string; links: { label: string; url: string }[] };
  skills: string[];
  experience: { organization: string; role: string; start?: string; end?: string | null; location?: string; highlights: string[] }[];
  education: { institution: string; degree: string; start?: string; end?: string | null }[];
  languages: { name: string; level: string }[];
  projects: Project[];
  /** Where the work of a recorded project was done: an employer, "own", or "hidden" to keep it off the CV. */
  recorded: Record<string, string>;
}

/** Confirmed lines from what Career Agent recorded itself. */
export interface RecordedProject {
  key: string;
  name: string;
  lines: { id: string; text: string; date: string }[];
}

export interface CareerRecord {
  profile: Profile;
  events: CareerEvent[];
  recorded: RecordedProject[];
}

export const nowIso = () => new Date().toISOString();
export const newEventId = () =>
  `evt_${Date.now().toString(36)}${[...crypto.getRandomValues(new Uint8Array(4))].map((b) => b.toString(16).padStart(2, "0")).join("")}`;
