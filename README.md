# GeoQA Agent

Can a dataset score **87/100** and still need review? In the [50-feature sample report](demo/output/qa_report.md), a duplicate geometry triggers a review before the data enters a spatial join.

[Inspect the issues](demo/output/issues.csv) · [Download the sample](demo/input/centreline_intersections_sample.zip)

![GeoQA sample report showing the readiness assessment](demo/screenshots/report_preview.png)

## How the review works

```mermaid
flowchart LR
  A[Spatial file] --> B[Check geometry and coordinates]
  B --> C[Rule findings]
  C --> D[Score and issue CSV]
  C --> E[Optional AI explanation]
  D --> F[Human review]
  E --> F
```

Rules assign severity and calculate the score before the optional AI step. A reviewer can compare each finding with the original data. Two intersection records can legitimately share a location, so a duplicate flag alone does not justify deleting one.

## Why GeoQA Agent?

GIS and infrastructure teams often discover data quality problems too late: during database loading, dashboard development, spatial joins, or model execution.

GeoQA Agent runs deterministic spatial QA checks before downstream use.

It helps identify:

- missing or inconsistent CRS/SRID
- invalid, null, or empty geometries
- duplicate geometries
- mixed geometry types
- polygon overlaps
- schema issues
- SQL Server compatibility risks
- linear referencing issues

The output is an evidence-backed QA package:

- Markdown report
- issue CSV
- run summary
- run record
- append-only run log

## Project flowchart

```mermaid
flowchart LR
    A["Input Files<br/>GeoJSON / GPKG / ZIP Shapefile"]
    B["Validate Input<br/>path, type, size"]
    C["Load Dataset<br/>GeoPandas GeoDataFrame"]
    D["Normalize Data<br/>CRS, geometry, precision"]
    E["Run QA Checks"]
    E1["CRS"]
    E2["Geometry"]
    E3["Schema"]
    E4["SQL Server<br/>(optional)"]
    E5["Linear Reference<br/>(optional)"]
    F["Apply Severity"]
    G["Compute Readiness Score"]
    H["Generate Outputs<br/>report, CSV, JSON"]

    A --> B --> C --> D --> E
    E --> E1
    E --> E2
    E --> E3
    E --> E4
    E --> E5
    E1 --> F
    E2 --> F
    E3 --> F
    E4 --> F
    E5 --> F
    F --> G --> H
```

## Architecture at a glance

1. `app.py` parses the CLI request and forwards runtime options into `geoqa.runner.run_geoqa(...)`.
2. `geoqa/ingestion` validates the incoming file and loads it into a GeoPandas `GeoDataFrame`.
3. `geoqa/normalization` optionally reprojects CRS, repairs invalid geometries, and snaps precision to a grid.
4. `geoqa/checks` runs deterministic QA rules across CRS, geometry, schema, SQL Server compatibility, and linear referencing.
5. `geoqa/severity` maps issue codes to severities and suggested fixes, while `geoqa/scoring` computes a readiness score.
6. `geoqa/reporting` writes the run artifacts and `geoqa/ops/run_logger.py` appends an operational log entry.

## Supported inputs

- `.geojson`
- `.gpkg`
- zipped shapefile

## Offline evaluation

Run `python -m evaluate_geoqa` after installing dependencies. The [evaluation script](evaluate_geoqa.py) prints JSON and exits with a failure if classifications differ from the controls. No external model, key or customer data is required.

| Control | Positive class | True positives | False positives | False negatives | Precision / recall / F1 |
| --- | --- | ---: | ---: | ---: | --- |
| 8 geometry cases | Expected issue code for a case | 5 | 0 | 0 | 1.00 / 1.00 / 1.00 |
| 4 report statements | Incorrect count blocked | 3 | 0 | 0 | 1.00 / 1.00 / 1.00 |

