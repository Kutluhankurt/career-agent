import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useCalendar } from "../api/hooks";
import type { CalendarDay } from "../api/types";
import { Dot, EmptyState, ErrorNote, Page, Skeleton } from "../components/ui";
import { calendarStats, heatLevel } from "../lib/calendar";
import { parseDateKey, projectColor } from "../lib/format";
import { useLang } from "../lib/locale";

const dateIn = (locale: string, key: string, options: Intl.DateTimeFormatOptions) => parseDateKey(key).toLocaleDateString(locale, options);

function useWords() {
  const { t, locale } = useLang();
  return {
    t, locale,
    longDate: (key: string) => dateIn(locale, key, { day: "numeric", month: "long", year: "numeric", weekday: "long" }),
    shortDate: (key: string) => dateIn(locale, key, { day: "numeric", month: "short" }),
    duration: (seconds: number) => {
      const m = Math.round(seconds / 60);
      const [h, min] = [t("sa", "h"), t("dk", "min")];
      return m < 60 ? `${m} ${min}` : m % 60 ? `${Math.floor(m / 60)} ${h} ${m % 60} ${min}` : `${m / 60} ${h}`;
    },
  };
}

function DayCard({ day }: { day: CalendarDay }) {
  const { t, longDate, duration } = useWords();
  return (
    <section className="card in" aria-live="polite">
      <div className="cal-head">
        <h3>{longDate(day.date)}</h3>
        {day.source === "career" && day.session_count > 0 && <Link className="cal-link" to={`/timeline?date=${day.date}`}>{t("Günün akışı", "See the day")} ›</Link>}
      </div>
      <p className="meta">{day.active_seconds ? `${duration(day.active_seconds)} ${t("çalışma", "of work")}` : t("Bu gün için kayıt yok.", "Nothing recorded on this day.")}</p>
      {day.projects.map((p, i) => (
        <div className="cal-row" key={p.id ?? p.name ?? i}>
          <span><Dot color={projectColor(p.color)} /> {p.name ?? t("Projesiz", "No project")}</span>
          <span className="num muted">{duration(p.active_seconds)}</span>
        </div>
      ))}
    </section>
  );
}

export default function Calendar() {
  const { t, locale, longDate, shortDate, duration } = useWords();
  const { data, error, refetch } = useCalendar();
  const [picked, setPicked] = useState<string | null>(null);
  const stats = useMemo(() => (data ? calendarStats(data.days, data.end) : null), [data]);
  if (error) return <ErrorNote error={error} onRetry={() => void refetch()} />;
  if (!data || !stats) return <Page title={t("Takvim", "Calendar")}><Skeleton w="100%" h={260} r={20} /></Page>;
  const selected = data.days.find((d) => d.date === (picked ?? data.end));
  const months = data.days.filter((_, i) => i % 7 === 0).map((d, i, weeks) => {
    const month = d.date.slice(0, 7);
    return i > 0 && weeks[i - 1]?.date.slice(0, 7) === month ? "" : dateIn(locale, d.date, { month: "short" });
  });
  return (
    <Page title={t("Takvim", "Calendar")} lede={t("Son altı ayda ne zaman, neye çalıştın.", "When you worked in the last six months, and on what.")}>
      <div className="cal-kpis in">
        {[
          [stats.active30, t("Son 30 günde aktif gün", "Active days, last 30")],
          [stats.active90, t("Son 90 günde aktif gün", "Active days, last 90")],
          [`${stats.streak} ${t("gün", "days")}`, t("En uzun seri", "Longest streak")],
          [duration(stats.weekSeconds), t("Bu hafta", "This week")],
        ].map(([value, label]) => (
          <div className="card" key={label}><b className="num">{value}</b><span className="meta">{label}</span></div>
        ))}
      </div>
      <section className="card in">
        <div className="heat-scroll">
          <div className="heat-months" aria-hidden><i />{months.map((m, i) => <span key={i}>{m}</span>)}</div>
          <div className="heat-row">
            <div className="heat-days" aria-hidden>{data.days.slice(0, 7).map((d, i) => <span key={d.date}>{i % 2 === 0 && i < 5 ? dateIn(locale, d.date, { weekday: "short" }) : ""}</span>)}</div>
            <div className="heat">
              {data.days.map((d) => (
                <button key={d.date} className={`hc l${heatLevel(d.active_seconds)}`} aria-pressed={d.date === selected?.date} title={`${shortDate(d.date)}: ${duration(d.active_seconds)}`} aria-label={`${longDate(d.date)}, ${duration(d.active_seconds)}`} onClick={() => setPicked(d.date)} />
              ))}
            </div>
          </div>
        </div>
        <div className="heat-legend meta">{t("Az", "Less")} {[0, 1, 2, 3, 4].map((l) => <i key={l} className={`hc l${l}`} />)} {t("Çok", "More")}</div>
      </section>
      {selected && <DayCard day={selected} />}
      {stats.projects.length > 0 ? (
        <section className="card in">
          <h3>{t("Projelere göre", "By project")}</h3>
          <div className="cal-table">
            <table>
              <thead><tr><th>{t("Proje", "Project")}</th><th>{t("Gün", "Days")}</th><th>{t("Süre", "Time")}</th><th>{t("Son çalışma", "Last worked")}</th></tr></thead>
              <tbody>
                {stats.projects.map((p) => (
                  <tr key={p.name ?? ""}>
                    <td><Dot color={projectColor(p.color)} /> {p.name ?? t("Projesiz", "No project")}</td>
                    <td className="num">{p.days}</td><td className="num">{duration(p.seconds)}</td><td className="num">{shortDate(p.last)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : <EmptyState title={t("Henüz kayıt yok", "Nothing recorded yet")}>{t("Çalıştıkça burası dolar.", "This fills up as you work.")}</EmptyState>}
    </Page>
  );
}
