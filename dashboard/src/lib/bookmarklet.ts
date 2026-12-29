import type { JobPosting } from "../api/types";

/** JavaScript does not treat "İ" as a capital "i", so `low` does it for Turkish pages.
 *
 *  Runs on the posting the user has open, only when they press the bookmark. It reads that one page and
 *  opens the dashboard with the text in the URL fragment, which browsers never send over the network. */
const GRAB = String.raw`(function(){
var d=document,skip={SCRIPT:1,STYLE:1,NOSCRIPT:1,BUTTON:1,SVG:1},block=/^(P|DIV|BR|UL|OL|H[1-6]|SECTION|ARTICLE|TR)$/;
function w(n){if(n.nodeType===3)return n.nodeValue.replace(/\s+/g," ");if(n.nodeType!==1||skip[n.tagName.toUpperCase()])return "";
var s="";for(var c=n.firstChild;c;c=c.nextSibling)s+=w(c);return n.tagName==="LI"?"\n- "+s.trim()+"\n":block.test(n.tagName)?"\n"+s+"\n":s}
function low(s){return s.replace(/İ/g,"i")}
function clean(s){return s.split("\n").map(function(l){return l.trim()}).filter(function(l){return l&&l!=="-"}).join("\n")}
var best="",src=null,sel=String(getSelection()||"");if(sel.length>200){best=clean(sel);src=getSelection().anchorNode.parentElement}
var known=["#job-details",".jobs-description__content",".show-more-less-html__markup","#jobDescriptionText","[itemprop=description]","[class*=job-description i]","[id*=job-description i]","[class*=jobdescription i]"];
for(var i=0;i<known.length&&!best;i++){var e=d.querySelector(known[i]);if(e){var t=clean(w(e));if(t.length>200){best=t;src=e}}}
if(!best){var hs=d.querySelectorAll("h1,h2,h3,h4,strong,span,p");for(var j=0;j<hs.length&&!best;j++){if(/^(about the job|full job description|job description|iş ilanı hakkında|iş tanımı|iş ilanının tam açıklaması|über den job|stellenbeschreibung|à propos de l.offre d.emploi|description du poste|acerca del empleo|descripción del empleo|sobre a vaga|descrição da vaga|informazioni sull.offerta di lavoro|over de vacature|functieomschrijving)$/i.test(low(hs[j].textContent.trim()))){var a=hs[j];while(a&&a!==d.body){var x=clean(w(a));if(x.length>400){best=x;src=a;break}a=a.parentElement}}}}
if(!best)best=clean(w(d.querySelector("main,article,[role=main]")||d.body));
if(best.length<200){alert("__ALERT__");return}
var generic=/^(jobs?|job search|top job picks.*|iş ilanları|iş ilanı|iş ara|stellenangebote|offres? d.emploi|empleos?|vagas|notifications?|bildirimler|about the job|about the company|job description|full job description|iş ilanı hakkında|iş tanımı|iş ilanının tam açıklaması|linkedin|indeed)$/i;
function name(e){var t=e?clean(w(e)).split("\n")[0]:"";return t.length>2&&t.length<161&&!generic.test(low(t).replace(/^\(\d+\+?\)\s*/,""))?t:""}
function first(q,root){var es=(root||d).querySelectorAll(q);for(var i=0;i<es.length;i++){var t=name(es[i]);if(t)return{e:es[i],t:t}}return null}
var id=(location.href.match(/[?&]currentJobId=(\d+)/)||location.href.match(/\/jobs\/view\/(?:[^\/?#]*-)?(\d+)/)||[])[1];
var hit=first(".job-details-jobs-unified-top-card__job-title,.top-card-layout__title,.jobsearch-JobInfoHeader-title")||(id&&first('a[href*="/jobs/view/"][href*="'+id+'"]'));
if(!hit&&src){for(var b=src.parentElement;b&&b!==d.body&&!hit;b=b.parentElement){var size=17,all=b.querySelectorAll("h1,h2,h3,a,p,span,div,strong");
for(var k=0;k<all.length;k++){var n=all[k];if(!(n.compareDocumentPosition(src)&4)||n.contains(src)||!n.offsetHeight||n.querySelector("h1,h2,h3,p,div"))continue;
var f=parseFloat(getComputedStyle(n).fontSize);if(f>size&&name(n)){size=f;hit={e:n,t:name(n)}}}}}
if(!hit)hit=first("h1");
var firm=first(".job-details-jobs-unified-top-card__company-name,.topcard__org-name-link,[data-testid=inlineHeader-companyName],[data-company-name]");
for(var u=(src||(hit&&hit.e)||d.body).parentElement;u&&u!==d.body&&!firm;u=u.parentElement)firm=first('a[href*="/company/"]',u);
var title=hit?hit.t:generic.test(low(d.title).replace(/^\(\d+\+?\)\s*/,"").split(" | ")[0])?"":d.title.slice(0,160);
var link=id&&/linkedin\.com$/.test(location.hostname)?location.origin+"/jobs/view/"+id+"/":location.href;
open("__ORIGIN__/job#ilan="+encodeURIComponent(JSON.stringify({title:title,company:firm?firm.t:"",url:link,text:best.slice(0,30000)})),"_blank")
})()`;

export const bookmarklet = (origin: string, notFound: string) =>
  `javascript:${encodeURIComponent(GRAB.replace("__ORIGIN__", origin).replace("__ALERT__", notFound))}`;

/** Tab titles such as "(3) AI Engineer | Acme | LinkedIn" hold the job and the company. */
export function titleParts(raw: string): { title: string; company: string } {
  const parts = raw.replace(/^\(\d+\+?\)\s*/, "").split(/\s+\|\s+/).filter(Boolean);
  if (parts.length < 2 || !/^(linkedin|indeed(\.com)?|glassdoor)$/i.test(parts.at(-1) ?? "")) return { title: parts.join(" | "), company: "" };
  return { title: parts[0] ?? "", company: parts.length > 2 ? parts[1] ?? "" : "" };
}

/** What a job list calls itself; an older bookmark may send it instead of the job. */
const GENERIC_TITLE = /^(jobs?|job search|iş ilanları|iş ara)$/i;

/** The posting handed over by the bookmark, or null. Any site can open this address, so nothing in it is trusted. */
export function postingFromHash(hash: string): JobPosting | null {
  if (!hash.startsWith("#ilan=")) return null;
  try {
    const raw = JSON.parse(decodeURIComponent(hash.slice(6))) as Record<string, unknown>;
    const url = new URL(String(raw.url));
    const text = String(raw.text ?? "").slice(0, 60_000);
    if (!/^https?:$/.test(url.protocol) || !text.trim()) return null;
    const named = titleParts(String(raw.title ?? "").slice(0, 200));
    return { id: url.href, source: url.hostname.replace(/^www\./, ""), url: url.href, title: GENERIC_TITLE.test(named.title.replace(/İ/g, "i")) ? "" : named.title, company: String(raw.company ?? "").slice(0, 120) || named.company, location: "", posted: null, open_here: true, text };
  } catch {
    return null;
  }
}