The geometry score counts each case and issue code once across duplicate, partial overlap, empty, null and invalid shapes. Touching, separated and nested squares are negative controls. The report guard accepted 50 features and blocked 49, 51 and 999 against a 50-feature summary. These results describe fixed regression examples only. They do not estimate a model's hallucination rate or performance on field data.

### Local performance sample

![Median time rose from 2.15 ms for 100 points to 25.78 ms for 1,000.](docs/geometry-timing.svg)

I timed the geometry checks separately from loading the file. The [benchmark](evaluate_geoqa.py) builds points in memory and measures allocations in a separate pass. Run `python -m evaluate_geoqa` to repeat both the controls and timing. Expect timings to vary by machine.

Python 3.12.4, GeoPandas 1.1.3 and Shapely 2.1.2. Each row uses the median of five geometry runs after one warm-up. The memory column comes from one separate run with Python allocation tracing.

| Unique points | Median time | Points per second | Peak traced bytes |
| ---: | ---: | ---: | ---: |
| 100 | 2.15 ms | 46,502 | 25,668 |
| 1,000 | 25.78 ms | 38,784 | 162,763 |

The measurement excludes file loading, frame creation, native allocations and report generation. Polygon overlap checks compare pairs, so these point timings cannot predict polygon throughput.

## Reproduce a spatial decision

