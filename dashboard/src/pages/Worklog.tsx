import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { errorMessage } from "../api/client";
import { useDeleteWorklog, usePatchWorklogItem, useRegenerateCV, useSaveWorklog, useStatus, useWorklog, useWorklogEntry } from "../api/hooks";
import type { WorklogEntry, WorklogItem, WorklogPatch } from "../api/types";
import { useToast } from "../components/Toast";
import { Dot, EmptyState, ErrorNote, Page, Skeleton } from "../components/ui";
import { dateKey, formatDuration, formatLongDate, plural, projectColor } from "../lib/format";

const EASE = [0.25, 1, 0.5, 1] as const;
const VALUE_LABEL: Record<WorklogItem["value"], string> = { high: "Strong CV material", medium: "Supporting work", low: "Routine" };
const PLACEHOLDER = `09.12.2026
- Re-tested router multi-SSID failover with the vendor's fix; all tests passed.
- Investigated a camera fault from device logs with the hardware team. 1 saat
- Stock list checks.`;

function minutes(m: number | null): string | null {
  return m ? formatDuration(m * 60) : null;
}

function Composer({ initial, onSaved }: { initial: { text: string; day: string } | null; onSaved: (id: string) => void }) {
  const [text, setText] = useState(initial?.text ?? "");
  const [day, setDay] = useState(initial?.day ?? "");
  const save = useSaveWorklog();
  const { data: status } = useStatus();
  const { show } = useToast();
  useEffect(() => {
    setText(initial?.text ?? "");
    setDay(initial?.day ?? "");
  }, [initial]);
  const ai = status?.ai.available;

  const submit = () =>
    save.mutate(
      { text, ...(day ? { date: day } : {}) },
      {
        onSuccess: (d) => {
          onSaved(d.id);
          setText("");
          setDay("");
          show(`${plural(d.item_count, "line")} read · ${d.on_cv_count} suggested for your CV`);
        },
      },
    );

  return (
    <section className="card wl-compose in" aria-label="Paste a report">
      <div className="row-flex">
        <label className="lbl" htmlFor="wl-text" style={{ margin: 0 }}>
          {initial ? `Editing the report for ${formatLongDate(initial.day)}` : "Paste the report you sent your manager"}
        </label>
        <span className="grow" />
        <input
          type="date"
          id="report-date"
          name="date"
          className="field datepick"
          aria-label="Report date"
          value={day}
          max={dateKey(new Date())}
          onChange={(e) => setDay(e.target.value)}
          title="Leave empty to read the date from the report's first line"
        />
      </div>
      <textarea
        id="wl-text"
        className="field wl-text"
        rows={8}
        placeholder={PLACEHOLDER}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && text.trim()) submit();
        }}
      />
      <div className="row-flex">
        <button className="pill primary" disabled={save.isPending || !text.trim()} onClick={submit}>
          {save.isPending ? "Reading…" : initial ? "Read again" : "Read report"}
        </button>
        <span className="meta">
          {save.isPending
            ? ai
              ? "Your AI assistant is reading it. This can take up to a minute."
              : "Splitting it into lines…"
            : ai
              ? "Names of colleagues stay here. Only what a CV reader needs is kept."
              : "No AI connected: lines are kept as you wrote them. Connect one in Settings for CV wording."}
        </span>
      </div>
      {save.isError && <p className="err" role="alert">{errorMessage(save.error)}</p>}
    </section>
  );
}

function ItemEditor({ item, saving, onSave, onCancel }: { item: WorklogItem; saving: boolean; onSave: (p: WorklogPatch) => void; onCancel: () => void }) {
  const [f, setF] = useState({ title: item.title, context: item.context ?? "", outcome: item.outcome ?? "", project: item.project ?? "", customer: item.customer ?? "" });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="wl-edit" onKeyDown={(e) => e.key === "Escape" && onCancel()}>
      <label className="lbl" htmlFor={`t-${item.id}`}>CV line</label>
      <textarea id={`t-${item.id}`} className="field" rows={2} autoFocus value={f.title} onChange={set("title")} />
      <label className="lbl" htmlFor={`c-${item.id}`}>Context, for someone outside the company</label>
      <textarea id={`c-${item.id}`} className="field" rows={2} value={f.context} onChange={set("context")} />
      <label className="lbl" htmlFor={`o-${item.id}`}>Outcome</label>
      <input id={`o-${item.id}`} className="field" value={f.outcome} onChange={set("outcome")} placeholder="Only what really happened" />
      <div className="duo wl-duo">
        <div>
          <label className="lbl" htmlFor={`p-${item.id}`}>Project</label>
          <input id={`p-${item.id}`} className="field" value={f.project} onChange={set("project")} />
        </div>
        <div>
          <label className="lbl" htmlFor={`u-${item.id}`}>Customer</label>
          <input id={`u-${item.id}`} className="field" value={f.customer} onChange={set("customer")} />
        </div>
      </div>
      <div className="row-flex" style={{ marginTop: 14 }}>
        <button className="pill primary" disabled={saving || !f.title.trim()} onClick={() => onSave(f)}>Save</button>
        <button className="pill" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}

