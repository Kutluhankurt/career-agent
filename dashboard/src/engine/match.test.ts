import { describe, expect, it } from "vitest";
import { createSkillMatcher, parsePosting, satisfiedBy } from "./match";
import { BUILT_IN_SKILLS } from "./skills";

const matcher = createSkillMatcher(BUILT_IN_SKILLS);
const parse = (text: string) => parsePosting(text, matcher);
const skillRows = (text: string) => parse(text).rows.flatMap((r) => r.skills);

const POSTING_A = `Requirements:
- Strong Python experience
- Kubernetes in production
- TypeScript
- Excellent communication skills
`;

describe("posting parser", () => {
  it("gives one row skill per recognised skill on a line, in order", () => {
    expect(parse("- Python, Docker and Kubernetes").rows).toEqual([
      { text: "Python, Docker and Kubernetes", skills: ["Python", "Docker", "Kubernetes"] },
    ]);
  });

  it("lists a non-bullet line without a skill as not treated as a requirement", () => {
    const posting = parse(`${POSTING_A}We are a friendly team.\n`);
    expect(posting.ignored).toEqual(["We are a friendly team."]);
    expect(posting.rows.map((r) => r.text)).not.toContain("We are a friendly team.");
    expect(posting.rows).toHaveLength(4);
  });

  it("treats every line as a row when there are no bullets", () => {
    expect(parse("Python\nGood attitude\n").rows).toEqual([
      { text: "Python", skills: ["Python"] },
      { text: "Good attitude", skills: [] },
    ]);
  });

  it("gives a line without a recognised skill no skill", () => {
    expect(parse("- Excellent communication skills").rows).toEqual([{ text: "Excellent communication skills", skills: [] }]);
  });

  it("does not read Go, R or Java out of ordinary words", () => {
    expect(skillRows("- You go the extra mile in R&D and love JavaScript")).toEqual(["JavaScript"]);
    expect(skillRows("- Go-to-market, SQL-free NoSQL")).toEqual(["SQL"]);
  });

  it("handles bullet markers, headings, BOM, CRLF and decomposed letters", () => {
    const posting = parse("\uFEFF# About\r\nRequirements:\r\n1) Go\r\n• C++ and C#\r\nPython stack:\r\n" + "- Go\u0308zlem\r\n");
    expect(posting.rows).toEqual([
      { text: "Go", skills: ["Go"] },
      { text: "C++ and C#", skills: ["C++", "C#"] },
      { text: "Python stack:", skills: ["Python"] },
      { text: "G\u00F6zlem", skills: [] },
    ]);
    expect(posting.ignored).toEqual([]);
    expect(posting.skills).toEqual(["Go", "C++", "C#", "Python"]);
  });

  it("prefers the longest name, counts repeats once and maps aliases", () => {
    const own = createSkillMatcher(BUILT_IN_SKILLS, ["Embedded Linux"]); // as on a demo record
    expect(own.find("Embedded Linux, GitHub  Actions, python and Python")).toEqual(["Embedded Linux", "GitHub Actions", "Python"]);
    expect(skillRows("- Golang, Postgres, K8s, NodeJS, Amazon Web Services, Google Cloud")).toEqual([
      "Go", "PostgreSQL", "Kubernetes", "Node.js", "AWS", "GCP",
    ]);
  });

  it("recognises the user's own skill names", () => {
    expect(createSkillMatcher(BUILT_IN_SKILLS, ["Paramiko", "  "]).find("We use paramiko.")).toEqual(["Paramiko"]);
  });

  it("families work one way only", () => {
    expect(satisfiedBy(matcher, ["GitHub Actions"], "CI/CD")).toBe("GitHub Actions");
    expect(satisfiedBy(matcher, ["CI/CD"], "GitHub Actions")).toBeNull();
  });
});

describe("found with real postings", () => {
  it("does not let a general record prove a more specific requirement", () => {
    for (const line of ["Linux networking", "Experience evaluating LLM systems"]) {
      const [skill] = matcher.find(line);
      expect(matcher.isNarrower(line, skill!), line).toBe(true);
    }
    expect(matcher.isNarrower("Strong Linux experience", "Linux")).toBe(false);
    expect(matcher.isNarrower("5+ years of experience with Linux and Docker", "Linux")).toBe(false);
    expect(matcher.isNarrower("Python services for payments", "Python")).toBe(false);
  });

  it("keeps embedded Linux apart from Linux", () => {
    expect(skillRows("- Solid embedded Linux experience (Yocto, Buildroot...)")).toEqual(["Embedded Linux", "Yocto", "Buildroot"]);
  });

  it("lists company prose and benefits as not treated as requirements", () => {
    const intro = "Acme builds an AI-powered platform for software development, security and operations, and our mission is to help everyone contribute to it.";
    const posting = parse(`${intro}\nWhat you'll do\n- Write Python\nBenefits\n- Security training budget\nRequirements\n- Docker\n`);
    expect(posting.rows.map((r) => r.text)).toEqual(["Write Python", "Docker"]);
    expect(posting.ignored).toEqual([intro, "What you'll do", "Benefits", "Security training budget", "Requirements"]);
  });
});

describe("vocabulary", () => {
  const excluded = ["Make", "Less"];

  it("recognises every built-in skill name", () => {
    for (const name of BUILT_IN_SKILLS) {
      if (!excluded.includes(name)) expect(matcher.find(name), name).toEqual([name]);
    }
    for (const name of excluded) expect(matcher.find(name), name).toEqual([]);
  });
});
