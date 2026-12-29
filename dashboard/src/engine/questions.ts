import { newEventId, nowIso, type CareerEvent, type CareerRecord, type Profile } from "./types";
import { satisfiedBy, type ParsedPosting, type SkillMatcher } from "./match";

export type Lang = "tr" | "en";

export interface QuestionField {
  name: string;
  label: string;
  type: "text" | "textarea" | "date" | "checkbox" | "skills" | "choice";
  placeholder?: string;
  required?: boolean;
  options?: string[];
  /** What each option of a "choice" is saved as. */
  values?: string[];
}

/** One thing the resume lacks, asked in terms of what the posting wants. */
export interface PostingQuestion {
  id: string;
  /** The posting's own line, or "" when the posting does not say it but every application needs it. */
  need: string;
  title: string;
  /** The person's own lines the question is about. */
  details?: string[];
  fields: QuestionField[];
}

export type AnswerValues = Record<string, string | boolean | string[]>;

const MAX_SKILL_QUESTIONS = 5;
const TEXT = {
  tr: {
    email: "Sana hangi e-postadan ulaşsınlar?",
    emailLabel: "E-posta",
    headline: "Kendini tek satırda nasıl tanıtırsın?",
    headlineLabel: "Unvan",
    summary: "Seni 2-3 cümlede anlatan bir özet yazar mısın?",
    summaryLabel: "Özet",
    job: "Şu an veya en son nerede çalıştın?",
    more: "Başka bir işin veya stajın var mı?",
    organization: "Şirket",
    role: "Unvan",
    start: "Başlangıç",
    end: "Bitiş",
    current: "Hâlâ çalışıyorum",
    highlights: "Yaptığın işler (her satıra bir tane)",
    dates: (org: string) => `${org} işinde hangi tarihlerde çalıştın?`,
    did: (org: string) => `${org} işinde neler yaptın?`,
    education: "En son hangi okulu ve bölümü bitirdin?",
    institution: "Okul",
    degree: "Derece ve bölüm",
    graduation: "Mezuniyet",
    graduated: (degree: string) => `${degree}: ne zaman mezun oldun?`,
    location: "Hangi şehirde yaşıyorsun?",
    city: "Şehir, ülke",
    languages: "Hangi yabancı dili, hangi seviyede biliyorsun?",
    language: "Dil",
    level: "Seviye",
    skill: (names: string) => `Kayıtlarında ${names} yok. Bununla gerçekten bir iş yaptın mı?`,
    skillPick: "Hangisini kullandın?",
    work: "Ne yaptın? (tek satır)",
    detail: "Kısa açıklama",
    date: "2024-06 veya 2024",
    recorded: (name: string) => `“${name}” işini nerede yaptın?`,
    place: "Career Agent bunları kaydetti, sen onayladın. CV'de nereye yazılsın?",
    own: "Kendi projem",
    hidden: "CV'ye koyma",
  },
  en: {
    email: "Which email should they use to reach you?",
    emailLabel: "Email",
    headline: "How would you introduce yourself in one line?",
    headlineLabel: "Headline",
    summary: "Can you describe yourself in 2-3 sentences?",
    summaryLabel: "Summary",
    job: "Where do you work now, or where did you work last?",
    more: "Do you have another job or internship to add?",
    organization: "Company",
    role: "Role",
    start: "Start",
    end: "End",
    current: "I still work here",
    highlights: "What you did (one per line)",
    dates: (org: string) => `When did you work at ${org}?`,
    did: (org: string) => `What did you do at ${org}?`,
    education: "Which school and program did you finish last?",
    institution: "School",
    degree: "Degree and field",
    graduation: "Graduation",
    graduated: (degree: string) => `${degree}: when did you graduate?`,
    location: "Which city do you live in?",
    city: "City, country",
    languages: "Which foreign language do you speak, and how well?",
    language: "Language",
    level: "Level",
    skill: (names: string) => `Your records do not show ${names}. Have you really done work with it?`,
    skillPick: "Which did you use?",
    work: "What did you do? (one line)",
    detail: "Short description",
    date: "2024-06 or 2024",
    recorded: (name: string) => `Where did you do the work on “${name}”?`,
    place: "Career Agent recorded this and you confirmed it. Where does it go on the CV?",
    own: "My own project",
    hidden: "Keep it off the CV",
  },
};

