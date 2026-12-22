import { GoldBoards } from "../components/GoldBoards";

/** Dashboards: Beta's six dashboards D1 to D6, read live from the gold views. Nothing else on the page. */
export function Dashboards() {
  return (
    <div>
      <h1>Insights</h1>
      <p className="lead">Beta's six views of the business, one for each audience, read live from Beta's data platform.</p>
      <GoldBoards fallback={<p className="small">The dashboards are loading. Press F5 if they do not show in a few seconds.</p>} />
    </div>
  );
}
