import { useSyncExternalStore } from "react";

export type Lang = "tr" | "en";

const COUNTRIES = "AE AL AM AR AT AU AZ BA BD BE BG BH BR CA CH CL CN CO CR CY CZ DE DK DZ EC EE EG ES FI FR GB GE GR HK HR HU ID IE IL IN IQ IS IT JO JP KE KR KW KZ LB LK LT LU LV MA MD ME MK MT MX MY NG NL NO NZ OM PA PE PH PK PL PT QA RO RS SA SE SG SI SK TH TN TR TW UA US UY UZ VN ZA".split(" ");
/** Countries with an Indeed site of their own; elsewhere the main one is used. */
const INDEED = new Set("AE AR AT AU BE BH BR CA CH CL CN CO CR CZ DE DK EC EG ES FI FR GR HK HU ID IE IL IN IT JP KR KW LU MA MX MY NG NL NO NZ OM PA PE PH PK PL PT QA RO SA SE SG TH TR TW UA UY VN ZA".split(" "));

const KEYS = { country: "career-country", lang: "career-job-lang" } as const;
const listeners = new Set<() => void>();
const read = (key: string) => { try { return localStorage.getItem(key); } catch { return null; } };
const memory: Partial<Record<keyof typeof KEYS, string>> = {};

export function guessCountry(languages: readonly string[], timeZone: string): string {
  if (timeZone === "Europe/Istanbul" || timeZone === "Asia/Istanbul") return "TR";
  const region = languages.map((l) => l.split("-").pop() ?? "").find((r) => COUNTRIES.includes(r));
  return region ?? "US";
}

const country = () => {
  const saved = memory.country ?? read(KEYS.country);
  return saved && COUNTRIES.includes(saved) ? saved : guessCountry(navigator.languages ?? [], Intl.DateTimeFormat().resolvedOptions().timeZone);
};
const lang = (): Lang => {
  const saved = memory.lang ?? read(KEYS.lang);
  if (saved === "tr" || saved === "en") return saved;
  return navigator.language?.startsWith("tr") || country() === "TR" ? "tr" : "en";
};

function save(key: keyof typeof KEYS, value: string) {
  memory[key] = value;
  try { localStorage.setItem(KEYS[key], value); } catch { /* kept for this visit only */ }
  listeners.forEach((l) => l());
}
const subscribe = (l: () => void) => { listeners.add(l); return () => void listeners.delete(l); };

export const currentLang = lang;
export function countryName(code: string, language: string): string {
  return new Intl.DisplayNames([language], { type: "region" }).of(code) ?? code;
}

/** `t` picks the text for the chosen language; `locale` is for dates. */
export function useLang() {
  const l = useSyncExternalStore(subscribe, lang);
  return { lang: l, locale: l === "tr" ? "tr-TR" : "en-GB", t: (tr: string, en: string) => (l === "tr" ? tr : en), setLang: (v: Lang) => save("lang", v) };
}

export function useCountry() {
  const code = useSyncExternalStore(subscribe, country);
  return { country: code, setCountry: (v: string) => save("country", v) };
}

export function countryOptions(language: Lang) {
  return COUNTRIES.map((code) => ({ code, name: countryName(code, language) })).sort((a, b) => a.name.localeCompare(b.name, language));
}

export function searchLinks(query: string, code: string) {
  const q = encodeURIComponent(query);
  const site = code === "GB" ? "uk" : INDEED.has(code) ? code.toLowerCase() : "www";
  return {
    linkedin: `https://www.linkedin.com/jobs/search/?keywords=${q}&location=${encodeURIComponent(countryName(code, "en"))}`,
    indeed: `https://${site}.indeed.com/jobs?q=${q}`,
  };
}
