import { useRef, useState, type FormEvent } from "react";
import { errorMessage } from "../api/client";
import { useJob } from "../api/hooks";
import type { JobPosting } from "../api/types";
import type { AnswerValues, PostingQuestion, Prepared, QuestionField } from "../engine";
import { JobTags } from "../components/JobTags";
import { Page } from "../components/ui";
import { useLang } from "../lib/locale";
import { JobPicker } from "./JobPicker";

interface Progress { posting: string; job: JobPosting | null; result: Prepared | null; skipped: string[]; answered: number; started: boolean }
const EMPTY: Progress = { posting: "", job: null, result: null, skipped: [], answered: 0, started: false };
// Kept while the dashboard is open, so visiting another section does not lose the place.
let kept: Progress = EMPTY;

function Field({ field }: { field: QuestionField }) {
  const id = `job-${field.name}`;
  if (field.type === "checkbox") return <label className="job-check"><input type="checkbox" name={field.name} /> {field.label}</label>;
  if (field.type === "skills")
    return (
      <fieldset className="job-skills">
        <legend>{field.label}</legend>
        {(field.options ?? []).map((o) => (
          <label className="job-check" key={o}><input type="checkbox" name={field.name} value={o} defaultChecked={field.options?.length === 1} /> {o}</label>
        ))}
      </fieldset>
    );
  if (field.type === "choice")
    return (
      <fieldset className="job-skills">
        <legend>{field.label}</legend>
        {(field.options ?? []).map((o, i) => (
          <label className="job-check" key={o}><input type="radio" name={field.name} value={field.values?.[i] ?? o} required={field.required} /> {o}</label>
        ))}
      </fieldset>
    );
  const shared = { id, name: field.name, className: "field", placeholder: field.placeholder, required: field.required };
  return (
    <div>
      <label htmlFor={id}>{field.label}</label>
      {field.type === "textarea" ? <textarea rows={4} {...shared} /> : <input type="text" {...shared} {...(field.type === "date" ? { pattern: "[0-9]{4}(-(0[1-9]|1[0-2]))?", title: field.placeholder } : {})} />}
    </div>
  );
}

function readValues(form: HTMLFormElement, question: PostingQuestion): AnswerValues {
  const data = new FormData(form);
  return Object.fromEntries(question.fields.map((f) => [f.name, f.type === "checkbox" ? data.has(f.name) : f.type === "skills" ? data.getAll(f.name).map(String) : String(data.get(f.name) ?? "")]));
}

