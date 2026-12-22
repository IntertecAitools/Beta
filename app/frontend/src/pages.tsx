import { RequireDrawings } from "./components/RequireDrawings";
import { TakeoffSchedulePage } from "./components/TakeoffSchedule";
// Route id -> screen. Every screen receives the same props from the shell.
import { ReactNode } from "react";
import { Meta, Project, Step, User } from "./api";
import { Audit } from "./pages/Audit";
import { Dashboards } from "./pages/Dashboards";
import { DataRules } from "./pages/DataRules";
import { Overview } from "./pages/Overview";
import { Uc1a } from "./pages/Uc1a";
import { Uc1bSchedule } from "./pages/Uc1bSchedule";
import { Uc1bSingle } from "./pages/Uc1bSingle";
import { Uc2 } from "./pages/Uc2";
import { Uc3Approval } from "./pages/Uc3Approval";
import { Uc3Costing } from "./pages/Uc3Costing";
import { AdminIntegrations } from "./pages/AdminIntegrations";
import { AdminDemoData } from "./pages/AdminDemoData";
import { AdminUsers } from "./pages/AdminUsers";
import { BuildStatus } from "./pages/BuildStatus";
import { Handoff } from "./pages/Handoff";
import { Login } from "./pages/Login";
import { Uc1bPdfImport } from "./pages/Uc1bPdfImport";
import { Uc2FloorRules } from "./pages/Uc2FloorRules";
import { Uc2Hvac } from "./pages/Uc2Hvac";
import { Uc3Ratios } from "./pages/Uc3Ratios";
import { Uc3Rules } from "./pages/Uc3Rules";
import { VerifyQueue } from "./pages/VerifyQueue";
import { Uc4Fields, Uc4Metrics, Uc4Triage } from "./pages/Uc4";
import { Uc5Ask, Uc5Benchmark, Uc5History } from "./pages/Uc5";
import { Uc5Chat } from "./pages/Uc5Chat";
import { DashHero, PlatformFlow } from "./components/Entry";

export type PageProps = {
  steps: Step[]; project: Project | null; meta: Meta | null; go: (id: string) => void;
  users: User[]; switchUser: (id: string) => void;
};

export const PAGES: Record<string, (p: PageProps) => ReactNode> = {
  overview: (p) => <div className="dash">
    <DashHero />
    <PlatformFlow />
    <Overview steps={p.steps} project={p.project} meta={p.meta} go={p.go} />
  </div>,
  data: (p) => <DataRules meta={p.meta} />,
  audit: () => <Audit />,
  prism: () => <Dashboards />,
  uc1a: () => <Uc1a />,
  "uc1b-single": () => <Uc1bSingle />,
  "uc1b-schedule": () => <Uc1bSchedule />,
  uc2: () => <RequireDrawings title="SCH floor schedule"><Uc2 /></RequireDrawings>,
  "uc3-costing": () => <RequireDrawings title="Costing and quotation"><Uc3Costing /></RequireDrawings>,
  "uc3-approval": () => <RequireDrawings title="Approval and export"><Uc3Approval /></RequireDrawings>,
  login: (p) => <Login {...p} />,
  "verify-queue": () => <VerifyQueue />,
  "uc1b-pdf-import": () => <Uc1bPdfImport />,
  handoff: () => <RequireDrawings title="Take-off to schedule handoff"><Handoff /></RequireDrawings>,
  "uc2-floor-rules": () => <Uc2FloorRules />,
  "uc2-hvac": () => <Uc2Hvac />,
  "uc2-takeoff": () => <RequireDrawings title="Floor schedule from drawings"><TakeoffSchedulePage /></RequireDrawings>,
  "uc3-rules": () => <Uc3Rules />,
  "uc3-ratios": () => <Uc3Ratios />,
  "admin-users": (p) => <AdminUsers {...p} />,
  "admin-integrations": () => <AdminIntegrations />,
  "build-status": () => <BuildStatus />,
  "admin-demo-data": () => <AdminDemoData />,
  "uc4-triage": () => <Uc4Triage />,
  "uc4-fields": () => <Uc4Fields />,
  "uc4-metrics": () => <Uc4Metrics />,
  "uc5-chat": () => <Uc5Chat />,
  "uc5-ask": () => <Uc5Ask />,
  "uc5-benchmark": () => <Uc5Benchmark />,
  "uc5-history": () => <Uc5History />,
};
