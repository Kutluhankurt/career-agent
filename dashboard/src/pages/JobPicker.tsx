import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { errorMessage } from "../api/client";
import { useCareerRecord, useJobLink, useJobSearch, useProfile } from "../api/hooks";
import type { JobPosting } from "../api/types";
import { EmptyState, Page, Skeleton } from "../components/ui";
import { JobTags } from "../components/JobTags";
import { useToast } from "../components/Toast";
import { rankPostings } from "../engine";
import { bookmarklet, postingFromHash } from "../lib/bookmarklet";
import { parseDateKey } from "../lib/format";
import { countryName, countryOptions, searchLinks, useCountry, useLang } from "../lib/locale";

type RankedJob = JobPosting & { matched: string[]; missing: string[] };

// Kept while the dashboard is open, so coming back from a CV shows the same list.
let lastSearch = "";

function JobCard({ job, onPick, pending }: { job: RankedJob; onPick: () => void; pending: boolean }) {
  const { t, locale } = useLang();
  const posted = job.posted && parseDateKey(job.posted).toLocaleDateString(locale, { day: "numeric", month: "short" });
  const { matched, missing } = job;
  return (
    <article className="card job-card in">
      <div className="grow">
        <h3>{job.title}</h3>
        <p className="meta">{[job.company, job.location, posted].filter(Boolean).join(" · ")}</p>
        <JobTags job={job} />
        {matched.length > 0 && <p className="job-skillline"><b>{t("Sende var:", "You have:")}</b> {matched.slice(0, 6).join(", ")}</p>}
        {missing.length > 0 && <p className="job-skillline muted"><b>{t("Kaydında yok:", "Not in your records:")}</b> {missing.slice(0, 5).join(", ")}</p>}
      </div>
      <div className="job-side">
        <button className="pill primary" disabled={pending} onClick={onPick}>{t("CV oluştur", "Make CV")}</button>
        <a className="cal-link" href={job.url} target="_blank" rel="noopener">{job.source} ›</a>
      </div>
    </article>
  );
}

/** LinkedIn and Indeed cannot be read by programs, but the user can hand over the posting they have open. */
function OtherSites({ query }: { query: string }) {
  const button = useRef<HTMLAnchorElement>(null);
  const { show } = useToast();
  const { t } = useLang();
  const { country } = useCountry();
  const links = searchLinks(query, country);
  const notFound = t("Bu sayfada ilan metnini bulamadım. İlan metnini seçip düğmeye yeniden bas.", "No posting text was found on this page. Select the text and press the button again.");
  // React refuses javascript: links, so the bookmark's address is set by hand.
  useEffect(() => button.current?.setAttribute("href", bookmarklet(location.origin, notFound)), [notFound]);
  const copy = () =>
    navigator.clipboard.writeText(bookmarklet(location.origin, notFound)).then(
      () => show(t("Kopyalandı. Şimdi yer imine yapıştır.", "Copied. Now paste it into a bookmark.")),
      () => show(t("Kopyalanamadı. Düğmeyi yer imi çubuğuna sürükle.", "Could not copy. Drag the button to the bookmarks bar.")),
    );
  return (
    <section className="card in job-sites">
      <h3>{t("LinkedIn, Indeed ve diğer siteler", "LinkedIn, Indeed and other sites")}</h3>
      <ol>
        <li>
          {t("Bu düğmeyi tarayıcının yer imi çubuğuna sürükle (bir kere yeter):", "Drag this button to your bookmarks bar (only once):")}{" "}
          <a ref={button} className="pill primary job-mark" draggable onAuxClick={(e) => e.preventDefault()} onClick={(e) => { e.preventDefault(); show(t("Tıklama, yer imi çubuğuna sürükle", "Drag it to the bookmarks bar instead of clicking")); }}>{t("CV hazırla", "Prepare CV")}</a>
          <details>
            <summary>{t("Sürükleme olmadı mı? Elle ekle", "Dragging did not work? Add it by hand")}</summary>
            <ol type="a">
              <li><button type="button" className="pill" onClick={copy}>{t("Kodu kopyala", "Copy the code")}</button></li>
              <li>{t("Yer imi çubuğunda boş bir yere sağ tıkla, “Sayfa ekle”yi seç.", "Right-click an empty spot on the bookmarks bar and choose “Add page”.")}</li>
              <li>{t("Ad olarak “CV hazırla” yaz. URL kutusundakini sil, kopyaladığını yapıştır ve kaydet.", "Name it “Prepare CV”. Clear the URL box, paste what you copied and save.")}</li>
            </ol>
          </details>
        </li>
        <li>
          {t("İlanını bul:", "Find your posting:")}{" "}
          <a className="cal-link" href={links.linkedin} target="_blank" rel="noopener">{t("LinkedIn'de ara", "Search LinkedIn")} ›</a>{" "}
          <a className="cal-link" href={links.indeed} target="_blank" rel="noopener">{t("Indeed'de ara", "Search Indeed")} ›</a>
        </li>
        <li>{t("İlan açıkken yer imlerindeki “CV hazırla”ya bas. Buraya döner, CV'n hazırlanır.", "With the posting open, press the “Prepare CV” bookmark. It brings you back here with your CV.")}</li>
      </ol>
      <p className="meta">{t("Çubuk görünmüyorsa Ctrl+Shift+B (Mac: ⌘+Shift+B). Hesabına bağlanmaz, sadece açık olan ilanı okur.", "Bar hidden? Press Ctrl+Shift+B (Mac: ⌘+Shift+B). It does not connect to your account and reads only the open posting.")}</p>
    </section>
  );
}

