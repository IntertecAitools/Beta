"""Load Beta's dataset (docs/beta/Beta_PRISM_Demo_Dataset_1) through the PRISM IDP stack on this machine:

  1. bronze  NiFi (tools/nifi_bronze_flow.py, group "Beta bronze ingest") takes the CSV files from its inbox and
             puts them unchanged in Ozone, s3://warehouse/bronze/<table>/ (S3 gateway); with --bronze-direct the
             loader puts them itself (127.0.0.1:9878);
             Trino reads them as hive.beta_bronze.<table> (external, all VARCHAR).
  2. spark   tools/spark/beta_silver_transform.py runs in the beta-spark-master container (spark-submit): trim,
             empty to NULL, cast to the silver types of sql/prism_silver_ddl.sql, project display name.
             Its output lands in Ozone, s3://warehouse/staging/<table>/.
  3. silver  the dataset's own CREATE TABLE statements (Iceberg, with their partitioning), filled from staging
             by Trino (the Iceberg writer here: the Spark image carries no Iceberg runtime).
  4. gold    sql/prism_gold_views.sql, as written.
  5. check   rows: CSV file = bronze = Spark = silver, per table; written to <state>/prism_load.json.

A file whose name starts with "_" (the dataset's manifest and dictionary) is stored as dataset<name>, because
Hive skips folders that start with "_".

Usage: python -I tools/prism_load.py [--bronze-direct]   (needs beta-nifi unless --bronze-direct, beta-ozone-s3g, beta-spark-master and beta-trino; BETA_STACK_PREFIX changes the prefix; Trino on 127.0.0.1:8085)
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "backend"))
sys.path.insert(0, str(ROOT / "tools"))
from beta_demo.prism import Trino  # noqa: E402
import ozone_s3  # noqa: E402
import nifi_bronze_flow  # noqa: E402

DS = ROOT / "docs" / "beta" / "Beta_PRISM_Demo_Dataset_1"
SPARK = __import__("os").environ.get("BETA_STACK_PREFIX", "beta") + "-spark-master"
BUCKET = "warehouse"
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
SILVER_RE = re.compile(r"CREATE TABLE IF NOT EXISTS iceberg\.beta_silver\.(\w+)\s*\((.*?)\n\)\s*(WITH\s*\(.*\))?\s*$", re.S)


def sh(*args: str) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True, env=ENV).stdout


def table_name(stem: str) -> str:
    return "dataset" + stem if stem.startswith("_") else stem


def tables() -> dict[str, Path]:
    return {table_name(p.stem): p for p in sorted((DS / "data").rglob("*.csv"))}


def statements(path: Path) -> list[str]:
    text = "\n".join(l for l in path.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in text.split(";") if s.strip()]


def silver_ddl() -> dict[str, tuple[list[tuple[str, str]], str]]:
    """{table: ([(column, type)], WITH clause or "")} from the dataset's prism_silver_ddl.sql, one statement each."""
    out = {}
    for stmt in statements(DS / "sql" / "prism_silver_ddl.sql"):
        m = SILVER_RE.search(stmt)
        if not m:
            continue
        cols = []
        for line in m.group(2).splitlines():
            parts = line.strip().rstrip(",").split(None, 1)
            if len(parts) == 2:
                cols.append((parts[0], parts[1].strip()))
        out[m.group(1)] = (cols, m.group(3) or "")
    return out


