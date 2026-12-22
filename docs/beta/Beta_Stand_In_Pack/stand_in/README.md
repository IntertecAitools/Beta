# Beta Industrial: stand-in pack for the inputs Beta still owes

Prepared by Intertec Systems, 7 December 2026, so the PRISM IDP demo build can start before Beta's material arrives.
Each item is replaced when Beta's real input arrives.

| Beta still owes | Stand-in in this pack | Replaced by |
| --- | --- | --- |
| 1 to 2 more complex drawings | `drawings/SH-EL-LT-L07` (typical residential floor) and `drawings/SH-EL-LT-B01` (basement car park), DXF in AutoCAD 2018 format plus PDF, each with its own legend table, plus `answer_key_counts.csv` and `answer_key_building_totals.csv` | Beta's complex drawings and Beta's own counts |
| Temporary access to the selection software | `selection_screens_fields.csv` (screens and fields as shown in the meeting) and `selection_reference_runs.csv` (80 selections with expected answers, computed by `selection_engine.py` with the method Beta described) | Access to the Beta Selection Software; re-run the 80 cases there |
| Combined performance data file | `combined_performance_data.csv` and `Beta_Combined_Performance_Data_STAND-IN.xlsx`: Tested rows from Beta's PDFs, Derived grille rows, Stand-in louvers and perforated grilles | Beta's compiled performance file |
| Upload size limits | `upload_limits_proposal.csv`, based on `upload_sample_file_sizes.csv` (Beta's own files) | The limits Beta sets |
| Costing and approval fields | `costing_fields.csv` and `approval_matrix.csv` | Beta's list of fields and approval rules |

Traps planted in the drawings, which a correct count must handle: stacked duplicate blocks (MS, DL, BT, HB), a symbol on the plan that is missing from the legend (DL-IP on level 07), legend rows not used on the level (BL on level 07, PD on basement 01), symbols drawn inside the legend table (not to be counted), rotated blocks and circuit tags near fixtures.

The drawings are DXF because DWG writing needs a licensed library; AutoCAD opens the DXF and saves it as DWG. Names in the drawings are fictional.
