import { afterEach, describe, expect, it, vi } from "vitest";
import { bookmarklet, postingFromHash, titleParts } from "./bookmarklet";

const LONG = "We build things that matter for people every day. ".repeat(6);
function press(html: string) {
  document.body.innerHTML = html;
  const open = vi.fn();
  vi.stubGlobal("open", open);
  vi.stubGlobal("alert", vi.fn());
  const code = decodeURIComponent(bookmarklet("http://127.0.0.1:7342", "none").slice("javascript:".length));
  new Function(code)();
  const target = open.mock.calls[0]?.[0] as string | undefined;
  return target ? postingFromHash(new URL(target).hash) : null;
}
afterEach(() => vi.unstubAllGlobals());

describe("bookmarklet", () => {
  it("reads only the description on known sites and keeps bullets", () => {
    for (const box of ['id="job-details"', 'id="jobDescriptionText"']) {
      const job = press(`<aside>Other jobs: Nurse</aside><h1>AI  Engineer</h1><div ${box}><p>${LONG}</p><ul><li><span>Python</span></li><li>Docker</li></ul></div>`);
      expect(job?.title).toBe("AI Engineer");
      expect(job?.text).toContain("\n- Python\n- Docker");
      expect(job?.text).not.toContain("Nurse");
    }
  });
  it("finds the description by its heading when class names are unknown", () => {
    const job = press(`<main><div>Other jobs: Nurse</div><div class="x1"><div><h2>About the job</h2></div><div>${LONG.repeat(2)}</div></div></main>`);
    expect(job?.text).toContain("We build");
    expect(job?.text).not.toContain("Nurse");
  });
  it("opens nothing when there is no posting", () => expect(press("<p>Hi</p>")).toBeNull());
  it("refuses unsafe or broken addresses", () => {
    const hash = (v: unknown) => `#ilan=${encodeURIComponent(JSON.stringify(v))}`;
    expect(postingFromHash(hash({ url: "javascript:alert(1)", text: "x" }))).toBeNull();
    expect(postingFromHash("#ilan=%7B")).toBeNull();
    expect(postingFromHash("#other")).toBeNull();
  });
});

describe("title of a handed-over posting", () => {
  it("takes the job and company out of a tab title and leaves other titles alone", () => {
    expect(titleParts("(3) AI Engineer | Acme | LinkedIn")).toEqual({ title: "AI Engineer", company: "Acme" });
    expect(titleParts("AI Engineer | Remote")).toEqual({ title: "AI Engineer | Remote", company: "" });
    expect(titleParts("AI Engineer")).toEqual({ title: "AI Engineer", company: "" });
  });
});