def main() -> int:
    t0 = time.time()
    t = Trino()
    for _ in range(60):  # after a restart Trino answers /v1/info before it accepts queries
        try:
            t.query("SELECT 1")
            break
        except (RuntimeError, OSError):
            time.sleep(5)
    tabs, ddl = tables(), silver_ddl()
    # 1. Bronze: the files unchanged in Ozone.
    for key in ozone_s3.list_keys(BUCKET, "bronze/_"):
        if key.endswith(".csv"):
            ozone_s3.delete(BUCKET, key)
    if "--bronze-direct" in sys.argv:
        for name, p in tabs.items():
            ozone_s3.put(BUCKET, f"bronze/{name}/{name}.csv", p.read_bytes())
        ingest = {"files": len(tabs), "via": "loader"}
    else:
        nifi_bronze_flow.build()
        ingest = nifi_bronze_flow.ingest(tabs)
    print(f"bronze: {len(tabs)} files in s3://{BUCKET}/bronze/ via {ingest['via']}", flush=True)
    for s in ("beta_bronze", "beta_staging", "beta_silver", "beta_gold"):
        t.query(f"CREATE SCHEMA IF NOT EXISTS iceberg.{s}")
    heads, n_csv, n_bronze = {}, {}, {}
    for name, p in tabs.items():
        with open(p, newline="", encoding="utf-8") as f:
            r = csv.reader(f)
            heads[name] = next(r)
            n_csv[name] = sum(1 for _ in r)
        t.query(f"DROP TABLE IF EXISTS hive.beta_bronze.{name}")
        cols = ", ".join(f'"{c}" VARCHAR' for c in heads[name])
        t.query(f"CREATE TABLE hive.beta_bronze.{name} ({cols}) WITH (external_location = 's3://{BUCKET}/bronze/{name}/', "
                f"format = 'CSV', skip_header_line_count = 1)")
        n_bronze[name] = t.query(f"SELECT count(*) FROM hive.beta_bronze.{name}")[0][0]
    print(f"bronze: {len(tabs)} tables in hive.beta_bronze", flush=True)

    # 2. Spark: transform bronze into the silver shape.
    work = Path(tempfile.mkdtemp(prefix="prism_"))
    for name in ddl:
        if name in tabs:
            (work / "bronze" / name).mkdir(parents=True)
            shutil.copy(tabs[name], work / "bronze" / name / f"{name}.csv")
    (work / "schema.json").write_text(json.dumps({k: v[0] for k, v in ddl.items() if k in tabs}), encoding="utf-8")
    shutil.copy(ROOT / "tools" / "spark" / "beta_silver_transform.py", work / "beta_silver_transform.py")
    sh("docker", "exec", "-u", "0", SPARK, "sh", "-c", "rm -rf /tmp/prism && mkdir -p /tmp/prism")
    sh("docker", "cp", f"{work}/.", f"{SPARK}:/tmp/prism")
    sh("docker", "exec", "-u", "0", SPARK, "chmod", "-R", "a+rwX", "/tmp/prism")
    ts = time.time()
    log = sh("docker", "exec", SPARK, "/opt/spark/bin/spark-submit", "--master", "local[1]",
             "--driver-memory", "512m", "--conf", "spark.ui.enabled=false",
             "--conf", "spark.sql.shuffle.partitions=1", "--conf", "spark.default.parallelism=1", "/tmp/prism/beta_silver_transform.py",
             "/tmp/prism/bronze", "/tmp/prism/schema.json", "/tmp/prism/out")
    print("".join(l + "\n" for l in log.splitlines() if l.startswith("spark silver")), end="")
    print(f"spark: done in {time.time() - ts:.0f}s", flush=True)
    sh("docker", "cp", f"{SPARK}:/tmp/prism/out", str(work / "out"))
    spark = json.loads((work / "out" / "spark_report.json").read_text(encoding="utf-8"))
    spark_rows = {r["table"]: r for r in spark["tables"]}

    # 3. Staging in Ozone, then silver in Iceberg.
    for key in ozone_s3.list_keys(BUCKET, "staging/"):
        if not key.endswith("/"):
            ozone_s3.delete(BUCKET, key)
    n_silver = {}
    for name, (cols, with_clause) in ddl.items():
        if name not in spark_rows:
            continue
        part = next((work / "out" / name).glob("part-*"))
        ozone_s3.put(BUCKET, f"staging/{name}/{name}.txt", part.read_bytes())
        vc = ", ".join(f'"{c}" VARCHAR' for c, _ in cols)
        t.query(f"DROP TABLE IF EXISTS hive.beta_staging.{name}")
        t.query(f"CREATE TABLE hive.beta_staging.{name} ({vc}) WITH (external_location = 's3://{BUCKET}/staging/{name}/', "
                f"format = 'TEXTFILE', textfile_field_separator = U&'\\0001')")
        t.query(f"DROP TABLE IF EXISTS iceberg.beta_silver.{name}")
        spec = ", ".join(f'"{c}" {ty}' for c, ty in cols)
        t.query(f"CREATE TABLE iceberg.beta_silver.{name} ({spec}) {with_clause}")
        sel = ", ".join(f'"{c}"' if ty.upper() == "VARCHAR" else f'try_cast("{c}" AS {ty})' for c, ty in cols)
        t.query(f"INSERT INTO iceberg.beta_silver.{name} SELECT {sel} FROM hive.beta_staging.{name}")
        n_silver[name] = t.query(f"SELECT count(*) FROM iceberg.beta_silver.{name}")[0][0]
    shutil.rmtree(work, ignore_errors=True)
    print(f"silver: {len(n_silver)} Iceberg tables", flush=True)

    # 4. Gold.
    gold_ok, gold_err = [], []
    for stmt in statements(DS / "sql" / "prism_gold_views.sql"):
        m = re.search(r"VIEW\s+(\S+)", stmt)
        try:
            t.query(stmt)
            gold_ok.append(m.group(1) if m else "?")
        except Exception as e:  # report and go on: one bad view must not stop the others
            gold_err.append(dict(view=m.group(1) if m else "?", error=str(e)[:300]))

    # 5. Reconciliation.
    report = []
    for name in tabs:
        sp = spark_rows.get(name)
        row = dict(table=name, csv=n_csv[name], bronze=n_bronze[name],
                   spark=sp["rows_out"] if sp else None, silver=n_silver.get(name),
                   cast_failures=sum(sp["cast_failures"].values()) if sp else 0)
        row["ok"] = all(v == row["csv"] for v in (row["bronze"], row["spark"], row["silver"]) if v is not None)
        report.append(row)
        print(f"{name:34s} csv {row['csv']:6d}  bronze {row['bronze']:6d}  spark {row['spark'] if sp else '-':>6}"
              f"  silver {row['silver'] if row['silver'] is not None else '-':>6}  cast-fail {row['cast_failures']}")
    print(f"gold: {len(gold_ok)} views created; {len(gold_err)} failed")
    for e in gold_err:
        print("  FAILED", e["view"], e["error"])
    out = dict(loaded_at=time.strftime("%Y-%m-%d %H:%M"), seconds=round(time.time() - t0),
               spark=dict(app_id=spark["app_id"], master=spark["master"], version=spark["spark_version"],
                          tables=len(spark["tables"])),
               ingest=ingest, tables=report, gold_views=gold_ok, gold_errors=gold_err)
    state = Path(os.environ.get("BETA_STATE_DIR", ROOT / "app" / "state"))
    state.mkdir(parents=True, exist_ok=True)
    (state / "prism_load.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    bad = [r["table"] for r in report if not r["ok"]]
    print("reconciliation:", "all tables match" if not bad else f"MISMATCH in {bad}", f"({out['seconds']}s)")
    return 0 if not bad and not gold_err else 1


if __name__ == "__main__":
    sys.exit(main())