const NEEDS = {
  experience: /\d+\s*\+?\s*(?:-\s*\d+\s*)?(?:years?|yıl)|\b(?:work|professional|industry) experience\b|iş deneyimi|tecrübe/i,
  education: /\b(?:degree|bachelor|master|bsc|diploma|graduate)\b|lisans|üniversite|mezun/i,
  location: /\b(?:remote|hybrid|on-?site|relocat\w*|based in|located in|time ?zone|office)\b|uzaktan|hibrit|ofis/i,
  languages: /\b(?:english|fluent in|language skills|(?:written|verbal)[\w\s]*communication)\b|ingilizce|yabancı dil/i,
};
/** The line names options, so having one of them is enough. */
const ALTERNATIVES = /\b(?:or|at least|one of|such as|similar)\b|veya|ya da|en az|gibi/i;

function jobQuestion(id: string, title: string, need: string, lang: Lang): PostingQuestion {
  const t = TEXT[lang];
  return {
    id,
    need,
    title,
    fields: [
      { name: "organization", label: t.organization, type: "text", required: true },
      { name: "role", label: t.role, type: "text", placeholder: "AI Engineer", required: true },
      { name: "start", label: t.start, type: "date", placeholder: t.date, required: true },
      { name: "end", label: t.end, type: "date", placeholder: t.date },
      { name: "current", label: t.current, type: "checkbox" },
      { name: "highlights", label: t.highlights, type: "textarea" },
    ],
  };
}

const lineFinder = (posting: ParsedPosting) => {
  const lines = [...posting.rows.map((r) => r.text), ...posting.ignored];
  return (pattern: RegExp) => lines.find((line) => pattern.test(line)) ?? "";
};

/** Asked right after a job was added, until the user says there is no other. */
export function anotherJobQuestion(posting: ParsedPosting, lang: Lang): PostingQuestion {
  return jobQuestion("experience:more", TEXT[lang].more, lineFinder(posting)(NEEDS.experience), lang);
}

/** What the resume still lacks for this posting, most important first. `have` holds the skills of approved records. */
export function postingQuestions(
  input: { profile: Profile; have: readonly string[]; posting: ParsedPosting; matcher: SkillMatcher },
  lang: Lang,
): PostingQuestion[] {
  const { profile, have, posting, matcher } = input;
  const t = TEXT[lang];
  const need = lineFinder(posting);
  const out: PostingQuestion[] = [];
  const work = need(NEEDS.experience);
  if (!profile.experience.length) out.push(jobQuestion("experience:new", t.job, work, lang));
  profile.experience.forEach((job, i) => {
    const required = true;
    if (!job.start) {
      out.push({
        id: `experience:${i}:dates`,
        need: work,
        title: t.dates(job.organization),
        fields: [
          { name: "start", label: t.start, type: "date", placeholder: t.date, required },
          { name: "end", label: t.end, type: "date", placeholder: t.date },
          { name: "current", label: t.current, type: "checkbox" },
        ],
      });
    }
    const hasWork = job.highlights.length || profile.projects.some((p) => p.organization === job.organization);
    if (!hasWork) {
      out.push({
        id: `experience:${i}:highlights`,
        need: work,
        title: t.did(job.organization),
        fields: [{ name: "highlights", label: t.highlights, type: "textarea", required }],
      });
    }
  });

  const asked = new Set<string>();
  let skillQuestions = 0;
  for (const row of posting.rows) {
    if (skillQuestions >= MAX_SKILL_QUESTIONS) break;
    const missing = row.skills.filter((skill) => satisfiedBy(matcher, have, skill) === null);
    if (missing.length < row.skills.length && ALTERNATIVES.test(row.text)) continue;
    const fresh = missing.filter((skill) => !asked.has(skill));
    if (!fresh.length) continue;
    fresh.forEach((skill) => asked.add(skill));
    skillQuestions++;
    out.push({
      id: `skill:${fresh.join("|")}`,
      need: row.text,
      title: t.skill(fresh.join(", ")),
      fields: [
        { name: "skills", label: t.skillPick, type: "skills", options: fresh, required: true },
        { name: "title", label: t.work, type: "text", placeholder: `Deployed a service with ${fresh[0]}`, required: true },
        { name: "summary", label: t.detail, type: "textarea" },
      ],
    });
  }

  const study = need(NEEDS.education);
  if (!profile.education.length) {
    out.push({
      id: "education:new",
      need: study,
      title: t.education,
      fields: [
        { name: "institution", label: t.institution, type: "text", required: true },
        { name: "degree", label: t.degree, type: "text", placeholder: "Bachelor's degree, Computer Engineering", required: true },
        { name: "end", label: t.graduation, type: "date", placeholder: t.date },
      ],
    });
  }
  profile.education.forEach((school, i) => {
    if (school.end || school.start) return;
    out.push({
      id: `education:${i}:dates`,
      need: study,
      title: t.graduated(school.degree),
      fields: [{ name: "end", label: t.graduation, type: "date", placeholder: t.date, required: true }],
    });
  });
  if (!profile.languages.length) {
    out.push({
      id: "languages",
      need: need(NEEDS.languages),
      title: t.languages,
      fields: [
        { name: "name", label: t.language, type: "text", placeholder: "English", required: true },
        { name: "level", label: t.level, type: "text", placeholder: "B2", required: true },
      ],
    });
  }
  const person = (id: "location" | "email" | "headline" | "summary", label: string, type: "text" | "textarea", line = "", placeholder?: string) => {
    if (!profile.person[id]) out.push({ id, need: line, title: t[id], fields: [{ name: "value", label, type, placeholder, required: true }] });
  };
  person("location", t.city, "text", need(NEEDS.location), "Istanbul, Türkiye");
  person("email", t.emailLabel, "text");
  person("headline", t.headlineLabel, "text", "", "AI / Software Engineer");
  person("summary", t.summaryLabel, "textarea");
  return out;
}

