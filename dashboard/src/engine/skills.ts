import { POSTING_SKILLS } from "./match";

/** Skill names recognised in a posting, next to the ones in the person's own records. */
export const BUILT_IN_SKILLS: string[] = [
  "TypeScript", "JavaScript", "Python", "Go", "Rust", "Java", "Kotlin", "Scala", "Swift", "Objective-C", "C", "C++",
  "C#", "F#", "Ruby", "PHP", "Dart", "Lua", "Elixir", "Erlang", "Haskell", "Clojure", "R", "Julia", "Shell",
  "PowerShell", "SQL", "GraphQL", "Protocol Buffers", "HTML", "CSS", "Sass", "Less", "Vue", "Svelte", "Astro",
  "Terraform", "Nix", "Solidity", "Zig", "Docker", "GitHub Actions", "GitLab CI", "Jenkins", "Helm", "Kubernetes",
  "CMake", "Make", "Testing", "Vitest", "pytest", "Jest", "Playwright", "CI/CD", "AWS", "GCP", "Azure",
  "DigitalOcean", "Deployment", "Linux", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Claude API",
  "LLM integration", "Embeddings", "NLP", "OpenAI API", "RAG", "Machine Learning", "PyTorch", "Prompt engineering",
  "Claude Code", "FastAPI", "Node.js", "Express", "API design", "API integration", "Django", "Flask", "React",
  "Reliability", "Monitoring", "Logging", "Operations", "Observability", "SRE", "Security", "Authentication",
  "OAuth", "Encryption", "System design", "Architecture", "Distributed systems", "Concurrency", "SSH", "GitHub",
  ...POSTING_SKILLS,
];
