/** Offline, deterministic matching of skill names in job posting text. */

export const SKILL_ALIASES: Record<string, string> = {
  Golang: "Go",
  Postgres: "PostgreSQL",
  K8s: "Kubernetes",
  NodeJS: "Node.js",
  "Amazon Web Services": "AWS",
  "Google Cloud": "GCP",
  "AI agent": "LLM integration",
  "AI agents": "LLM integration",
  LLM: "LLM integration",
  LLMs: "LLM integration",
  "large language model": "LLM integration",
  "large language models": "LLM integration",
  "automated tests": "Testing",
  "automated testing": "Testing",
  "unit tests": "Testing",
  "embedded software": "Embedded systems",
};

/** Common posting terms no other table knows, so that they are reported instead of left to a manual check. */
export const POSTING_SKILLS: string[] = [
  "Embedded Linux", "Embedded systems", "Yocto", "Buildroot", "Linux kernel", "Firmware", "RTOS", "MQTT",
  "Kafka", "RabbitMQ", "SQS", "DynamoDB", "Elasticsearch", "gRPC", "Ruby on Rails", "Next.js", "Angular",
  "Spring Boot", "Ansible", "Computer vision", "TensorFlow", "OpenCV", "LangChain", "Pandas", "Spark", "Airflow",
];

/** Names covering so much that a record with the name does not prove a more specific requirement. */
const BROAD_SKILLS = new Set([
  "linux", "llm integration", "testing", "security", "deployment", "operations", "reliability", "monitoring",
  "logging", "machine learning", "nlp", "architecture", "system design", "data analysis",
]);
/** Words that do not make a requirement more specific. */
const FILLER = new Set(
  ("a an the and or of in on with for to at least one two is are plus using use strong solid extensive deep good great " +
    "excellent proven basic working hands-on practical relevant professional production environment environments " +
    "experience experienced knowledge understanding familiarity familiar proficiency proficient fluency fluent skills skill " +
    "ability expertise background year years preferred required must have nice similar including e.g etc").split(" "),
);

/** A broad skill is also satisfied by these specific ones, never the other way round. */
export const SKILL_FAMILIES: Record<string, string[]> = {
  "CI/CD": ["GitHub Actions", "GitLab CI", "Jenkins"],
  SQL: ["PostgreSQL", "MySQL", "SQLite"],
  Linux: ["systemd"],
  Testing: ["Vitest", "pytest", "Jest", "Playwright"],
  "LLM integration": ["Claude API", "Multi-agent orchestration"],
};

/** Ordinary English words, so not recognised unless the user lists them. */
const EXCLUDED_BUILT_INS = new Set(["make", "less"]);
/** Names that are only skills when written exactly like this. */
const CASE_SENSITIVE = new Map(["Go", "R", "C", "Express"].map((name) => [name.toLowerCase(), name]));

export interface SkillMatcher {
  /** Canonical names in order of appearance, without repeats. */
  find(line: string): string[];
  /** True when `line` asks for more than the broad skill `name`, e.g. "Linux networking" for Linux. */
  isNarrower(line: string, name: string): boolean;
  /** Alias, then vocabulary casing; unknown names are returned trimmed. */
  canonical(name: string): string;
}

interface Term {
  name: string;
  firstWord: string;
  pattern: RegExp;
}