function Item({ item, entryId }: { item: WorklogItem; entryId: string }) {
  const patch = usePatchWorklogItem(entryId);
  const { show } = useToast();
  const [editing, setEditing] = useState(false);
  const [raw, setRaw] = useState(false);
  const rejected = item.state === "rejected";
  const time = minutes(item.minutes);
  const send = (body: WorklogPatch, done?: string) =>
    patch.mutate({ id: item.id, ...body }, { onSuccess: () => { setEditing(false); if (done) show(done); }, onError: (e) => show(errorMessage(e)) });

  return (
    <motion.article
      layout="position"
      className={`card wl-item v-${item.value} ${rejected ? "off" : ""}`}
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, height: 0, transition: { duration: 0.2 } }}
      transition={{ duration: 0.45, ease: EASE }}
    >
      <div className="wl-top">
        <span className={`wl-val v-${item.value}`}>{VALUE_LABEL[item.value]}</span>
        <span className="meta">
          {item.category}
          {time && ` · ${time}`}
          {item.project && <> · <Dot color={projectColor(item.project_color ?? 7)} /> {item.project}</>}
          {item.customer && ` · ${item.customer}`}
        </span>
        <span className="grow" />
        {!rejected && (
          <label className="wl-cv">
            <span className="meta">On CV</span>
            <button
              role="switch"
              aria-checked={item.on_cv}
              aria-label={`Put "${item.title}" on the CV`}
              className={`switch ${item.on_cv ? "on" : ""}`}
              disabled={patch.isPending}
              onClick={() => send({ on_cv: !item.on_cv })}
            >
              <i />
            </button>
          </label>
        )}
      </div>

      {editing ? (
        <ItemEditor item={item} saving={patch.isPending} onCancel={() => setEditing(false)} onSave={(f) => send(f, "Saved and confirmed")} />
      ) : (
        <>
          <h4 className="wl-title">
            {item.state === "inferred" && !rejected && <span className="state s-inferred" title="Not checked by you yet"><i aria-hidden /><span className="sr">Needs review. </span></span>}
            {item.title}
          </h4>
          {item.context && <p className="wl-ctx">{item.context}</p>}
          {item.outcome && <p className="wl-ctx"><b>Outcome</b> {item.outcome}</p>}
          {item.skills.length > 0 && (
            <div className="tags wl-tags">
              {item.skills.map((s) => <span key={s} className="tagc">{s}</span>)}
            </div>
          )}
          <AnimatePresence initial={false}>
            {raw && (
              <motion.blockquote className="wl-raw" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }}>
                {item.source}
              </motion.blockquote>
            )}
          </AnimatePresence>
          <div className="wl-acts">
            {!rejected && <button className="link" onClick={() => setEditing(true)}>Edit</button>}
            <button className="link" aria-expanded={raw} onClick={() => setRaw((r) => !r)}>{raw ? "Hide what you wrote" : "As you wrote it"}</button>
            {rejected ? (
              <button className="link" onClick={() => send({ state: "inferred" }, "Back in your log")}>Restore</button>
            ) : (
              <button className="link quiet" onClick={() => send({ state: "rejected" }, "Left out of your career record")}>Not career material</button>
            )}
          </div>
        </>
      )}
    </motion.article>
  );
}

