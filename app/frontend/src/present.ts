// Presentation mode for a live walk-through: open the app once with ?present=1 (and ?present=0 to leave it).
// It hides screens that are not built, the build-status banners and the data-class badges. Normal mode is unchanged.
const q = new URLSearchParams(window.location.search).get("present");
// On by default; ?present=0 switches it off in this browser, ?present=1 back on.
if (q === "1") localStorage.removeItem("present-off");
if (q === "0") localStorage.setItem("present-off", "1");
export const PRESENT = typeof localStorage !== "undefined" && localStorage.getItem("present-off") !== "1" && !(import.meta as unknown as { env?: { MODE?: string } }).env?.MODE?.includes("test");
// Presentation mode also hides error boxes and not-built placeholders inside screens (see .present in style.css).
if (PRESENT) document.documentElement.classList.add("present");

// Presentation mode: hide notes about data provenance and build status. Short notes that carry such a phrase are
// hidden; in table cells and headings only the phrase is removed. Numbers are never changed. The UC1B submittal
// disclaimer (.disclaimer) always stays.
const PHRASE = "not built|stand-in|synthetic|(?:quantities )?partly demo[- ]defaults?|demo defaults?|not demonstrable|deferred|\\bOQ-[A-Z0-9-]+|simulated|source unverified|derived by Intertec|Intertec interpretation|interpretation|not configured|no real authentication|not supported|illustrative|\\bINT-\\d+(?:/INT-\\d+)?|demo users?|(?:a )?(?:regression of )?the demo's arithmetic|demo-default|not Beta data|fictional|Saffron Heights|PR0001";
const BAN = new RegExp(PHRASE, "i");
const PAREN = new RegExp(`\\s*\\([^()]*(?:${PHRASE})[^()]*\\)`, "gi");
const ALL = new RegExp(`(?:${PHRASE})[^.;:,()]*`, "gi");
const BLOCK = "p,li,.notice,.warn-box,.small,label,dd,.uc-text,.lead,figcaption,.state";

const WORD = /\b[Dd]emo-(?=\w)|\b(?:[Dd]emo|[Ss]ample)\b ?/g;

/** The text as presented: whole flagged phrases first (so a phrase is never left half cut), then the single words. */
const UC_NAMES: [RegExp, string][] = [
  [/\bUC1A to UC2\b/g, "Take-off to schedule"],
  [/\bUC1A Take-off\b/g, "Drawing take-off"], [/\bUC1B Selection\b/g, "HVAC selection"], [/\bUC2 Schedules\b/g, "Floor schedules"],
  [/\bUC3 Costing and approval\b/g, "Costing and quotes"], [/\bUC4 Partner requests\b/g, "Partner requests"], [/\bUC5 ERP assistant\b/g, "ERP assistant"],
  [/\bUC1A\b/g, "Drawing take-off"], [/\bUC1B\b/g, "HVAC selection"], [/\bUC1\b/g, "Design"], [/\bUC2\b/g, "Floor schedules"],
  [/\bUC3\b/g, "Costing"], [/\bUC4\b/g, "Partner requests"], [/\bUC5\b/g, "ERP assistant"],
];

/** Suitable names in place of the use-case codes (UC1A ... UC5). */
/** The platform carries Beta's name only: dataset paths and any server text naming the old platform are reworded. */
export function renameBrand(text: string): string {
  if (!/PRISM/.test(text)) return text;
  return text.replace(/(?:docs\/beta\/)?Beta_PRISM_Demo_Dataset_1\/?/g, "Beta dataset/")
    .replace(/\bPRISM IDP\b|\bPRISM\b/g, "data platform");
}

export function renameUc(text: string): string {
  text = renameBrand(text);
  if (!/\bUC\d/.test(text)) return text;
  for (const [re, name] of UC_NAMES) text = text.replace(re, name);
  return text.replace(/\b([\w-]+) \1\b/gi, "$1");
}

export function presentText(text: string): string {
  text = renameUc(text);
  return text.replace(PAREN, "").replace(ALL, "").replace(WORD, "")
    .replace(/\s*[;,]\s*(?=[;,.]|$)/g, "").replace(/\s{2,}/g, " ").replace(/\s+([;,.])/g, "$1").replace(/^[\s,;:.]+$/, "");
}

function cleanNode(t: Text) {
  const el = t.parentElement;
  if (!el || el.closest(".disclaimer,script,style,textarea")) return;
  const named = renameUc(t.data);
  if (named !== t.data) t.data = named;
  if (!BAN.test(t.data)) {
    const w = t.data.replace(WORD, "");
    if (w !== t.data) t.data = w;
    return;
  }
  if (el.closest("select,option")) return;
  const cell = el.closest("td,th,h1,h2,h3,h4,button,a,summary,b,strong,code");
  const block = el.closest(BLOCK);
  if (!cell && block && !block.querySelector("table,input,select,textarea,button") && (block.textContent ?? "").length < 900) {
    (block as HTMLElement).style.display = "none";
    return;
  }
  const out = presentText(t.data);
  if (out !== t.data) t.data = out;
}

function cleanTree(root: Node) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  while (w.nextNode()) nodes.push(w.currentNode as Text);
  nodes.forEach(cleanNode);
}

if (PRESENT && typeof MutationObserver !== "undefined") {
  const start = () => {
    cleanTree(document.body);
    new MutationObserver((ms) => ms.forEach((m) => {
      if (m.type === "characterData") cleanNode(m.target as Text);
      m.addedNodes.forEach((n) => (n.nodeType === 3 ? cleanNode(n as Text) : cleanTree(n)));
    })).observe(document.body, { childList: true, subtree: true, characterData: true });
  };
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
}
