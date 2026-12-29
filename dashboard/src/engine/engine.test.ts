import { describe, expect, it } from "vitest";
import { answer, prepare, rankPostings, type AnswerValues, type CareerRecord } from ".";
import type { CareerEvent } from "./types";

const POSTING = `Requirements
- 4+ years of experience shipping production systems
- Terraform in production
- Python or Rust
- Fluent in English
`;

const event = (id: string, title: string, skills: string[], project?: string, status: CareerEvent["status"] = "reviewed"): CareerEvent => ({
  id, title, skills, project, status, summary: "", evidence: [], impact: { metric: "9x faster", verified: false }, source: "manual", createdAt: "2026-01-01T00:00:00.000Z",
});
const record = (over: Partial<CareerRecord["profile"]> = {}, rest: Partial<CareerRecord> = {}): CareerRecord => ({
  profile: { person: { name: "Ada", headline: "Engineer", summary: "Ships.", links: [] }, skills: [], experience: [], education: [], languages: [], projects: [], recorded: {}, ...over },
  events: [event("evt_1", "Wrote a parser", ["Python"])],
  recorded: [],
  ...rest,
});
/** What the hook does with an answer: apply it, store it, prepare again. */
function reply(r: CareerRecord, id: string, values: AnswerValues, posting = POSTING) {
  const change = answer(r, id, values);
  const next = { ...r, profile: change.profile, events: change.event ? [...r.events, change.event] : r.events };
  return { next, res: prepare(next, posting, "en", id) };
}
const ids = (res: { questions: { id: string }[] }) => res.questions.map((q) => q.id);

describe("CV for a posting", () => {
  it("quotes the posting line behind each gap and skips satisfied alternatives", () => {
    const res = prepare(record(), POSTING, "tr");
    expect(res.questions[0]).toMatchObject({ id: "experience:new", need: "4+ years of experience shipping production systems" });
    expect(res.questions.find((q) => q.id === "skill:Terraform")?.need).toBe("Terraform in production");
    expect(res.questions.find((q) => q.id === "languages")?.need).toBe("Fluent in English");
    expect(ids(res).some((id) => id.includes("Rust"))).toBe(false);
    expect([res.matched, res.missing]).toEqual([["Python"], ["Terraform", "Rust"]]);
  });

  it("saves a job, then asks for another and for the details left out", () => {
    const first = reply(record(), "experience:new", { organization: "Acme", role: "Engineer", start: "2025", current: true, highlights: "" });
    expect(ids(first.res)[0]).toBe("experience:more");
    expect(ids(first.res)).toContain("experience:0:highlights");
    const second = reply(first.next, "experience:0:highlights", { highlights: "- Shipped A\nShipped B" });
    expect(second.next.profile.experience).toEqual([{ organization: "Acme", role: "Engineer", start: "2025", end: null, highlights: ["Shipped A", "Shipped B"] }]);
    expect(ids(second.res).some((id) => id.startsWith("experience"))).toBe(false);
  });

  it("records a skill as reviewed, never verified, and only the skills that were asked", () => {
    const { next, res } = reply(record(), "skill:Terraform", { skills: ["Terraform", "Kafka"], title: "Provisioned servers", summary: "" });
    expect(next.events.at(-1)).toMatchObject({ skills: ["Terraform"], status: "reviewed", evidence: [] });
    expect(ids(res)).not.toContain("skill:Terraform");
    expect(res.resumeHtml).toContain("Provisioned servers");
    expect(() => answer(record(), "skill:Terraform", { skills: [], title: "x" })).toThrow("at least one skill");
  });

  it("never shows drafts or an unproven number", () => {
    const { resumeHtml } = prepare(record({}, { events: [event("evt_1", "Approved work", ["Python"]), event("evt_2", "Draft work", ["Python"], undefined, "draft")] }), POSTING, "en");
    expect(resumeHtml).toContain("Approved work");
    expect(resumeHtml).not.toContain("Draft work");
    expect(resumeHtml).not.toContain("9x faster");
  });

  it("escapes what people typed", () => {
    expect(prepare(record({}, { events: [event("evt_1", "<img src=x onerror=alert(1)>", ["Python"])] }), POSTING, "en").resumeHtml).not.toContain("<img");
  });

  it("ranks postings by how much the record covers", () => {
    const ranked = rankPostings(record(), [{ text: "- Kubernetes" }, { text: "- Python" }]);
    expect(ranked.map((r) => [r.matched, r.missing])).toEqual([[["Python"], []], [[], ["Kubernetes"]]]);
  });
});

describe("work Career Agent recorded", () => {
  const lines = ["Automated tests in Python.", "Read logs.", "Wrote Terraform modules.", "Met customers.", "Drew plans."].map((text, i) => ({ id: `evt_r${i}`, text, date: "2026-05-01" }));
  const job = { organization: "Acme", role: "Engineer", start: "2025", end: null, highlights: ["Shipped A"] };
  const base = record({ experience: [job] }, { events: [], recorded: [{ key: "Rig", name: "Test rig", lines }, { key: "x", name: "Garden", lines: [{ id: "evt_g", text: "Planted trees.", date: "2026-05-01" }] }] });

  it("stays off the CV until the person says where it was done, and asks only when it fits", () => {
    const res = prepare(base, POSTING, "en");
    expect(ids(res).filter((id) => id.startsWith("recorded"))).toEqual(["recorded:Rig"]);
    expect(res.questions[0]?.fields[0]).toMatchObject({ values: ["Acme", "own", "hidden"] });
    expect(res.resumeHtml).not.toContain("Automated tests");
  });

  it("goes under the employer, only the three closest lines, and is not stored as a project", () => {
    const { next, res } = reply(base, "recorded:Rig", { place: "Acme" });
    expect(next.profile.projects).toEqual([]);
    expect(res.resumeHtml).toMatch(/Engineer, Acme[\s\S]*Shipped A[\s\S]*Automated tests in Python/);
    expect(res.resumeHtml).toContain("Wrote Terraform modules");
    expect(res.resumeHtml).not.toContain("Met customers");
    expect(ids(res)).not.toContain("skill:Terraform");
  });

  it("is not asked about when the record already has that project", () => {
    const known = { id: "rig", name: "Rig", description: "", visibility: "private" as const, featured: false };
    expect(ids(prepare({ ...base, profile: { ...base.profile, projects: [known] } }, POSTING, "en"))).not.toContain("recorded:Rig");
  });

  it("goes under projects, or nowhere", () => {
    expect(reply(base, "recorded:Rig", { place: "own" }).res.resumeHtml).toContain("<h3>Test rig</h3>");
    const { res } = reply(base, "recorded:Rig", { place: "hidden" });
    expect(res.resumeHtml).not.toContain("Test rig");
    expect(ids(res)).not.toContain("recorded:Rig");
  });
});
