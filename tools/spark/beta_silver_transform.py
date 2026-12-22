r"""PRISM silver transformation, run on the Spark cluster (spark-submit in idp-spark-master).

Input : the bronze CSV files, one folder per table (as landed in Ozone s3://warehouse/bronze/<table>/).
Schema: schema.json, {table: [[column, type], ...]} taken from the dataset's sql/prism_silver_ddl.sql.
Output: one cleaned file per table in <out>/<table>/ (\x01-separated text, \N for NULL), in the silver column
        order, values in the silver type's canonical text (ISO dates, true/false, plain numbers),
        plus <out>/spark_report.json.

Rules, per column, in this order:
  1. trim white space; an empty string becomes NULL;
  2. cast to the silver type (DATE, TIMESTAMP, BOOLEAN, BIGINT, INTEGER, DOUBLE, DECIMAL(p,s), VARCHAR);
     a value that does not cast is counted as a cast failure, kept as NULL, never guessed;
  3. project display values (the app's repository.display_projects applies the same): a project named
     "Sample tower <form> (Beta sample pack, ...)" becomes "<project_type> <form>" (both from the same row), a
     trailing "(sample pack)" is left out, consultant "(from Beta's sample pack)" becomes "Beta reference" and
     stage "Sample pack" becomes "Reference".
A silver column missing from the file becomes NULL. Rows are never dropped: silver rows = bronze rows.

Usage: spark-submit beta_silver_transform.py <bronze_dir> <schema.json> <out_dir>
"""
import json
import os
import re
import sys

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

NAME_RE = r"^Sample tower (.+?) \(Beta sample pack.*\)$"


def spark_type(t: str) -> str:
    t = t.strip().upper()
    if t.startswith("DECIMAL"):
        return t.replace(" ", "")
    return {"VARCHAR": "string", "BIGINT": "bigint", "INTEGER": "int", "DOUBLE": "double", "BOOLEAN": "boolean",
            "DATE": "date", "TIMESTAMP": "timestamp", "REAL": "float"}.get(re.sub(r"\(.*", "", t), "string")


def main(bronze: str, schema_path: str, out: str) -> None:
    spark = SparkSession.builder.appName("prism-beta-silver-transform").getOrCreate()
    schema = json.load(open(schema_path, encoding="utf-8"))
    report = []
    for table, cols in sorted(schema.items()):
        src = os.path.join(bronze, table)
        if not os.path.isdir(src):
            continue
        df = spark.read.option("header", True).option("inferSchema", False).option("multiLine", True) \
            .option("escape", '"').csv(src).cache()
        n_in = df.count()
        exprs = []
        for c, t in cols:
            st = spark_type(t)
            raw = F.nullif(F.trim(F.col(f"`{c}`")), F.lit("")) if c in df.columns else F.lit(None).cast("string")
            if st == "boolean":
                typed = F.lower(raw).cast("boolean")
            elif st in ("bigint", "int"):
                typed = raw.cast("double").cast(st)
            else:
                typed = raw.cast(st)
            exprs.append(typed.alias(c))
        clean = df.select(*exprs)
        if table == "erp_project" and "project_name" in clean.columns and "project_type" in clean.columns:
            clean = clean.withColumn("project_name", F.when(
                F.col("project_name").rlike(NAME_RE),
                F.concat_ws(" ", F.col("project_type"), F.regexp_extract("project_name", NAME_RE, 1)),
            ).otherwise(F.regexp_replace("project_name", r"\s*\(sample pack\)$", "")))
            for col, old, new in (("consultant", "(from Beta's sample pack)", "Beta reference"), ("stage", "Sample pack", "Reference")):
                if col in clean.columns:
                    clean = clean.withColumn(col, F.when(F.col(col) == old, F.lit(new)).otherwise(F.col(col)))
        fail_row = df.select(*[
            F.sum(F.when(F.nullif(F.trim(F.col(f"`{c}`")), F.lit("")).isNotNull()
                         & (F.lower(F.trim(F.col(f"`{c}`"))).cast("boolean") if spark_type(t) == "boolean" else
                            F.trim(F.col(f"`{c}`")).cast("double").cast(spark_type(t)) if spark_type(t) in ("bigint", "int") else
                            F.trim(F.col(f"`{c}`")).cast(spark_type(t))).isNull(), 1).otherwise(0)).alias(c)
            for c, t in cols if c in df.columns]).first() if n_in else None
        cast_failures = {k: int(v) for k, v in (fail_row.asDict().items() if fail_row else []) if v}
        out_df = clean.select(*[F.col(c).cast("string").alias(c) for c in clean.columns])
        # Staging layout read by Trino as TEXTFILE: \x01 between fields, no quoting, \N for NULL, no header.
        out_df.coalesce(1).write.mode("overwrite").option("sep", "\u0001").option("quote", "\u0000") \
            .option("nullValue", "\\N").option("header", False).csv(os.path.join(out, table))
        n_out = n_in  # a select of every row: nothing is filtered (checked again in Trino, silver = bronze)
        df.unpersist()
        report.append(dict(table=table, rows_in=n_in, rows_out=n_out, columns=len(cols), cast_failures=cast_failures))
        print(f"spark silver {table}: {n_in} -> {n_out} rows, cast failures {sum(cast_failures.values())}")
    with open(os.path.join(out, "spark_report.json"), "w", encoding="utf-8") as f:
        json.dump(dict(app_id=spark.sparkContext.applicationId, master=spark.sparkContext.master,
                       spark_version=spark.version, tables=report), f, indent=1)
    spark.stop()


if __name__ == "__main__":
    main(*sys.argv[1:4])