const MAX_RECORDED_QUESTIONS = 2;

/** Recorded work that fits the posting is used only after the person says where it was done. */
export function recordedQuestions(record: CareerRecord, posting: ParsedPosting, matcher: SkillMatcher, lang: Lang): PostingQuestion[] {
  const t = TEXT[lang];
  const employers = [...new Set(record.profile.experience.map((job) => job.organization))];
  // Work on a project the record already describes would only be told twice.
  const plain = (name: string) => name.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  const known = new Set(record.profile.projects.flatMap((p) => [plain(p.id), plain(p.name)]));
  const out: PostingQuestion[] = [];
  for (const project of record.recorded) {
    if (out.length >= MAX_RECORDED_QUESTIONS) break;
    if (record.profile.recorded[project.key] || known.has(plain(project.key)) || known.has(plain(project.name))) continue;
    const skills = project.lines.flatMap((line) => matcher.find(line.text));
    const row = posting.rows.find((r) => r.skills.some((skill) => satisfiedBy(matcher, skills, skill) !== null));
    if (!row) continue;
    out.push({
      id: `recorded:${project.key}`,
      need: row.text,
      title: t.recorded(project.name),
      details: project.lines.slice(0, 4).map((line) => line.text),
      fields: [{ name: "place", label: t.place, type: "choice", required: true, options: [...employers, t.own, t.hidden], values: [...employers, "own", "hidden"] }],
    });
  }
  return out;
}

const text = (values: AnswerValues, name: string) => {
  const value = values[name];
  return typeof value === "string" ? value.trim() : "";
};
const lines = (value: string) => value.split("\n").map((l) => l.replace(/^\s*[-*•]\s*/, "").trim()).filter(Boolean);

/** Apply one answer. Returns the changed profile, or a new record for a skill; the server checks it on write. */
export function applyAnswer(profile: Profile, id: string, values: AnswerValues): { profile: Profile; event?: CareerEvent } {
  const next = structuredClone(profile);
  const [kind, index, part] = id.split(":");
  const start = text(values, "start") || undefined;
  const end = values.current === true ? null : text(values, "end") || undefined;
  if (kind === "experience" && (index === "new" || index === "more")) {
    next.experience.push({
      organization: text(values, "organization"),
      role: text(values, "role"),
      start,
      end,
      highlights: lines(text(values, "highlights")),
    });
  } else if (kind === "experience" && next.experience[Number(index)]) {
    const job = next.experience[Number(index)]!;
    if (part === "dates") Object.assign(job, { start, end });
    else job.highlights = lines(text(values, "highlights"));
  } else if (kind === "education" && index === "new") {
    next.education.push({ institution: text(values, "institution"), degree: text(values, "degree"), end });
  } else if (kind === "education" && next.education[Number(index)]) {
    next.education[Number(index)]!.end = end;
  } else if (kind === "recorded") {
    next.recorded[id.slice("recorded:".length)] = text(values, "place");
  } else if (kind === "languages") {
    next.languages.push({ name: text(values, "name"), level: text(values, "level") });
  } else if (id === "location" || id === "email" || id === "headline" || id === "summary") {
    next.person[id] = text(values, "value");
  } else if (kind === "skill") {
    const offered = id.slice("skill:".length).split("|");
    const skills = Array.isArray(values.skills) ? values.skills.filter((s) => offered.includes(s)) : [];
    if (!skills.length) throw new Error("pick at least one skill");
    return {
      profile: next,
      event: {
        id: newEventId(),
        type: "project_contribution",
        title: text(values, "title"),
        summary: text(values, "summary"),
        skills,
        // The user typed and saved it, so it is approved, but nothing proves it: never `verified`.
        status: "reviewed",
        source: "manual",
        evidence: [],
        impact: { metric: null, verified: false },
        createdAt: nowIso(),
      },
    };
  } else {
    throw new Error(`unknown question ${id}`);
  }
  return { profile: next };
}