/** Four ways in, easiest first: pick a suggestion, press the bookmark on a posting, paste a link, paste the text. */
export function JobPicker({ onPick, pending, error }: { onPick: (text: string, job: JobPosting | null) => void; pending: boolean; error: ReactNode }) {
  const profile = useProfile();
  const [typed, setTyped] = useState<string | null>(null);
  const [asked, setAsked] = useState(lastSearch);
  const [hereOnly, setHereOnly] = useState(true);
  const { t, lang } = useLang();
  const { country, setCountry } = useCountry();
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const link = useJobLink();
  const role = profile.data?.job_title ?? "";
  const query = asked || role;
  const search = useJobSearch(query, country);
  const record = useCareerRecord();
  const jobs = useMemo(
    () => (record.data ? rankPostings(record.data, (search.data?.jobs ?? []).filter((j) => !hereOnly || j.open_here)).slice(0, 60) : []),
    [record.data, search.data, hereOnly],
  );

  useEffect(() => {
    const handed = postingFromHash(location.hash);
    if (!handed) return;
    history.replaceState(history.state, "", location.pathname);
    onPick(handed.text, handed);
  }, [onPick]);

  const submit = (e: FormEvent) => { e.preventDefault(); lastSearch = (typed ?? query).trim(); setAsked(lastSearch); };
  const open = (e: FormEvent) => { e.preventDefault(); link.mutate(url, { onSuccess: (j) => onPick(j.text, j) }); };

  return (
    <Page title={t("İlana özel CV", "CV for a job")} lede={t("Bir ilan seç ya da linkini yapıştır. CV'ni o ilana göre hazırlayayım.", "Pick a posting or paste its link. Your CV is prepared for that job.")}>
      <form className="card in job-link" onSubmit={open}>
        <label htmlFor="job-url">{t("İlan linki", "Posting link")}</label>
        <div className="row-flex">
          <input id="job-url" className="field" type="url" required placeholder="https://…" value={url} onChange={(e) => setUrl(e.target.value)} />
          <button className="pill primary" disabled={pending || link.isPending}>{link.isPending ? t("Okuyorum…", "Reading…") : t("CV oluştur", "Make CV")}</button>
        </div>
        {link.error ? <p className="err" role="alert">{errorMessage(link.error)}</p> : null}
        <details open={link.isError || undefined}>
          <summary>{t("Linki yok, metni yapıştırayım", "No link, paste the text")}</summary>
          <textarea className="field" aria-label={t("İlan metni", "Posting text")} rows={8} value={text} onChange={(e) => setText(e.target.value)} />
          <button type="button" className="pill" disabled={pending || !text.trim()} onClick={() => onPick(text, null)}>{t("Bu metinle devam et", "Use this text")}</button>
        </details>
      </form>
      {error}
      <OtherSites query={query} />

      <h2 className="job-h2">{t("Sana uygun ilanlar", "Jobs that fit you")}</h2>
      <form className="row-flex job-search" onSubmit={submit} role="search">
        <input className="field" aria-label={t("Aradığın iş", "Job to search for")} placeholder="AI Engineer" value={typed ?? query} onChange={(e) => setTyped(e.target.value)} />
        <select className="field job-country" aria-label={t("Ülke", "Country")} value={country} onChange={(e) => setCountry(e.target.value)}>
          {countryOptions(lang).map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
        </select>
        <button className="pill" disabled={search.isFetching}>{t("Ara", "Search")}</button>
        <label className="job-check"><input type="checkbox" checked={hereOnly} onChange={(e) => setHereOnly(e.target.checked)} /> {t("Sadece bu ülkeden başvurulabilenler", "Only jobs open to this country")}</label>
      </form>
      <p className="meta">{t("Kayıtlarına en çok uyanlar üstte. İlan sitelerine sadece aradığın kelimeler ve ülke gider, CV'n gitmez.", "Best match with your records first. Only your search words and country go to the job sites, never your CV.")}</p>
      {(search.isLoading || record.isLoading) && <div className="job-list"><Skeleton w="100%" h={130} r={20} /><Skeleton w="100%" h={130} r={20} /></div>}
      {search.error || record.error ? <p className="err" role="alert">{errorMessage(search.error ?? record.error)}</p> : null}
      {search.data && search.data.failed.length > 0 && <p className="meta">{t("Şu an cevap vermeyen:", "Not answering right now:")} {search.data.failed.join(", ")}</p>}
      {search.data && record.data && jobs.length === 0 && <EmptyState title={t("Uygun ilan çıkmadı", "No matching jobs")}>{t(`Daha genel bir kelime dene (örneğin Python) ya da ${countryName(country, "tr")} filtresini kaldır.`, `Try a broader word (such as Python) or turn off the ${countryName(country, "en")} filter.`)}</EmptyState>}
      <div className="job-list">{jobs.map((j) => <JobCard key={j.id} job={j} pending={pending} onPick={() => onPick(j.text, j)} />)}</div>
    </Page>
  );
}
