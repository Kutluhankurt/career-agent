/**
 * Prepares a CV for one job posting, in the browser and offline: no program to install, nothing sent anywhere.
 * Started as part of Tracefolio (MIT, same author).
 */
import { createSkillMatcher, parsePosting, satisfiedBy, type ParsedPosting, type SkillMatcher } from "./match";
import { buildCareerModel } from "./model";
import { tailorModelForPosting } from "./order";
import { anotherJobQuestion, applyAnswer, postingQuestions, recordedQuestions, type AnswerValues, type Lang, type PostingQuestion } from "./questions";
import { renderResumeHtml } from "./resume-html";
import { selectEvents } from "./select";
import { BUILT_IN_SKILLS } from "./skills";
import type { CareerEvent, CareerRecord, Profile } from "./types";

const MAX_LINES_PER_JOB = 3;

export interface Prepared {
  questions: PostingQuestion[];
  resumeHtml: string;
  /** The posting's recognised skills, split by whether the record shows them. */
  matched: string[];
  missing: string[];
}

/** The stored record plus the recorded work the person has placed. Never written back: only `applyAnswer` changes the record. */
function withRecordedWork(record: CareerRecord, matcher: SkillMatcher, wanted: string[]): { profile: Profile; events: CareerEvent[] } {
  const profile = structuredClone(record.profile);
  const events = [...record.events];
  for (const { key, name, lines } of record.recorded) {
    const place = profile.recorded[key];
    if (!place || place === "hidden") continue;
    const id = `recorded:${key}`;
    profile.projects.push({ id, name, description: "", visibility: "private", featured: false, ...(place === "own" ? {} : { organization: place }) });
    // Everything under an employer is printed, so only the lines closest to the posting go there.
    const fits = (text: string) => wanted.filter((skill) => satisfiedBy(matcher, matcher.find(text), skill) !== null).length;
    const chosen = place === "own" ? lines : [...lines].sort((a, b) => fits(b.text) - fits(a.text)).slice(0, MAX_LINES_PER_JOB);
    for (const line of chosen)
      events.push({
        id: line.id, title: line.text.replace(/\.$/, ""), summary: "", skills: matcher.find(line.text), project: id, evidence: [],
        impact: { metric: null, verified: false }, status: "reviewed", source: "career-agent", createdAt: line.date,
      });
  }
  return { profile, events };
}

function context(record: CareerRecord, text = "") {
  const matcher = createSkillMatcher(BUILT_IN_SKILLS, [...selectEvents(record.events).flatMap((e) => e.skills), ...record.profile.skills]);
  const posting: ParsedPosting = parsePosting(text, matcher);
  const { profile, events } = withRecordedWork(record, matcher, posting.skills);
  return { matcher, posting, profile, events, have: selectEvents(events).flatMap((e) => e.skills) };
}

function coverage(skills: string[], have: string[], matcher: SkillMatcher) {
  const matched = skills.filter((skill) => satisfiedBy(matcher, have, skill) !== null);
  return { matched, missing: skills.filter((skill) => !matched.includes(skill)) };
}

/** The CV for a posting and what it still lacks. `answered` is the question just answered. */
export function prepare(record: CareerRecord, text: string, lang: Lang, answered = ""): Prepared {
  const { matcher, posting, profile, events, have } = context(record, text);
  const questions = [
    ...recordedQuestions(record, posting, matcher, lang),
    ...postingQuestions({ profile, have, posting, matcher }, lang),
  ];
  // Where recorded work was done can only be answered once the employers are known.
  questions.sort((a, b) => Number(b.id === "experience:new") - Number(a.id === "experience:new"));
  if (/^experience:(new|more)$/.test(answered)) questions.unshift(anotherJobQuestion(posting, lang));
  const model = tailorModelForPosting(buildCareerModel(profile, events), posting.rows.flatMap((row) => row.skills), matcher);
  return { questions, resumeHtml: renderResumeHtml(model), ...coverage(posting.skills, have, matcher) };
}

export const answer = (record: CareerRecord, id: string, values: AnswerValues) => applyAnswer(record.profile, id, values);

/** Postings best covered by the records first, each with what is there and what is not. */
export function rankPostings<T extends { text: string }>(record: CareerRecord, postings: T[]): (T & { matched: string[]; missing: string[] })[] {
  const { matcher, have } = context(record);
  const score = (p: { matched: string[]; missing: string[] }) => p.matched.length ** 2 / (p.matched.length + p.missing.length || 1);
  return postings
    .map((posting) => ({ ...posting, ...coverage(parsePosting(posting.text, matcher).skills, have, matcher) }))
    .sort((a, b) => score(b) - score(a));
}

export type { AnswerValues, CareerRecord, PostingQuestion };
export type { QuestionField } from "./questions";