Start in the repository root with Python 3.12. These checks run on synthetic geometry without a model key. On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q tests/test_geometry_checks.py tests/test_polygon_boundaries.py
.venv/bin/python app.py demo/input/centreline_intersections_sample.zip --output-dir outputs/first-review
```

[Inspect the test cases](tests/test_polygon_boundaries.py) · [Review the geometry rules](geoqa/checks/geometry_checks.py)

Two 10 m squares illustrate why the distinction matters.

| Horizontal offset | Expected finding |
| --- | --- |
| 0 m | Duplicate geometry |
| 9.99 m | Partial overlap across a 1 cm strip |
| 10 m | Shared edge only |
| 10.01 m | Separate polygons |

A shared edge is normal for adjacent parcels. The overlap check uses the geometric predicate `overlaps`, so it also excludes full containment. Check containment separately when nested boundaries matter. These controls test classification, not field survey accuracy or AI report quality.

## Quick start

```bash
python app.py path/to/data.geojson --required-column asset_id
```

Artifacts are written to `outputs/<run_id>/`:

- `qa_report.md`
- `issues.csv`
- `run_record.json`
- `summary.json`

## Demo case study

The repo includes a small Centreline Intersections demo package that shows GeoQA on a realistic geospatial QA workflow.

- Demo input: [centreline_intersections_sample.zip](demo/input/centreline_intersections_sample.zip)
- Sample report: [qa_report.md](demo/output/qa_report.md)
- Sample issues: [issues.csv](demo/output/issues.csv)
- Demo notes and Loom script: [demo_notes.md](demo/demo_notes.md)

Run the demo:

```bash
python app.py demo/input/centreline_intersections_sample.zip --output-dir demo/output
```

The committed sample output shows a `needs_review` result for a 50-feature Centreline sample. GeoQA flags duplicate point geometries and null-heavy elevation fields, then turns those findings into a readiness score, suggested fixes, and shareable report artifacts.

## Agent-assisted reports in V0.2

V0.2 adds an optional evidence-backed AI report layer on top of the deterministic QA engine.

The deterministic QA artifacts remain the source of truth. Every LLM-generated sentence must be grounded in:

- `summary.json`
- `issues.csv`
- `run_record.json`
- retrieved fix playbook text

See the release summary: [docs/v0.2_release_notes.md](docs/v0.2_release_notes.md)

### What V0.2 adds

- OpenAI-first LLM gateway
- Fake/static gateway for tests and offline demos
- Prompt registry
- Local RAG fix playbooks
- Agent report draft generation
- Report consistency validation
- Hallucination monitoring
- Human review and approval workflow
- Final AI report generation only after approval
- Minimal Streamlit interface

### V0.2 demo command

Copy and run:

```bash
python app.py demo/input/centreline_intersections_sample.zip --output-dir demo/output --agent-run --agent-task report --agent-max-steps 4 --llm-provider static --static-report-file demo/output/static_v4_report.md --approve-agent-report --reviewer-name "Demo Reviewer"
```

This path uses the bundled static gateway, so it works without an API key. Live OpenAI-backed generation is also supported by setting `OPENAI_API_KEY` and `GEOQA_LLM_MODEL` and using `--llm-provider openai`.

The agent layer supports:

- prompt selection with `--agent-prompt`
- review states in `review_status.json`: `draft_ready`, `blocked`, `rejected`, `approved`
- later review of an existing run with `--review-output-dir`

Approve an existing draft without regenerating it:

```bash
python app.py --review-output-dir demo/output --approve-agent-report --reviewer-name "Demo Reviewer" --review-notes "Approved after review"
```

Reject an existing draft:

```bash
python app.py --review-output-dir demo/output --reject-agent-report --reviewer-name "Demo Reviewer" --review-notes "Needs revision before approval"
```

### V0.2 artifacts

- Deterministic report: [demo/output/qa_report.md](demo/output/qa_report.md)
- Deterministic issues: [demo/output/issues.csv](demo/output/issues.csv)
- AI draft: [demo/output/agent_report_draft.md](demo/output/agent_report_draft.md)
- AI final report: [demo/output/agent_report.md](demo/output/agent_report.md)
- Consistency check: [demo/output/report_consistency.json](demo/output/report_consistency.json)
- Hallucination monitor: [demo/output/hallucination_check.json](demo/output/hallucination_check.json)
- Review status: [demo/output/review_status.json](demo/output/review_status.json)
- Review history: `review_history.jsonl` in each run folder

### GitHub preview

Deterministic report preview:

[See the report preview above](#geoqa-agent)

Issues CSV preview:

![GeoQA issues CSV preview](demo/screenshots/issues_csv_preview.png)

Terminal run preview:

![GeoQA terminal run preview](demo/screenshots/terminal_run.png)

### Product claim

GeoQA produces evidence-backed AI reports, not free-form AI summaries.

Run the minimal Streamlit UI:

```bash
streamlit run streamlit_app.py
```

The Streamlit app supports deterministic QA runs, static demo-mode draft generation, consistency and hallucination inspection, review actions, and artifact downloads in one page.

## Production run path in V2.1

V2.1 hardens the existing V2 workflow for single-host internal deployment.

### Runtime configuration

Use `.env.example` as the base configuration. The production config layer supports:

- `OPENAI_API_KEY`
- `GEOQA_LLM_MODEL`
- `GEOQA_OUTPUT_ROOT`
- `GEOQA_AGENT_REPORT_ENABLED`
- `GEOQA_OPENAI_TIMEOUT_SECONDS`
- `GEOQA_OPENAI_MAX_RETRIES`
- `GEOQA_OPENAI_RETRY_BACKOFF_SECONDS`

Validate runtime configuration before first use:

```bash
python app.py --diagnose-config
```

### Container deployment

Build and run the single-host deployment:

```bash
docker compose up --build
```

The default Streamlit endpoint is `http://localhost:8501`.

Persistent storage strategy:

- mount `./outputs` to preserve runtime artifacts
- keep `review_status.json` as the current review state
- keep `review_history.jsonl` as the append-only review audit trail

### Operations runbook

See [docs/v2.1_operations.md](docs/v2.1_operations.md) for build, env, storage, and retention guidance.



## V3 analyst workflow

V3 turns GeoQA into an analyst workflow product on top of the deterministic QA and evidence-backed agent report layers.

V3 adds:

- recent-run browsing through `run_index.jsonl`
- saved run comparisons with stable comparison keys
- deterministic fix-plan generation with playbook grounding
- handoff bundle export with completeness validation
- paged issue triage in Streamlit instead of full issue JSON dumps

