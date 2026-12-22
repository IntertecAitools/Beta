# Implementation Plan / Remaining Work

The current ZIP implements a locally runnable target architecture and deterministic review workflows, with the limitations listed in `IMPLEMENTATION_STATUS.md`.

## Remaining engineering work to reach Beta-validated POC

1. Obtain the authoritative Beta source pack and reconcile source versions.
2. Implement and test DWG conversion with an approved licensed SDK and real Beta drawings.
3. Confirm CAD layers/blocks/legend, then implement versioned symbol recognition and engineer correction overlays.
4. Implement sensor redesign and coverage calculation only after signed-off engineering rules are available.
5. Implement UC1B product family rules and validated performance-curve interpolation using the real catalogue.
6. Match the official UC2 SCH workbook, floor grouping, spares/exclusion logic and approved handoff contract.
7. Load the approved ERP master and commercial rules; implement the signed approval matrix and official customer quotation template.
8. Add authentication/RBAC, security controls, backup/restore, operational logging, migration tests and target-environment deployment.
9. Run end-to-end acceptance tests against real Beta specimens with engineer and estimator sign-off.

No unknown engineering or commercial rule should be invented to close these tasks.
