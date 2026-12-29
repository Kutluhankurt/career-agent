import { displayableImpact, eventDate, rankSkills, selectEvents } from "./select";
import type { CareerEvent, Profile, Project } from "./types";

export interface ContributionView {
  id: string;
  title: string;
  summary: string;
  date: string;
  skills: string[];
  /** Only set when the user verified the metric. */
  impact: string | null;
  status: CareerEvent["status"];
}

export interface ProjectView {
  id: string;
  name: string;
  description: string;
  url?: string;
  repositoryUrl?: string;
  visibility: Project["visibility"];
  featured: boolean;
  story: NonNullable<Project["story"]>;
  skills: string[];
  contributions: ContributionView[];
}

export interface CareerModel {
  generatedAt: string;
  person: Profile["person"];
  skills: string[];
  experience: Profile["experience"];
  education: Profile["education"];
  languages: Profile["languages"];
  projects: ProjectView[];
  /** Approved contributions not attached to any project. */
  otherContributions: ContributionView[];
}

/**
 * Build the view model of the CV. This is the single
 * place that decides what is allowed to be shown.
 */
export function buildCareerModel(profile: Profile, events: CareerEvent[]): CareerModel {
  const selected = selectEvents(events);
  const projectsById = new Map(profile.projects.map((p) => [p.id, p]));
  const byProject = new Map<string, CareerEvent[]>();
  const loose: CareerEvent[] = [];
  for (const event of selected) {
    if (event.project && projectsById.has(event.project)) {
      byProject.set(event.project, [...(byProject.get(event.project) ?? []), event]);
    } else {
      loose.push(event);
    }
  }

  const projects: ProjectView[] = [];
  for (const project of profile.projects) {
    const projectEvents = byProject.get(project.id) ?? [];
    if (projectEvents.length === 0 && !project.featured) continue;
    const isPublic = project.visibility === "public";
    const repositoryUrl = isPublic && project.repository?.startsWith("http") ? project.repository : undefined;
    projects.push({
      id: project.id,
      name: project.name,
      description: project.description,
      url: project.url,
      repositoryUrl,
      visibility: project.visibility,
      featured: project.featured,
      story: project.story ?? {},
      skills: rankSkills({ ...profile, skills: [] }, projectEvents),
      contributions: projectEvents.map(toContribution),
    });
  }
  projects.sort(
    (a, b) =>
      Number(b.featured) - Number(a.featured) ||
      (b.contributions[0]?.date ?? "").localeCompare(a.contributions[0]?.date ?? "") ||
      a.name.localeCompare(b.name),
  );

  // On the resume, work done for an employer belongs under that job, not among personal projects.
  const employers = new Set(profile.experience.map((job) => job.organization));
  const atWork = new Map(
    profile.projects.flatMap((p) =>
      p.organization && employers.has(p.organization) ? [[p.id, p.organization] as const] : [],
    ),
  );

  return {
    generatedAt: new Date().toISOString(),
    person: profile.person,
    skills: rankSkills(profile, selected),
    experience: profile.experience.map((job) => ({
      ...job,
      highlights: [
        ...job.highlights,
        ...projects.filter((p) => atWork.get(p.id) === job.organization).flatMap((p) => p.contributions.map((c) => c.title)),
      ],
    })),
    education: profile.education,
    languages: profile.languages,
    projects: projects.filter((p) => !atWork.has(p.id)),
    otherContributions: loose.map(toContribution),
  };
}

function toContribution(event: CareerEvent): ContributionView {
  return {
    id: event.id,
    title: event.title,
    summary: event.summary,
    date: eventDate(event),
    skills: event.skills,
    impact: displayableImpact(event),
    status: event.status,
  };
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function formatMonth(value: string | null | undefined): string {
  if (!value) return "Present";
  const m = /^(\d{4})-(\d{2})/.exec(value);
  if (!m) return value;
  return `${MONTHS[Number(m[2]) - 1] ?? m[2]} ${m[1]}`;
}

export function formatRange(start?: string | null, end?: string | null): string {
  if (!start) return end ? formatMonth(end) : "";
  return `${formatMonth(start)} – ${formatMonth(end)}`;
}
