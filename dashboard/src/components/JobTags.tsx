import type { JobPosting } from "../api/types";
import { useLang } from "../lib/locale";

type Words = Record<string, [tr: string, en: string]>;
const MODES: Words = { remote: ["Uzaktan", "Remote"], hybrid: ["Hibrit", "Hybrid"], onsite: ["Ofiste", "On-site"], not_remote: ["Uzaktan değil", "Not remote"] };
const TYPES: Words = {
  full_time: ["Tam zamanlı", "Full-time"], part_time: ["Yarı zamanlı", "Part-time"], contract: ["Sözleşmeli", "Contract"],
  freelance: ["Serbest", "Freelance"], internship: ["Staj", "Internship"], temporary: ["Geçici", "Temporary"],
};
const LEVELS: Words = {
  entry: ["Başlangıç seviyesi", "Entry level"], mid: ["Orta seviye", "Mid level"], senior: ["Kıdemli", "Senior"],
  manager: ["Yönetici", "Manager"], director: ["Direktör", "Director"], executive: ["Üst yönetim", "Executive"],
};
const PERIODS: Words = { year: ["yıl", "year"], month: ["ay", "month"], week: ["hafta", "week"], day: ["gün", "day"], hour: ["saat", "hour"] };

/** How the job is done, as far as the site says so. */
export function JobTags({ job }: { job: JobPosting }) {
  const { t, locale } = useLang();
  const word = (table: Words, key: string) => (table[key] ? t(...table[key]) : "");
  const pay = () => {
    if (!job.pay || typeof job.pay === "string") return job.pay ?? "";
    const money = new Intl.NumberFormat(locale, { style: "currency", currency: job.pay.currency, maximumFractionDigits: 0 });
    return `${job.pay.min === job.pay.max ? money.format(job.pay.min) : money.formatRange(job.pay.min, job.pay.max)} / ${word(PERIODS, job.pay.period)}`;
  };
  const rest = [...(job.types ?? []).map((x) => word(TYPES, x)), (job.levels ?? []).map((x) => word(LEVELS, x)).join(" / "), pay()].filter(Boolean);
  if (!job.mode && !rest.length) return null;
  return (
    <div className="tags job-tags">
      {job.mode && <span className={`tagc job-mode ${job.mode}`}>{word(MODES, job.mode)}</span>}
      {rest.map((x) => <span className="tagc" key={x}>{x}</span>)}
    </div>
  );
}