function termPattern(term: string): RegExp {
  const exact = CASE_SENSITIVE.get(term.toLowerCase());
  const body = (exact ?? term)
    .split(/\s+/)
    .map((word) => word.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&"))
    .join("\\s+");
  const edge = exact ? "[\\p{L}\\p{N}+#&\\-]" : "[\\p{L}\\p{N}+#]";
  return new RegExp(`(?<!${edge})${body}(?!${edge})`, exact ? "gu" : "giu");
}

export function createSkillMatcher(builtIn: Iterable<string>, own: Iterable<string> = []): SkillMatcher {
  const aliases = new Map(Object.entries(SKILL_ALIASES).map(([alias, name]) => [alias.toLowerCase(), name]));
  const vocabulary = new Map<string, string>();
  const add = (raw: string) => {
    const name = raw.normalize("NFC").trim();
    if (name && !vocabulary.has(name.toLowerCase())) vocabulary.set(name.toLowerCase(), name);
  };
  for (const name of builtIn) if (!EXCLUDED_BUILT_INS.has(name.trim().toLowerCase())) add(name);
  for (const name of own) add(name);

  const canonical = (name: string): string => {
    const trimmed = name.normalize("NFC").trim();
    const resolved = aliases.get(trimmed.toLowerCase()) ?? trimmed;
    return vocabulary.get(resolved.toLowerCase()) ?? resolved;
  };

  const terms: Term[] = [...new Set([...vocabulary.values(), ...Object.keys(SKILL_ALIASES)])].map((term) => ({
    name: canonical(term),
    firstWord: term.split(/\s+/)[0]!.toLowerCase(),
    pattern: termPattern(term),
  }));

  const hitsIn = (line: string) => {
    const lowered = line.toLowerCase();
    const hits: Array<{ start: number; end: number; name: string }> = [];
    for (const term of terms) {
      // Cheap pre-check: running every pattern on every line is too slow for long postings.
      if (!lowered.includes(term.firstWord)) continue;
      for (const match of line.matchAll(term.pattern)) {
        hits.push({ start: match.index, end: match.index + match[0].length, name: term.name });
      }
    }
    // Longest name wins where two overlap.
    hits.sort((a, b) => b.end - b.start - (a.end - a.start) || a.start - b.start);
    const kept: typeof hits = [];
    for (const hit of hits) {
      if (kept.every((k) => hit.end <= k.start || hit.start >= k.end)) kept.push(hit);
    }
    return kept.sort((a, b) => a.start - b.start);
  };
  const find = (line: string): string[] => [...new Set(hitsIn(line).map((h) => h.name))];

  const isNarrower = (line: string, name: string): boolean => {
    if (!BROAD_SKILLS.has(name.toLowerCase())) return false;
    let rest = line;
    for (const { start, end } of hitsIn(line).reverse()) rest = `${rest.slice(0, start)} ${rest.slice(end)}`;
    const words = rest.toLowerCase().match(/[\p{L}][\p{L}\p{N}.'-]*/gu) ?? [];
    return words.some((word) => !FILLER.has(word.replace(/[.'-]+$/, "")));
  };

  return { find, isNarrower, canonical };
}

/** Lowercased names that satisfy `wanted`, best first: `wanted` itself, then its family members. */
export function satisfyingNames(matcher: SkillMatcher, wanted: string): string[] {
  const target = matcher.canonical(wanted).toLowerCase();
  const family = Object.entries(SKILL_FAMILIES).find(([name]) => name.toLowerCase() === target)?.[1] ?? [];
  return [target, ...family.map((name) => name.toLowerCase())];
}

/** Lowercased canonical name to canonical name, for looking up what `have` holds. */
export function ownedSkills(matcher: SkillMatcher, have: readonly string[]): Map<string, string> {
  return new Map(have.map((name) => matcher.canonical(name)).map((name) => [name.toLowerCase(), name]));
}

/** The name in `have` that satisfies `wanted`: `wanted` itself, else a family member, else null. */
export function satisfiedBy(matcher: SkillMatcher, have: readonly string[], wanted: string): string | null {
  const owned = ownedSkills(matcher, have);
  for (const candidate of satisfyingNames(matcher, wanted)) {
    const found = owned.get(candidate);
    if (found !== undefined) return found;
  }
  return null;
}

export interface PostingRow {
  text: string;
  /** Empty means the user has to check this line by hand. */
  skills: string[];
}

export interface ParsedPosting {
  rows: PostingRow[];
  /** Lines not treated as requirements. */
  ignored: string[];
  /** Distinct recognised skills over all rows. */
  skills: string[];
}

/** Sections about the company or its offer, not about the candidate. */
const COMPANY_SECTION =
  /\b(benefits|perks|what we offer|we offer|about us|about the company|who we are|our (?:products|values|mission|benefits)|compensation|salary|equal opportunity|privacy|additional information)\b/i;
const REQUIREMENT_WORDS =
  /\b(experience|proficien\w+|knowledge|familiar\w*|fluen\w+|expertise|required|requirements?|must|qualifications?|degree)\b/i;
const MAX_HEADING = 80;
/** A longer line without a bullet is prose, usually the company introducing itself. */
const MAX_PLAIN_REQUIREMENT = 120;

const BULLET = /^(?:[-*•·–]|\d+[.)])\s+/;

export function parsePosting(text: string, matcher: SkillMatcher): ParsedPosting {
  const lines = text
    .replace(/^\uFEFF/, "")
    .normalize("NFC")
    .split(/\r\n|\r|\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const bullet = BULLET.test(line);
      const content = bullet ? line.replace(BULLET, "") : line;
      return { bullet, text: content, skills: matcher.find(content) };
    });
  const hasBullets = lines.some((l) => l.bullet);
  const rows: PostingRow[] = [];
  const ignored: string[] = [];
  let companySection = false;
  for (const { bullet, text: content, skills } of lines) {
    const heading = !bullet && skills.length === 0 && (content.startsWith("#") || content.endsWith(":"));
    // Pasted postings often lose heading marks, so a short plain line without a full stop also starts a section.
    if (heading || (hasBullets && !bullet && content.length <= MAX_HEADING && !/[.!?]$/.test(content))) {
      companySection = COMPANY_SECTION.test(content);
    }
    if (heading) continue;
    const prose = !bullet && content.length > MAX_PLAIN_REQUIREMENT && !REQUIREMENT_WORDS.test(content);
    if (!hasBullets || (!companySection && (bullet || (skills.length && !prose)))) rows.push({ text: content, skills });
    else ignored.push(content);
  }
  return { rows, ignored, skills: [...new Set(rows.flatMap((r) => r.skills))] };
}
