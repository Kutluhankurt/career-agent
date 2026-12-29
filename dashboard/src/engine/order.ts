import { ownedSkills, satisfyingNames, type SkillMatcher } from "./match";
import type { CareerModel, ContributionView } from "./model";

/**
 * Reorder a career model so work matching a job posting comes first. Nothing is
 * added, removed or rewritten; ties keep the existing order.
 */
export function orderModelForPosting(
  model: CareerModel,
  postingSkills: readonly string[],
  matcher: SkillMatcher,
): CareerModel {
  // Each name that satisfies something, mapped to the posting skills (by position) it satisfies.
  const satisfies = new Map<string, number[]>();
  postingSkills.forEach((skill, position) => {
    for (const name of satisfyingNames(matcher, skill)) {
      const positions = satisfies.get(name);
      if (positions) positions.push(position);
      else satisfies.set(name, [position]);
    }
  });
  const satisfied = (have: readonly string[]) =>
    new Set([...ownedSkills(matcher, have).keys()].flatMap((name) => satisfies.get(name) ?? []));
  const byScore = <T>(items: readonly T[], score: (item: T) => number): T[] =>
    items
      .map((item) => ({ item, score: score(item) }))
      .sort((a, b) => b.score - a.score)
      .map((scored) => scored.item);
  const contributions = (items: ContributionView[]) => byScore(items, (c) => satisfied(c.skills).size);
  const skills = (names: string[]) => byScore(names, (name) => Math.min(1, satisfied([name]).size));

  return {
    ...model,
    skills: skills(model.skills),
    projects: byScore(model.projects, (p) => new Set(p.contributions.flatMap((c) => [...satisfied(c.skills)])).size).map((p) => ({
      ...p,
      skills: skills(p.skills),
      contributions: contributions(p.contributions),
    })),
    otherContributions: contributions(model.otherContributions),
  };
}

const MAX_PROJECTS = 4;
/** Fewer matching projects than this are topped up with the strongest others, one record each. */
const MIN_PROJECTS = 3;
/** Records kept for the first, second, third... project. */
const RECORDS_PER_PROJECT = [3, 2, 2, 1];
const MAX_SKILLS = 12;
/** Skills the posting does not ask for but the shown work used. */
const MAX_SUPPORTING_SKILLS = 4;
const MAX_PROJECT_SKILLS = 6;
/** Two printed pages of the HTML resume, with a margin because line lengths are estimated. */
const MAX_LINES = 88;
const CHARS_PER_LINE = 88;

const wrapped = (text: string) => (text ? Math.ceil(text.length / CHARS_PER_LINE) : 0);

/** Rough number of printed lines of the resume. */
export function estimateLines(model: CareerModel): number {
  const records = (items: ContributionView[]) =>
    items.reduce((n, c) => n + wrapped(`${c.title} (Jan 2026)`) + wrapped(c.summary) + (c.impact ? 1 : 0), 0);
  let lines = 5 + wrapped(model.person.headline);
  if (model.person.summary) lines += 3 + wrapped(model.person.summary);
  if (model.skills.length) lines += 3 + wrapped(model.skills.join(", "));
  if (model.experience.length) lines += 3;
  for (const job of model.experience) lines += 3 + job.highlights.reduce((n, h) => n + wrapped(h), 0);
  if (model.projects.length) lines += 3;
  for (const p of model.projects) lines += 3 + wrapped(p.description) + records(p.contributions);
  if (model.otherContributions.length) lines += 3 + records(model.otherContributions);
  if (model.education.length) lines += 3 + 3 * model.education.length;
  if (model.languages.length) lines += 4;
  return lines;
}

/**
 * Cut a career model down to what a job posting asks for, about two pages.
 * Records are left out whole; their text is never rewritten.
 * `mentions` lists the posting's skills once per requirement line, so a skill asked for often counts more.
 */
export function tailorModelForPosting(
  model: CareerModel,
  mentions: readonly string[],
  matcher: SkillMatcher,
): CareerModel {
  if (mentions.length === 0) return model;
  const weights = new Map<string, number>();
  for (const skill of mentions) weights.set(skill, (weights.get(skill) ?? 0) + 1);
  const wanted = [...weights].map(([skill, weight]) => ({ names: satisfyingNames(matcher, skill), weight }));
  const relevance = (have: readonly string[]) => {
    const owned = ownedSkills(matcher, have);
    return wanted.reduce((n, w) => n + (w.names.some((name) => owned.has(name)) ? w.weight : 0), 0);
  };
  const best = (items: ContributionView[]) => {
    const scored = items.map((c) => ({ c, score: relevance(c.skills) })).sort((a, b) => b.score - a.score);
    const top = scored[0]?.score ?? 0;
    // Records far behind the best one of the same project only dilute it.
    return scored.filter(({ score }) => score > 0 && score * 2 >= top).map(({ c }) => c);
  };
  const matchedFirst = (names: string[], limit: number) =>
    names
      .map((name) => ({ name, score: relevance([name]) }))
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
      .map(({ name }) => name);

  const ranked = model.projects
    .map((project) => ({ project, score: relevance(project.contributions.flatMap((c) => c.skills)) }))
    .sort((a, b) => b.score - a.score);
  const matching = ranked.filter(({ score }) => score > 0).length;
  const projects = ranked
    .slice(0, Math.min(MAX_PROJECTS, Math.max(MIN_PROJECTS, matching)))
    .map(({ project, score }, i) => ({
      ...project,
      contributions: score > 0 ? best(project.contributions).slice(0, RECORDS_PER_PROJECT[i]) : project.contributions.slice(0, 1),
    }));
  const tailored: CareerModel = { ...model, projects, otherContributions: best(model.otherContributions).slice(0, 2) };

  const finish = (): CareerModel => {
    const shown = [...tailored.projects.flatMap((p) => p.contributions), ...tailored.otherContributions].flatMap((c) => c.skills);
    const asked = matchedFirst(model.skills.filter((name) => relevance([name]) > 0), MAX_SKILLS);
    // The most relevant project comes first, so its other skills are the best supporting ones.
    const supporting = [...new Set(shown)].filter((name) => model.skills.includes(name) && relevance([name]) === 0);
    return {
      ...tailored,
      skills: [...asked, ...supporting.slice(0, MAX_SUPPORTING_SKILLS)].slice(0, MAX_SKILLS),
      projects: tailored.projects.map((p) => {
        const own = new Set(p.contributions.flatMap((c) => c.skills));
        return { ...p, skills: matchedFirst(p.skills.filter((name) => own.has(name)), MAX_PROJECT_SKILLS) };
      }),
    };
  };
  let result = finish();
  while (estimateLines(result) > MAX_LINES) {
    const crowded = tailored.projects.filter((p) => p.contributions.length > 1).at(-1);
    if (tailored.otherContributions.length) tailored.otherContributions = tailored.otherContributions.slice(0, -1);
    else if (crowded) crowded.contributions = crowded.contributions.slice(0, -1);
    else if (tailored.projects.length > 1) tailored.projects = tailored.projects.slice(0, -1);
    else break;
    result = finish();
  }
  return result;
}
