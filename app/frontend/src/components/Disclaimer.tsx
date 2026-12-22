// Shown on every UC1B result and next to every UC1B export (same text as the exports' first note).
export const SUBMITTAL_DISCLAIMER = "Not Beta-certified: verify against Beta's Selection Software before any customer submittal.";

export function Disclaimer() {
  return <div className="disclaimer" role="note">{SUBMITTAL_DISCLAIMER}</div>;
}