export default function JobCV() {
  const [state, setState] = useState(kept);
  const { t, lang, setLang } = useLang();
  const skipLabel = (id: string) => (id.startsWith("skill:") ? t("Hayır, yapmadım", "No, I have not") : id === "experience:more" ? t("Başka yok", "No other") : t("Atla", "Skip"));
  const frame = useRef<HTMLIFrameElement>(null);
  const job = useJob();
  const update = (next: Progress) => { kept = next; setState(next); };
  const { posting, result, skipped, answered } = state;
  const open = (result?.questions ?? []).filter((q) => !skipped.includes(q.id));
  const question = open[0];
  const error = job.error ? <p className="err" role="alert">{errorMessage(job.error)}</p> : null;

  const begin = (text: string, picked: JobPosting | null) =>
    job.mutate({ posting: text }, { onSuccess: (r) => { update({ posting: text, job: picked, result: r, skipped: [], answered: 0, started: false }); window.scrollTo({ top: 0 }); } });

  if (!result)
    return (
      <>
        <button className="job-lang" lang={lang === "tr" ? "en" : "tr"} onClick={() => setLang(lang === "tr" ? "en" : "tr")}>{lang === "tr" ? "English" : "Türkçe"}</button>
        <JobPicker onPick={begin} pending={job.isPending} error={error} />
      </>
    );

  const jobLink = state.job && <a className="cal-link" href={state.job.url} target="_blank" rel="noopener">{t("İlana git", "Go to posting")} ({state.job.source}) ›</a>;
  const jobName = state.job?.title || (state.job ? t(`${state.job.source} ilanı`, `Posting on ${state.job.source}`) : t("Yapıştırdığın ilan", "The posting you pasted"));
  const about = (
    <div className="job-about in">
      <div className="grow">
        <span className="meta">{t("CV hazırlanan ilan", "CV for this posting")}</span>
        <b>{jobName}{state.job?.company && ` · ${state.job.company}`}</b>
      </div>
      {jobLink}
    </div>
  );

  if (!state.started) {
    const count = open.length;
    return (
      <Page eyebrow={t("Bu ilan için CV hazırlıyorum", "Preparing a CV for this posting")} title={jobName}>
        <p className="meta in">{[state.job?.company, state.job?.location].filter(Boolean).join(" · ")}{(state.job?.company || state.job?.location) && jobLink ? " · " : ""}{jobLink}</p>
        {state.job && <JobTags job={state.job} />}
        <section className="card in job job-intro">
          {result.matched.length > 0 && <p><b>{t("İlanın istediklerinden sende olanlar:", "What it asks for and you have:")}</b> {result.matched.join(", ")}</p>}
          {result.missing.length > 0 && <p className="muted"><b>{t("Kaydında olmayanlar:", "Not in your records:")}</b> {result.missing.join(", ")}</p>}
          <p>{count > 0
            ? t(`CV'ni bu ilana göre tamamlamak için ${count} kısa sorum var. Bilmediğini atlayabilirsin, cevapların sonraki ilanlar için de saklanır.`, `To complete your CV for this posting I have ${count} short question${count === 1 ? "" : "s"}. Skip any you like; your answers are kept for later postings.`)
            : t("Eksik bir şey yok, CV'n hazır.", "Nothing is missing, your CV is ready.")}</p>
          <div className="row-flex">
            <button className="pill primary" onClick={() => { update({ ...state, started: true }); window.scrollTo({ top: 0 }); }}>{count > 0 ? t("Sorulara başla", "Start the questions") : t("CV'yi göster", "Show my CV")}</button>
            {count > 0 && <button className="pill" onClick={() => update({ ...state, started: true, skipped: result.questions.map((q) => q.id) })}>{t("Soruları geç, CV'yi göster", "Skip them, show my CV")}</button>}
            <button className="pill" onClick={() => update(EMPTY)}>{t("Vazgeç", "Cancel")}</button>
          </div>
          <details>
            <summary>{t("Okuduğum ilan metni", "The posting text I read")}</summary>
            <p className="job-text">{posting}</p>
          </details>
        </section>
      </Page>
    );
  }

  if (question) {
    const save = (e: FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      job.mutate({ posting, answer: { id: question.id, values: readValues(e.currentTarget, question) } }, { onSuccess: (r) => update({ ...state, result: r, answered: answered + 1 }) });
    };
    return (
      <>
      {about}
      <Page eyebrow={t(`Soru ${answered + 1} · Kalan ${open.length}`, `Question ${answered + 1} · ${open.length} left`)} title={question.title}>
        <form className="card in job" key={question.id} onSubmit={save}>
          <p className="job-need">{question.need ? <><b>{t("Bu ilan için gerekli:", "This posting needs:")}</b> “{question.need.length > 260 ? `${question.need.slice(0, 260)}…` : question.need}”</> : <b>{t("İlanda yazmıyor ama her başvuruda gerekir.", "Not in the posting, but every application needs it.")}</b>}</p>
          {question.details && <ul className="job-open">{question.details.map((d) => <li key={d}>{d}</li>)}</ul>}
          {question.fields.map((f) => <Field key={f.name} field={f} />)}
          {question.fields.some((f) => f.type === "textarea") && <p className="meta">{t("CV İngilizce, o yüzden cevabı İngilizce yaz.", "The CV is in English, so answer in English.")}</p>}
          {error}
          <div className="row-flex">
            <button className="pill primary" disabled={job.isPending}>{t("Kaydet ve devam et", "Save and continue")}</button>
            <button type="button" className="pill" disabled={job.isPending} onClick={() => { job.reset(); update({ ...state, skipped: [...skipped, question.id] }); }}>{skipLabel(question.id)}</button>
          </div>
        </form>
      </Page>
      </>
    );
  }

  const empty = result.questions.filter((q) => q.id !== "experience:more");
  return (
    <Page title={empty.length ? t("CV hazır, birkaç boşluk var", "CV ready, with a few gaps") : t("CV'n bu ilan için hazır", "Your CV is ready for this job")} lede={t("İlana en uygun işlerin seçildi, en fazla iki sayfa.", "The work that fits this job best, in two pages at most.")}>
      {about}
      {empty.length > 0 && <section className="card in"><h3>{t("Boş kalanlar", "Still empty")}</h3><ul className="job-open">{empty.map((q) => <li key={q.id}>{q.title}</li>)}</ul></section>}
      <div className="row-flex in">
        <button className="pill primary" onClick={() => frame.current?.contentWindow?.print()}>{t("PDF olarak kaydet", "Save as PDF")}</button>
        {empty.length > 0 && <button className="pill" onClick={() => update({ ...state, skipped: [] })}>{t("Atladıklarımı yeniden sor", "Ask what I skipped again")}</button>}
        <button className="pill" onClick={() => update(EMPTY)}>{t("Başka ilan", "Another job")}</button>
      </div>
      <iframe ref={frame} className="job-cv in" title={t("İlana özel CV", "CV for a job")} sandbox="allow-same-origin allow-modals" srcDoc={result.resumeHtml} />
    </Page>
  );
}