function Entry({ id, onEdit, onDeleted }: { id: string; onEdit: (text: string, day: string) => void; onDeleted: () => void }) {
  const q = useWorklogEntry(id);
  const regen = useRegenerateCV();
  const del = useDeleteWorklog();
  const { show } = useToast();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const d = q.data;
  const [kept, left] = useMemo(() => {
    const items = d?.items ?? [];
    return [items.filter((i) => i.state !== "rejected"), items.filter((i) => i.state === "rejected")];
  }, [d]);

  if (q.isError) return <ErrorNote error={q.error} onRetry={() => void q.refetch()} />;
  if (!d) return <div className="stack-list">{[0, 1, 2].map((i) => <Skeleton key={i} h={120} r={20} />)}</div>;
  const time = minutes(d.minutes);

  return (
    <section aria-label={`Report for ${formatLongDate(d.day)}`}>
      <div className="wl-head in">
        <div>
          <h2>{formatLongDate(d.day)}</h2>
          <p className="meta">
            {plural(d.item_count, "line")}
            {time && ` · ${time} noted`} · {d.on_cv_count} on CV · read by {d.analyzed_by === "rules" ? "rules (no AI)" : d.analyzed_by}
          </p>
        </div>
        <div className="row-flex">
          <button
            className="pill primary"
            disabled={regen.isPending}
            onClick={() => regen.mutate(undefined, { onSuccess: () => show("CV updated from your log"), onError: (e) => show(errorMessage(e)) })}
          >
            {regen.isPending ? "Writing…" : "Update CV"}
          </button>
          <button className="pill" onClick={() => onEdit(d.raw_text, d.day)}>Edit report</button>
          {confirmDelete ? (
            <button
              className="pill danger"
              disabled={del.isPending}
              onClick={() => del.mutate(id, { onSuccess: () => { show("Report deleted"); onDeleted(); }, onError: (e) => show(errorMessage(e)) })}
            >
              Delete for good
            </button>
          ) : (
            <button className="pill" onClick={() => setConfirmDelete(true)}>Delete</button>
          )}
        </div>
      </div>
      <div className="stack-list wl-list">
        <AnimatePresence initial={false}>
          {kept.map((i) => <Item key={i.id} item={i} entryId={id} />)}
        </AnimatePresence>
      </div>
      {left.length > 0 && (
        <>
          <div className="lbl wl-left">Left out · {left.length}</div>
          <div className="stack-list wl-list">
            {left.map((i) => <Item key={i.id} item={i} entryId={id} />)}
          </div>
        </>
      )}
    </section>
  );
}

function History({ entries, selected, onSelect }: { entries: WorklogEntry[]; selected: string | null; onSelect: (id: string) => void }) {
  return (
    <aside className="wl-hist in" aria-label="Earlier reports">
      <div className="lbl">Reports</div>
      {entries.map((e) => (
        <button key={e.id} className={`wl-day ${e.id === selected ? "on" : ""}`} aria-current={e.id === selected ? "true" : undefined} onClick={() => onSelect(e.id)}>
          <b>{formatLongDate(e.day)}</b>
          <span className="meta">
            {plural(e.item_count, "line")} · {e.on_cv_count} on CV
          </span>
        </button>
      ))}
    </aside>
  );
}

export default function WorklogPage() {
  const list = useWorklog();
  const [selected, setSelected] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ text: string; day: string } | null>(null);
  const entries = list.data?.entries ?? [];
  const current = selected && entries.some((e) => e.id === selected) ? selected : (entries[0]?.id ?? null);

  return (
    <Page eyebrow="Daily report" title="Your reports, made readable." lede="Each line of your daily report becomes CV material, with the context an employer needs.">
      <Composer
        initial={editing}
        onSaved={(id) => {
          setSelected(id);
          setEditing(null);
        }}
      />
      {list.isError ? (
        <ErrorNote error={list.error} onRetry={() => void list.refetch()} />
      ) : !list.data ? (
        <Skeleton h={200} r={20} />
      ) : entries.length === 0 ? (
        <EmptyState title="No reports yet.">
          Paste yesterday's report above. Colleagues' names, stock checks and status notes stay in the log; what shows your
          engineering work is written for your CV.
        </EmptyState>
      ) : (
        <div className="wl">
          {current && (
            <Entry
              key={current}
              id={current}
              onEdit={(text, day) => {
                setEditing({ text, day });
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              onDeleted={() => setSelected(null)}
            />
          )}
          <History entries={entries} selected={current} onSelect={setSelected} />
        </div>
      )}
    </Page>
  );
}
