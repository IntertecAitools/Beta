import { PRESENT } from "../present";
// Certification badge. Every non-certified or illustrative number in the UI carries one.
const SHORT: Record<string, string> = {
  beta_certified: "Beta-certified",
  from_certified: "From certified points",
  beta_data: "Beta data",
  intertec_derived: "Intertec-derived",
  stand_in: "Stand-in",
  synthetic: "Synthetic",
  illustrative: "Illustrative",
  demo_default: "Demo default, source unverified",
};

export function Badge({ cls, title }: { cls: string; title?: string }) {
  if (PRESENT) return null;
  return (
    <span className={`badge badge-${cls}`} title={title}>
      {SHORT[cls] ?? cls}
    </span>
  );
}