### V3 full analyst CLI flow

```bash
python app.py demo/input/centreline_intersections_sample.zip --output-dir demo/output --agent-run --agent-task report --agent-max-steps 4 --llm-provider static --static-report-file demo/output/static_v4_report.md --reviewer-name "Demo Reviewer" --approve-agent-report
python app.py --review-output-dir demo/output --generate-fix-plan
python app.py --compare-run-dir demo/output_previous --target-run-dir demo/output
python app.py --review-output-dir demo/output --export-handoff-bundle
```

### V3 workflow artifacts

- `run_index.jsonl`
- `fix_plan.md`
- `fix_plan.json`
- `comparison_index.json`
- `comparisons/<comparison_key>/comparison_summary.json`
- `comparisons/<comparison_key>/comparison_report.md`
- `bundle_manifest.json`
- `handoff_bundle.zip`

## V4 real OpenAI agent runtime

See [docs/v4_release_notes.md](docs/v4_release_notes.md) for this release summary.

V4 upgrades GeoQA from draft generation into a real OpenAI-backed, tool-using analyst agent.

V4 adds:

- a bounded agent session runtime for `report`, `fix_plan`, and `handoff` tasks
- an internal GeoQA-only tool surface for evidence loading, issue paging, comparisons, remediation, and handoff export
- `agent_session.json` for session metadata and runtime state
- `agent_trace.json` for ordered tool calls and prompt context
- a first-class `Run Agent` workflow in Streamlit
- backward-compatible `--agent-report` support routed through the new `report` agent task
- V4 primary CLI path is `--agent-run --agent-task ...`; `--agent-report` is compatibility mode

### V4 agent CLI flow

```bash
python app.py demo/input/centreline_intersections_sample.zip --output-dir demo/output --agent-run --agent-task report --agent-max-steps 4 --llm-provider static --static-report-file demo/output/static_v4_report.md --approve-agent-report --reviewer-name "Demo Reviewer"
```

You can also run the new tasks against an existing reviewed run:

```bash
python app.py --review-output-dir demo/output --agent-run --agent-task fix_plan --llm-provider static --static-report-file demo/output/static_v4_report.md
python app.py --review-output-dir demo/output --export-handoff-bundle
```

### V4 agent artifacts

- `agent_session.json`
- `agent_trace.json`
- `agent_report_draft.md`
- `agent_report.json`
- `report_consistency.json`
- `hallucination_check.json`
- `review_status.json`
- `review_history.jsonl`
- `agent_report.md` only after approval

### V4 Streamlit flow

```bash
streamlit run streamlit_app.py
```

The Streamlit console now lets analysts:

- run deterministic QA
- run the agent for `report`, `fix_plan`, or `handoff`
- inspect session status, tool trace, and validation results
- review drafts and finalize approved reports
- compare runs, generate remediation, and export handoff bundles

## Checks in v1

- CRS presence and coordinate plausibility
- geometry validity, empties, duplicates, mixed types, overlaps, suspicious feature sizes
- required schema columns, null-heavy columns, duplicate feature IDs
- optional SQL Server compatibility checks
- optional linear reference checks

## Vercel API deployment phase

GeoQA now includes a Vercel Python API backend:

- [vercel.json](vercel.json)
- [api/index.py](api/index.py)

Available routes include:

- public: `/`, `/health`, `/config`
- authenticated: `/api/v1/runs`, `/api/v1/runs/{run_id}`, `/api/v1/runs/{run_id}/review`, `/api/v1/runs/{run_id}/artifacts`

Notes:

- `/api/v1/*` requires `x-api-key` when `GEOQA_API_KEY` is configured.
- Run processing follows `queued -> running -> completed|failed`.
- Streamlit remains the primary local/stateful operator console in this phase.

Deployment guide: [docs/vercel_deploy.md](docs/vercel_deploy.md)
