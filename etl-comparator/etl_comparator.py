#!/usr/bin/env python3
"""
ETL Comparator - High-Performance Source vs Target Data Comparison Tool.

Designed for comparing millions of records (GB-scale CSV/TSV/Parquet files)
from ETL pipelines. Uses DuckDB for blazing-fast, memory-efficient analytics
and generates comprehensive Excel dashboard reports.

Engine: DuckDB (in-process OLAP database, handles billions of rows)
Report: XlsxWriter (rich formatting, charts, conditional formatting)

Usage:
    python etl_comparator.py source.csv target.csv -k id -o report.xlsx
    python etl_comparator.py source.csv target.csv -k "id,date" --delimiter "|"
    python etl_comparator.py source.parquet target.parquet -k customer_id
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import duckdb
except ImportError:
    print("ERROR: duckdb is required. Install: pip install duckdb")
    sys.exit(1)

try:
    import xlsxwriter
except ImportError:
    print("ERROR: XlsxWriter is required. Install: pip install XlsxWriter")
    sys.exit(1)


# ── Helpers ───────────────────────────────────────────────────────────────────

def human_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def elapsed_str(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    m, s = divmod(seconds, 60)
    return f"{int(m)}m {s:.1f}s"


def safe_col(name: str) -> str:
    """Wrap column name for SQL safety."""
    return f'"{name}"'


# ── Core Comparison Engine ────────────────────────────────────────────────────

class ETLComparator:
    """High-performance ETL data comparator using DuckDB."""

    def __init__(self, source_path: str, target_path: str, key_columns: list[str],
                 delimiter: str = ",", sample_limit: int = 100,
                 source_label: str = "Source", target_label: str = "Target"):
        self.source_path = source_path
        self.target_path = target_path
        self.key_columns = key_columns
        self.delimiter = delimiter
        self.sample_limit = sample_limit
        self.source_label = source_label
        self.target_label = target_label
        self.results = {}
        self.timings = {}

        self.con = duckdb.connect(":memory:")
        # Set memory limit to 80% of available RAM for safety
        self.con.execute("SET memory_limit='4GB'")
        self.con.execute("SET threads TO 4")

    def _read_table_sql(self, path: str, alias: str):
        """Generate SQL to read a file based on extension."""
        ext = Path(path).suffix.lower()
        if ext in (".csv", ".tsv", ".txt", ".dat"):
            delim = "\\t" if ext == ".tsv" else self.delimiter
            return (
                f"CREATE OR REPLACE TABLE {alias} AS "
                f"SELECT * FROM read_csv('{path}', "
                f"delim='{delim}', header=true, auto_detect=true, "
                f"sample_size=100000, ignore_errors=true, parallel=true)"
            )
        elif ext in (".parquet", ".pq"):
            return (
                f"CREATE OR REPLACE TABLE {alias} AS "
                f"SELECT * FROM read_parquet('{path}')"
            )
        else:
            # Default to CSV
            return (
                f"CREATE OR REPLACE TABLE {alias} AS "
                f"SELECT * FROM read_csv('{path}', "
                f"delim='{self.delimiter}', header=true, auto_detect=true, "
                f"sample_size=100000, ignore_errors=true, parallel=true)"
            )

    def load_data(self):
        """Load source and target files into DuckDB."""
        print(f"Loading {self.source_label}: {self.source_path}")
        t0 = time.time()
        self.con.execute(self._read_table_sql(self.source_path, "source_tbl"))
        self.timings["load_source"] = time.time() - t0

        print(f"Loading {self.target_label}: {self.target_path}")
        t0 = time.time()
        self.con.execute(self._read_table_sql(self.target_path, "target_tbl"))
        self.timings["load_target"] = time.time() - t0

        # Get column info
        src_cols = self.con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name='source_tbl' ORDER BY ordinal_position"
        ).fetchall()
        tgt_cols = self.con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name='target_tbl' ORDER BY ordinal_position"
        ).fetchall()

        self.src_columns = {name: dtype for name, dtype in src_cols}
        self.tgt_columns = {name: dtype for name, dtype in tgt_cols}
        self.src_col_order = [name for name, _ in src_cols]
        self.tgt_col_order = [name for name, _ in tgt_cols]

        # Validate key columns exist
        all_src = set(self.src_columns.keys())
        all_tgt = set(self.tgt_columns.keys())
        for k in self.key_columns:
            if k not in all_src:
                print(f"ERROR: Key column '{k}' not found in {self.source_label}. "
                      f"Available: {', '.join(sorted(all_src))}")
                sys.exit(1)
            if k not in all_tgt:
                print(f"ERROR: Key column '{k}' not found in {self.target_label}. "
                      f"Available: {', '.join(sorted(all_tgt))}")
                sys.exit(1)

        # Common columns (excluding keys for comparison)
        self.common_columns = [c for c in self.src_col_order
                               if c in self.tgt_columns and c not in self.key_columns]

        print(f"  {self.source_label}: loaded in {elapsed_str(self.timings['load_source'])}")
        print(f"  {self.target_label}: loaded in {elapsed_str(self.timings['load_target'])}")

    def run_all_comparisons(self):
        """Run every comparison analysis."""
        steps = [
            ("Row Counts", self._compare_row_counts),
            ("Schema Comparison", self._compare_schema),
            ("Duplicate Analysis", self._analyze_duplicates),
            ("Null Analysis", self._analyze_nulls),
            ("Key Matching", self._match_keys),
            ("Value Comparison", self._compare_values),
            ("Numeric Statistics", self._compare_numeric_stats),
            ("Value Distributions", self._compare_distributions),
            ("Data Quality", self._analyze_data_quality),
        ]

        total_start = time.time()
        for i, (name, func) in enumerate(steps, 1):
            print(f"  [{i}/{len(steps)}] {name}...", end=" ", flush=True)
            t0 = time.time()
            func()
            dt = time.time() - t0
            self.timings[name] = dt
            print(f"({elapsed_str(dt)})")

        self.timings["total_comparison"] = time.time() - total_start

    def _compare_row_counts(self):
        src_count = self.con.execute("SELECT COUNT(*) FROM source_tbl").fetchone()[0]
        tgt_count = self.con.execute("SELECT COUNT(*) FROM target_tbl").fetchone()[0]
        diff = tgt_count - src_count
        pct = (diff / src_count * 100) if src_count > 0 else 0
        self.results["row_counts"] = {
            "source": src_count, "target": tgt_count,
            "difference": diff, "pct_change": pct,
            "match": src_count == tgt_count
        }

    def _compare_schema(self):
        src_set = set(self.src_columns.keys())
        tgt_set = set(self.tgt_columns.keys())

        only_source = sorted(src_set - tgt_set)
        only_target = sorted(tgt_set - src_set)
        common = sorted(src_set & tgt_set)

        # Column order comparison
        src_common_order = [c for c in self.src_col_order if c in tgt_set]
        tgt_common_order = [c for c in self.tgt_col_order if c in src_set]
        order_match = src_common_order == tgt_common_order

        # Data type comparison for common columns
        type_mismatches = []
        for col in common:
            if self.src_columns[col] != self.tgt_columns[col]:
                type_mismatches.append({
                    "column": col,
                    "source_type": self.src_columns[col],
                    "target_type": self.tgt_columns[col]
                })

        self.results["schema"] = {
            "source_col_count": len(src_set),
            "target_col_count": len(tgt_set),
            "common_columns": common,
            "only_in_source": only_source,
            "only_in_target": only_target,
            "type_mismatches": type_mismatches,
            "column_order_match": order_match,
            "source_order": self.src_col_order,
            "target_order": self.tgt_col_order,
        }

    def _analyze_duplicates(self):
        key_expr = ", ".join(safe_col(k) for k in self.key_columns)

        src_dupes = self.con.execute(f"""
            SELECT {key_expr}, COUNT(*) as cnt
            FROM source_tbl
            GROUP BY {key_expr}
            HAVING COUNT(*) > 1
            ORDER BY cnt DESC
            LIMIT {self.sample_limit}
        """).fetchall()

        tgt_dupes = self.con.execute(f"""
            SELECT {key_expr}, COUNT(*) as cnt
            FROM target_tbl
            GROUP BY {key_expr}
            HAVING COUNT(*) > 1
            ORDER BY cnt DESC
            LIMIT {self.sample_limit}
        """).fetchall()

        src_total_dupes = self.con.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT {key_expr} FROM source_tbl
                GROUP BY {key_expr} HAVING COUNT(*) > 1
            )
        """).fetchone()[0]

        tgt_total_dupes = self.con.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT {key_expr} FROM target_tbl
                GROUP BY {key_expr} HAVING COUNT(*) > 1
            )
        """).fetchone()[0]

        self.results["duplicates"] = {
            "source_duplicate_keys": src_total_dupes,
            "target_duplicate_keys": tgt_total_dupes,
            "source_samples": src_dupes,
            "target_samples": tgt_dupes,
            "key_columns": self.key_columns,
        }

    def _analyze_nulls(self):
        null_data = []
        for col in self.src_col_order:
            src_nulls = self.con.execute(
                f"SELECT COUNT(*) FROM source_tbl WHERE {safe_col(col)} IS NULL"
            ).fetchone()[0]
            src_total = self.results["row_counts"]["source"]
            src_pct = (src_nulls / src_total * 100) if src_total > 0 else 0

            if col in self.tgt_columns:
                tgt_nulls = self.con.execute(
                    f"SELECT COUNT(*) FROM target_tbl WHERE {safe_col(col)} IS NULL"
                ).fetchone()[0]
                tgt_total = self.results["row_counts"]["target"]
                tgt_pct = (tgt_nulls / tgt_total * 100) if tgt_total > 0 else 0
            else:
                tgt_nulls = "N/A"
                tgt_pct = "N/A"

            null_data.append({
                "column": col,
                "source_nulls": src_nulls, "source_pct": src_pct,
                "target_nulls": tgt_nulls, "target_pct": tgt_pct,
            })

        # Also check target-only columns
        for col in self.tgt_col_order:
            if col not in self.src_columns:
                tgt_nulls = self.con.execute(
                    f"SELECT COUNT(*) FROM target_tbl WHERE {safe_col(col)} IS NULL"
                ).fetchone()[0]
                tgt_total = self.results["row_counts"]["target"]
                tgt_pct = (tgt_nulls / tgt_total * 100) if tgt_total > 0 else 0
                null_data.append({
                    "column": col,
                    "source_nulls": "N/A", "source_pct": "N/A",
                    "target_nulls": tgt_nulls, "target_pct": tgt_pct,
                })

        self.results["nulls"] = null_data

    def _match_keys(self):
        key_expr = ", ".join(safe_col(k) for k in self.key_columns)

        # Matched keys (in both)
        matched = self.con.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT {key_expr} FROM source_tbl
                INTERSECT
                SELECT {key_expr} FROM target_tbl
            )
        """).fetchone()[0]

        # Source-only keys
        src_only_count = self.con.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT {key_expr} FROM source_tbl
                EXCEPT
                SELECT {key_expr} FROM target_tbl
            )
        """).fetchone()[0]

        # Target-only keys
        tgt_only_count = self.con.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT {key_expr} FROM target_tbl
                EXCEPT
                SELECT {key_expr} FROM source_tbl
            )
        """).fetchone()[0]

        # Sample source-only records
        src_only_cols = ", ".join(safe_col(c) for c in self.src_col_order[:20])
        src_only_samples = self.con.execute(f"""
            SELECT {src_only_cols} FROM source_tbl
            WHERE ({key_expr}) IN (
                SELECT {key_expr} FROM source_tbl
                EXCEPT
                SELECT {key_expr} FROM target_tbl
            )
            LIMIT {self.sample_limit}
        """).fetchall()

        # Sample target-only records
        tgt_only_cols = ", ".join(safe_col(c) for c in self.tgt_col_order[:20])
        tgt_only_samples = self.con.execute(f"""
            SELECT {tgt_only_cols} FROM target_tbl
            WHERE ({key_expr}) IN (
                SELECT {key_expr} FROM target_tbl
                EXCEPT
                SELECT {key_expr} FROM source_tbl
            )
            LIMIT {self.sample_limit}
        """).fetchall()

        self.results["key_matching"] = {
            "matched_keys": matched,
            "source_only_keys": src_only_count,
            "target_only_keys": tgt_only_count,
            "source_only_columns": self.src_col_order[:20],
            "target_only_columns": self.tgt_col_order[:20],
            "source_only_samples": src_only_samples,
            "target_only_samples": tgt_only_samples,
        }

    def _compare_values(self):
        """Column-by-column value comparison for matched records."""
        if not self.common_columns:
            self.results["value_comparison"] = {"columns": [], "mismatch_samples": []}
            return

        key_expr = ", ".join(safe_col(k) for k in self.key_columns)
        key_join = " AND ".join(
            f"s.{safe_col(k)} = t.{safe_col(k)}" for k in self.key_columns
        )

        column_mismatches = []
        mismatch_samples = []

        for col in self.common_columns:
            sc = safe_col(col)

            # Count mismatches (where both are non-null but different, or one is null)
            mismatch_count = self.con.execute(f"""
                SELECT COUNT(*) FROM source_tbl s
                INNER JOIN target_tbl t ON {key_join}
                WHERE (s.{sc} IS DISTINCT FROM t.{sc})
            """).fetchone()[0]

            matched_keys = self.results["key_matching"]["matched_keys"]
            match_pct = ((matched_keys - mismatch_count) / matched_keys * 100) if matched_keys > 0 else 100

            column_mismatches.append({
                "column": col,
                "mismatch_count": mismatch_count,
                "match_pct": match_pct,
                "source_type": self.src_columns.get(col, "?"),
                "target_type": self.tgt_columns.get(col, "?"),
            })

            # Collect sample mismatches for this column
            if mismatch_count > 0:
                key_select_s = ", ".join(f"s.{safe_col(k)} AS {safe_col(k)}" for k in self.key_columns)
                samples = self.con.execute(f"""
                    SELECT {key_select_s},
                           CAST(s.{sc} AS VARCHAR) AS source_value,
                           CAST(t.{sc} AS VARCHAR) AS target_value
                    FROM source_tbl s
                    INNER JOIN target_tbl t ON {key_join}
                    WHERE s.{sc} IS DISTINCT FROM t.{sc}
                    LIMIT 20
                """).fetchall()

                for row in samples:
                    keys_dict = {k: row[i] for i, k in enumerate(self.key_columns)}
                    mismatch_samples.append({
                        "column": col,
                        "keys": keys_dict,
                        "source_value": row[-2],
                        "target_value": row[-1],
                    })

        # Sort by mismatch count descending
        column_mismatches.sort(key=lambda x: x["mismatch_count"], reverse=True)

        # Count fully matching records (all common columns match)
        if self.common_columns:
            all_match_conditions = " AND ".join(
                f"s.{safe_col(c)} IS NOT DISTINCT FROM t.{safe_col(c)}"
                for c in self.common_columns
            )
            fully_matched = self.con.execute(f"""
                SELECT COUNT(*) FROM source_tbl s
                INNER JOIN target_tbl t ON {key_join}
                WHERE {all_match_conditions}
            """).fetchone()[0]
        else:
            fully_matched = self.results["key_matching"]["matched_keys"]

        self.results["value_comparison"] = {
            "columns": column_mismatches,
            "mismatch_samples": mismatch_samples,
            "fully_matched_records": fully_matched,
            "total_matched_keys": self.results["key_matching"]["matched_keys"],
        }

    def _compare_numeric_stats(self):
        """Compare statistical summaries for numeric columns."""
        stats = []
        for col in self.common_columns:
            src_type = self.src_columns.get(col, "")
            tgt_type = self.tgt_columns.get(col, "")

            # Check if numeric in both
            numeric_types = ("INTEGER", "BIGINT", "DOUBLE", "FLOAT", "DECIMAL",
                             "SMALLINT", "TINYINT", "HUGEINT", "NUMERIC", "REAL")
            src_is_numeric = any(t in src_type.upper() for t in numeric_types)
            tgt_is_numeric = any(t in tgt_type.upper() for t in numeric_types)

            if not (src_is_numeric and tgt_is_numeric):
                continue

            sc = safe_col(col)
            try:
                src_stats = self.con.execute(f"""
                    SELECT COUNT({sc}), MIN({sc}), MAX({sc}),
                           AVG({sc}), STDDEV_SAMP({sc}),
                           MEDIAN({sc}),
                           PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY {sc}),
                           PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY {sc}),
                           SUM({sc})
                    FROM source_tbl
                """).fetchone()

                tgt_stats = self.con.execute(f"""
                    SELECT COUNT({sc}), MIN({sc}), MAX({sc}),
                           AVG({sc}), STDDEV_SAMP({sc}),
                           MEDIAN({sc}),
                           PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY {sc}),
                           PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY {sc}),
                           SUM({sc})
                    FROM target_tbl
                """).fetchone()

                stat_names = ["count", "min", "max", "mean", "stddev",
                              "median", "p25", "p75", "sum"]
                row = {"column": col}
                for i, sn in enumerate(stat_names):
                    row[f"source_{sn}"] = src_stats[i]
                    row[f"target_{sn}"] = tgt_stats[i]
                    # Compute difference
                    if src_stats[i] is not None and tgt_stats[i] is not None:
                        try:
                            row[f"diff_{sn}"] = float(tgt_stats[i]) - float(src_stats[i])
                        except (TypeError, ValueError):
                            row[f"diff_{sn}"] = None
                    else:
                        row[f"diff_{sn}"] = None
                stats.append(row)
            except Exception:
                continue

        self.results["numeric_stats"] = stats

    def _compare_distributions(self):
        """Compare value frequency distributions for low-cardinality columns."""
        distributions = []

        for col in self.common_columns:
            sc = safe_col(col)

            # Check cardinality
            src_card = self.con.execute(
                f"SELECT COUNT(DISTINCT {sc}) FROM source_tbl"
            ).fetchone()[0]
            tgt_card = self.con.execute(
                f"SELECT COUNT(DISTINCT {sc}) FROM target_tbl"
            ).fetchone()[0]

            # Only show distribution for columns with <= 50 distinct values
            if src_card > 50 and tgt_card > 50:
                distributions.append({
                    "column": col,
                    "source_cardinality": src_card,
                    "target_cardinality": tgt_card,
                    "distribution": None,  # Too many values
                })
                continue

            # Get frequency distribution
            src_dist = self.con.execute(f"""
                SELECT CAST({sc} AS VARCHAR) AS val, COUNT(*) AS cnt
                FROM source_tbl
                GROUP BY {sc}
                ORDER BY cnt DESC
                LIMIT 50
            """).fetchall()

            tgt_dist = self.con.execute(f"""
                SELECT CAST({sc} AS VARCHAR) AS val, COUNT(*) AS cnt
                FROM target_tbl
                GROUP BY {sc}
                ORDER BY cnt DESC
                LIMIT 50
            """).fetchall()

            src_dict = {str(v): c for v, c in src_dist}
            tgt_dict = {str(v): c for v, c in tgt_dist}
            all_vals = sorted(set(src_dict.keys()) | set(tgt_dict.keys()))

            dist_rows = []
            for v in all_vals:
                sc_cnt = src_dict.get(v, 0)
                tc_cnt = tgt_dict.get(v, 0)
                dist_rows.append({
                    "value": v,
                    "source_count": sc_cnt,
                    "target_count": tc_cnt,
                    "difference": tc_cnt - sc_cnt,
                })

            distributions.append({
                "column": col,
                "source_cardinality": src_card,
                "target_cardinality": tgt_card,
                "distribution": dist_rows,
            })

        self.results["distributions"] = distributions

    def _analyze_data_quality(self):
        """Analyze data quality metrics for both source and target."""
        quality = []

        for tbl, label, col_list in [
            ("source_tbl", self.source_label, self.src_col_order),
            ("target_tbl", self.target_label, self.tgt_col_order)
        ]:
            total_rows = self.con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]

            for col in col_list:
                sc = safe_col(col)

                # Null count
                null_count = self.con.execute(
                    f"SELECT COUNT(*) FROM {tbl} WHERE {sc} IS NULL"
                ).fetchone()[0]

                # Distinct count
                distinct_count = self.con.execute(
                    f"SELECT COUNT(DISTINCT {sc}) FROM {tbl}"
                ).fetchone()[0]

                # Empty string count (for text columns)
                try:
                    empty_count = self.con.execute(
                        f"SELECT COUNT(*) FROM {tbl} WHERE CAST({sc} AS VARCHAR) = ''"
                    ).fetchone()[0]
                except Exception:
                    empty_count = 0

                # Completeness
                completeness = ((total_rows - null_count) / total_rows * 100) if total_rows > 0 else 100

                # Uniqueness
                non_null = total_rows - null_count
                uniqueness = (distinct_count / non_null * 100) if non_null > 0 else 100

                quality.append({
                    "dataset": label,
                    "column": col,
                    "total_rows": total_rows,
                    "null_count": null_count,
                    "null_pct": (null_count / total_rows * 100) if total_rows > 0 else 0,
                    "distinct_count": distinct_count,
                    "empty_count": empty_count,
                    "completeness": completeness,
                    "uniqueness": uniqueness,
                })

        self.results["data_quality"] = quality

    def close(self):
        self.con.close()


# ── Excel Report Generator ───────────────────────────────────────────────────

class ExcelReportGenerator:
    """Generate rich Excel dashboard from comparison results."""

    # Color palette
    COLORS = {
        "header_bg": "#1F4E79",
        "header_font": "#FFFFFF",
        "pass_bg": "#C6EFCE",
        "pass_font": "#006100",
        "fail_bg": "#FFC7CE",
        "fail_font": "#9C0006",
        "warn_bg": "#FFEB9C",
        "warn_font": "#9C5700",
        "alt_row": "#F2F7FB",
        "border": "#B4C6E7",
        "title_bg": "#2E75B6",
        "section_bg": "#D6E4F0",
        "kpi_bg": "#E2EFDA",
    }

    def __init__(self, output_path: str, results: dict, timings: dict,
                 source_path: str, target_path: str,
                 source_label: str, target_label: str, key_columns: list[str]):
        self.output_path = output_path
        self.results = results
        self.timings = timings
        self.source_path = source_path
        self.target_path = target_path
        self.source_label = source_label
        self.target_label = target_label
        self.key_columns = key_columns

        self.wb = xlsxwriter.Workbook(output_path, {"constant_memory": False})
        self._init_formats()

    def _init_formats(self):
        C = self.COLORS
        self.fmt = {}

        self.fmt["title"] = self.wb.add_format({
            "bold": True, "font_size": 18, "font_color": C["header_font"],
            "bg_color": C["title_bg"], "align": "left", "valign": "vcenter",
            "border": 1, "border_color": C["border"],
        })
        self.fmt["subtitle"] = self.wb.add_format({
            "bold": True, "font_size": 12, "font_color": "#333333",
            "bottom": 1, "bottom_color": C["border"],
        })
        self.fmt["header"] = self.wb.add_format({
            "bold": True, "font_size": 10, "font_color": C["header_font"],
            "bg_color": C["header_bg"], "border": 1, "border_color": C["border"],
            "text_wrap": True, "align": "center", "valign": "vcenter",
        })
        self.fmt["cell"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "valign": "vcenter",
        })
        self.fmt["cell_num"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "num_format": "#,##0", "valign": "vcenter",
        })
        self.fmt["cell_pct"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "num_format": "0.00%", "valign": "vcenter",
        })
        self.fmt["cell_pct_display"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "num_format": "0.00", "valign": "vcenter",
        })
        self.fmt["cell_float"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "num_format": "#,##0.00", "valign": "vcenter",
        })
        self.fmt["cell_alt"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "bg_color": C["alt_row"], "valign": "vcenter",
        })
        self.fmt["cell_num_alt"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "num_format": "#,##0", "bg_color": C["alt_row"], "valign": "vcenter",
        })
        self.fmt["pass"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "bg_color": C["pass_bg"], "font_color": C["pass_font"],
            "bold": True, "align": "center", "valign": "vcenter",
        })
        self.fmt["fail"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "bg_color": C["fail_bg"], "font_color": C["fail_font"],
            "bold": True, "align": "center", "valign": "vcenter",
        })
        self.fmt["warn"] = self.wb.add_format({
            "font_size": 10, "border": 1, "border_color": C["border"],
            "bg_color": C["warn_bg"], "font_color": C["warn_font"],
            "bold": True, "align": "center", "valign": "vcenter",
        })
        self.fmt["kpi_label"] = self.wb.add_format({
            "font_size": 11, "bold": True, "border": 1,
            "border_color": C["border"], "bg_color": C["section_bg"],
            "valign": "vcenter",
        })
        self.fmt["kpi_value"] = self.wb.add_format({
            "font_size": 14, "bold": True, "border": 1,
            "border_color": C["border"], "bg_color": C["kpi_bg"],
            "num_format": "#,##0", "align": "center", "valign": "vcenter",
        })
        self.fmt["section"] = self.wb.add_format({
            "bold": True, "font_size": 12, "font_color": C["header_bg"],
            "bottom": 2, "bottom_color": C["header_bg"],
        })
        self.fmt["meta"] = self.wb.add_format({
            "font_size": 10, "font_color": "#666666", "valign": "vcenter",
        })

    def generate(self):
        """Generate all report sheets."""
        self._write_summary_dashboard()
        self._write_schema_comparison()
        self._write_row_key_analysis()
        self._write_value_mismatches()
        self._write_null_analysis()
        self._write_duplicate_analysis()
        self._write_numeric_statistics()
        self._write_distributions()
        self._write_data_quality()

        self.wb.close()
        size = os.path.getsize(self.output_path)
        print(f"\nReport saved: {self.output_path} ({human_size(size)})")

    def _write_title(self, ws, title: str, row: int = 0) -> int:
        ws.merge_range(row, 0, row, 7, title, self.fmt["title"])
        ws.set_row(row, 35)
        return row + 1

    def _write_section(self, ws, title: str, row: int) -> int:
        ws.merge_range(row, 0, row, 7, title, self.fmt["section"])
        return row + 1

    def _write_headers(self, ws, headers: list, row: int) -> int:
        for i, h in enumerate(headers):
            ws.write(row, i, h, self.fmt["header"])
        return row + 1

    def _auto_width(self, ws, headers, data_rows, col_offset=0):
        """Auto-fit column widths."""
        for i, h in enumerate(headers):
            max_len = len(str(h))
            for row in data_rows:
                if i < len(row):
                    max_len = max(max_len, len(str(row[i] if row[i] is not None else "")))
            ws.set_column(col_offset + i, col_offset + i, min(max_len + 3, 40))

    # ── Sheet: Executive Summary Dashboard ───────────────────────────────────

    def _write_summary_dashboard(self):
        ws = self.wb.add_worksheet("Executive Summary")
        ws.hide_gridlines(2)
        ws.set_tab_color(self.COLORS["title_bg"])

        row = self._write_title(ws, "ETL Comparison Dashboard")
        row += 1

        # Metadata
        meta = [
            (f"{self.source_label} File:", self.source_path),
            (f"{self.target_label} File:", self.target_path),
            ("Key Column(s):", ", ".join(self.key_columns)),
            ("Report Generated:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            ("Total Analysis Time:", elapsed_str(self.timings.get("total_comparison", 0))),
        ]
        for label, val in meta:
            ws.write(row, 0, label, self.fmt["kpi_label"])
            ws.merge_range(row, 1, row, 3, str(val), self.fmt["cell"])
            row += 1
        row += 1

        # KPI Cards
        row = self._write_section(ws, "Key Metrics", row)
        row += 1

        rc = self.results["row_counts"]
        km = self.results["key_matching"]
        vc = self.results["value_comparison"]

        kpis = [
            (f"{self.source_label} Rows", rc["source"]),
            (f"{self.target_label} Rows", rc["target"]),
            ("Row Difference", rc["difference"]),
            ("Matched Keys", km["matched_keys"]),
            (f"Only in {self.source_label}", km["source_only_keys"]),
            (f"Only in {self.target_label}", km["target_only_keys"]),
            ("Fully Matching Records", vc.get("fully_matched_records", "N/A")),
            ("Total Matched Keys", vc.get("total_matched_keys", "N/A")),
        ]

        for i, (label, value) in enumerate(kpis):
            c = (i % 4) * 2
            r = row + (i // 4) * 2
            ws.write(r, c, label, self.fmt["kpi_label"])
            ws.write(r + 1, c, value if value != "N/A" else value, self.fmt["kpi_value"])
            ws.set_column(c, c, 22)
            ws.set_column(c + 1, c + 1, 2)

        row += (len(kpis) // 4 + 1) * 2 + 1

        # Overall Health Assessment
        row = self._write_section(ws, "Comparison Health Checks", row)
        row += 1

        checks_headers = ["Check", "Status", "Details"]
        row = self._write_headers(ws, checks_headers, row)

        schema = self.results["schema"]
        dupes = self.results["duplicates"]
        match_rate = (vc.get("fully_matched_records", 0) / km["matched_keys"] * 100) if km["matched_keys"] > 0 else 0

        checks = [
            ("Row Count Match",
             "PASS" if rc["match"] else "FAIL",
             f"{self.source_label}: {rc['source']:,} | {self.target_label}: {rc['target']:,} | Diff: {rc['difference']:+,}"),
            ("Schema Match",
             "PASS" if not schema["only_in_source"] and not schema["only_in_target"] else "FAIL",
             f"Only in {self.source_label}: {len(schema['only_in_source'])} | Only in {self.target_label}: {len(schema['only_in_target'])}"),
            ("Data Type Consistency",
             "PASS" if not schema["type_mismatches"] else "WARN",
             f"{len(schema['type_mismatches'])} type mismatch(es)" if schema["type_mismatches"] else "All types match"),
            ("Column Order",
             "PASS" if schema["column_order_match"] else "WARN",
             "Column order matches" if schema["column_order_match"] else "Column order differs"),
            ("No Duplicate Keys ({})".format(self.source_label),
             "PASS" if dupes["source_duplicate_keys"] == 0 else "WARN",
             f"{dupes['source_duplicate_keys']:,} duplicate key groups"),
            ("No Duplicate Keys ({})".format(self.target_label),
             "PASS" if dupes["target_duplicate_keys"] == 0 else "WARN",
             f"{dupes['target_duplicate_keys']:,} duplicate key groups"),
            ("Key Coverage",
             "PASS" if km["source_only_keys"] == 0 and km["target_only_keys"] == 0 else "FAIL",
             f"Matched: {km['matched_keys']:,} | {self.source_label}-only: {km['source_only_keys']:,} | {self.target_label}-only: {km['target_only_keys']:,}"),
            ("Value Match Rate",
             "PASS" if match_rate >= 99.9 else ("WARN" if match_rate >= 95 else "FAIL"),
             f"{match_rate:.2f}% of matched records have identical values"),
        ]

        for check_name, status, details in checks:
            status_fmt = self.fmt["pass"] if status == "PASS" else (
                self.fmt["fail"] if status == "FAIL" else self.fmt["warn"]
            )
            ws.write(row, 0, check_name, self.fmt["cell"])
            ws.write(row, 1, status, status_fmt)
            ws.write(row, 2, details, self.fmt["cell"])
            row += 1

        ws.set_column(0, 0, 35)
        ws.set_column(1, 1, 10)
        ws.set_column(2, 2, 70)

        row += 2

        # Column-level mismatch summary
        row = self._write_section(ws, "Column Mismatch Summary (Top Issues)", row)
        row += 1
        col_headers = ["Column", "Mismatches", "Match %", "Source Type", "Target Type", "Status"]
        row = self._write_headers(ws, col_headers, row)

        for cm in self.results["value_comparison"]["columns"][:30]:
            status = "PASS" if cm["mismatch_count"] == 0 else (
                "WARN" if cm["match_pct"] >= 99 else "FAIL"
            )
            status_fmt = self.fmt["pass"] if status == "PASS" else (
                self.fmt["fail"] if status == "FAIL" else self.fmt["warn"]
            )
            ws.write(row, 0, cm["column"], self.fmt["cell"])
            ws.write(row, 1, cm["mismatch_count"], self.fmt["cell_num"])
            ws.write(row, 2, cm["match_pct"], self.fmt["cell_pct_display"])
            ws.write(row, 3, cm["source_type"], self.fmt["cell"])
            ws.write(row, 4, cm["target_type"], self.fmt["cell"])
            ws.write(row, 5, status, status_fmt)
            row += 1

        # Performance timing
        row += 2
        row = self._write_section(ws, "Performance Timing", row)
        row += 1
        for step, duration in self.timings.items():
            ws.write(row, 0, step, self.fmt["cell"])
            ws.write(row, 1, elapsed_str(duration), self.fmt["cell"])
            row += 1

    # ── Sheet: Schema Comparison ─────────────────────────────────────────────

    def _write_schema_comparison(self):
        ws = self.wb.add_worksheet("Schema")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Schema Comparison")
        row += 1

        schema = self.results["schema"]

        # All columns side by side
        row = self._write_section(ws, "Column Comparison", row)
        row += 1
        headers = ["#", f"{self.source_label} Column", f"{self.source_label} Type",
                    f"{self.target_label} Column", f"{self.target_label} Type", "Status"]
        row = self._write_headers(ws, headers, row)

        max_len = max(len(schema["source_order"]), len(schema["target_order"]))
        tgt_col_set = set(self.results["schema"]["target_order"])
        src_col_set = set(self.results["schema"]["source_order"])
        src_types = {c: self.results["schema"]["source_order"] for c in schema["source_order"]}

        for i in range(max_len):
            s_col = schema["source_order"][i] if i < len(schema["source_order"]) else ""
            t_col = schema["target_order"][i] if i < len(schema["target_order"]) else ""

            s_type = ""
            t_type = ""
            status = ""

            if s_col:
                # Get source type from comparator results
                for item in self.results["nulls"]:
                    if item["column"] == s_col:
                        break
                s_type = self.results.get("_src_types", {}).get(s_col, "")

            # Just use the stored column types
            if s_col and s_col in self.results.get("_src_columns", {}):
                s_type = self.results["_src_columns"][s_col]
            if t_col and t_col in self.results.get("_tgt_columns", {}):
                t_type = self.results["_tgt_columns"][t_col]

            if s_col and t_col:
                if s_col == t_col:
                    status = "Match"
                else:
                    status = "Order Diff"
            elif s_col and s_col not in tgt_col_set:
                status = f"Only in {self.source_label}"
            elif t_col and t_col not in src_col_set:
                status = f"Only in {self.target_label}"
            else:
                status = "Match"

            fmt = self.fmt["cell_alt"] if i % 2 else self.fmt["cell"]
            status_fmt = self.fmt["pass"] if "Match" in status else self.fmt["fail"]

            ws.write(row, 0, i + 1, fmt)
            ws.write(row, 1, s_col, fmt)
            ws.write(row, 2, s_type, fmt)
            ws.write(row, 3, t_col, fmt)
            ws.write(row, 4, t_type, fmt)
            ws.write(row, 5, status, status_fmt)
            row += 1

        row += 2

        # Type mismatches
        if schema["type_mismatches"]:
            row = self._write_section(ws, "Data Type Mismatches", row)
            row += 1
            headers = ["Column", f"{self.source_label} Type", f"{self.target_label} Type"]
            row = self._write_headers(ws, headers, row)
            for tm in schema["type_mismatches"]:
                ws.write(row, 0, tm["column"], self.fmt["cell"])
                ws.write(row, 1, tm["source_type"], self.fmt["cell"])
                ws.write(row, 2, tm["target_type"], self.fmt["fail"])
                row += 1

        # Columns only in source
        if schema["only_in_source"]:
            row += 1
            row = self._write_section(ws, f"Columns Only in {self.source_label}", row)
            row += 1
            for col in schema["only_in_source"]:
                ws.write(row, 0, col, self.fmt["fail"])
                row += 1

        # Columns only in target
        if schema["only_in_target"]:
            row += 1
            row = self._write_section(ws, f"Columns Only in {self.target_label}", row)
            row += 1
            for col in schema["only_in_target"]:
                ws.write(row, 0, col, self.fmt["fail"])
                row += 1

        for c in range(6):
            ws.set_column(c, c, 25)

    # ── Sheet: Row & Key Analysis ────────────────────────────────────────────

    def _write_row_key_analysis(self):
        ws = self.wb.add_worksheet("Row & Key Analysis")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Row Count & Key Matching Analysis")
        row += 1

        rc = self.results["row_counts"]
        km = self.results["key_matching"]

        # Row counts
        row = self._write_section(ws, "Row Counts", row)
        row += 1
        for label, val in [(f"{self.source_label} Rows", rc["source"]),
                           (f"{self.target_label} Rows", rc["target"]),
                           ("Difference", rc["difference"]),
                           ("% Change", f"{rc['pct_change']:.2f}%")]:
            ws.write(row, 0, label, self.fmt["kpi_label"])
            ws.write(row, 1, val, self.fmt["kpi_value"])
            row += 1

        row += 1

        # Key matching summary
        row = self._write_section(ws, "Key Matching Summary", row)
        row += 1
        for label, val in [("Matched Keys", km["matched_keys"]),
                           (f"Only in {self.source_label}", km["source_only_keys"]),
                           (f"Only in {self.target_label}", km["target_only_keys"])]:
            ws.write(row, 0, label, self.fmt["kpi_label"])
            ws.write(row, 1, val, self.fmt["kpi_value"])
            row += 1

        row += 2

        # Source-only samples
        if km["source_only_samples"]:
            row = self._write_section(ws, f"Sample Records Only in {self.source_label} (up to {len(km['source_only_samples'])})", row)
            row += 1
            cols = km["source_only_columns"]
            row = self._write_headers(ws, cols, row)
            for rec in km["source_only_samples"]:
                for i, val in enumerate(rec):
                    ws.write(row, i, str(val) if val is not None else "", self.fmt["cell"])
                row += 1

        row += 1

        # Target-only samples
        if km["target_only_samples"]:
            row = self._write_section(ws, f"Sample Records Only in {self.target_label} (up to {len(km['target_only_samples'])})", row)
            row += 1
            cols = km["target_only_columns"]
            row = self._write_headers(ws, cols, row)
            for rec in km["target_only_samples"]:
                for i, val in enumerate(rec):
                    ws.write(row, i, str(val) if val is not None else "", self.fmt["cell"])
                row += 1

        ws.set_column(0, 0, 30)
        ws.set_column(1, 1, 20)
        for c in range(2, 20):
            ws.set_column(c, c, 18)

    # ── Sheet: Value Mismatches ──────────────────────────────────────────────

    def _write_value_mismatches(self):
        ws = self.wb.add_worksheet("Value Mismatches")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Value-Level Mismatch Details")
        row += 1

        vc = self.results["value_comparison"]

        # Per-column summary
        row = self._write_section(ws, "Per-Column Mismatch Counts", row)
        row += 1
        headers = ["Column", "Mismatches", "Match %", f"{self.source_label} Type",
                    f"{self.target_label} Type"]
        row = self._write_headers(ws, headers, row)

        for i, cm in enumerate(vc["columns"]):
            fmt = self.fmt["cell_alt"] if i % 2 else self.fmt["cell"]
            fmt_num = self.fmt["cell_num_alt"] if i % 2 else self.fmt["cell_num"]
            ws.write(row, 0, cm["column"], fmt)
            ws.write(row, 1, cm["mismatch_count"], fmt_num)
            ws.write(row, 2, cm["match_pct"], self.fmt["cell_pct_display"])
            ws.write(row, 3, cm["source_type"], fmt)
            ws.write(row, 4, cm["target_type"], fmt)
            row += 1

        row += 2

        # Sample mismatched records
        if vc["mismatch_samples"]:
            row = self._write_section(ws, "Sample Mismatched Values", row)
            row += 1
            key_headers = [f"Key: {k}" for k in self.key_columns]
            headers = key_headers + ["Column", f"{self.source_label} Value",
                                     f"{self.target_label} Value"]
            row = self._write_headers(ws, headers, row)

            for i, ms in enumerate(vc["mismatch_samples"]):
                fmt = self.fmt["cell_alt"] if i % 2 else self.fmt["cell"]
                col_idx = 0
                for k in self.key_columns:
                    ws.write(row, col_idx, str(ms["keys"].get(k, "")), fmt)
                    col_idx += 1
                ws.write(row, col_idx, ms["column"], fmt)
                ws.write(row, col_idx + 1, str(ms["source_value"]) if ms["source_value"] is not None else "NULL", self.fmt["fail"])
                ws.write(row, col_idx + 2, str(ms["target_value"]) if ms["target_value"] is not None else "NULL", self.fmt["warn"])
                row += 1

        for c in range(8):
            ws.set_column(c, c, 25)

    # ── Sheet: Null Analysis ─────────────────────────────────────────────────

    def _write_null_analysis(self):
        ws = self.wb.add_worksheet("Null Analysis")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Null / Missing Value Analysis")
        row += 1

        headers = ["Column", f"{self.source_label} Nulls", f"{self.source_label} Null %",
                    f"{self.target_label} Nulls", f"{self.target_label} Null %", "Status"]
        row = self._write_headers(ws, headers, row)

        for i, nd in enumerate(self.results["nulls"]):
            fmt = self.fmt["cell_alt"] if i % 2 else self.fmt["cell"]
            fmt_num = self.fmt["cell_num_alt"] if i % 2 else self.fmt["cell_num"]

            ws.write(row, 0, nd["column"], fmt)

            if nd["source_nulls"] != "N/A":
                ws.write(row, 1, nd["source_nulls"], fmt_num)
                ws.write(row, 2, nd["source_pct"], self.fmt["cell_pct_display"])
            else:
                ws.write(row, 1, "N/A", fmt)
                ws.write(row, 2, "N/A", fmt)

            if nd["target_nulls"] != "N/A":
                ws.write(row, 3, nd["target_nulls"], fmt_num)
                ws.write(row, 4, nd["target_pct"], self.fmt["cell_pct_display"])
            else:
                ws.write(row, 3, "N/A", fmt)
                ws.write(row, 4, "N/A", fmt)

            # Status
            if nd["source_nulls"] == "N/A" or nd["target_nulls"] == "N/A":
                ws.write(row, 5, "Column Missing", self.fmt["fail"])
            elif nd["source_nulls"] == nd["target_nulls"]:
                ws.write(row, 5, "MATCH", self.fmt["pass"])
            else:
                ws.write(row, 5, "DIFF", self.fmt["warn"])

            row += 1

        for c in range(6):
            ws.set_column(c, c, 22)

    # ── Sheet: Duplicate Analysis ────────────────────────────────────────────

    def _write_duplicate_analysis(self):
        ws = self.wb.add_worksheet("Duplicates")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Duplicate Key Analysis")
        row += 1

        dupes = self.results["duplicates"]

        # Summary
        row = self._write_section(ws, "Summary", row)
        row += 1
        ws.write(row, 0, f"{self.source_label} Duplicate Key Groups", self.fmt["kpi_label"])
        ws.write(row, 1, dupes["source_duplicate_keys"], self.fmt["kpi_value"])
        row += 1
        ws.write(row, 0, f"{self.target_label} Duplicate Key Groups", self.fmt["kpi_label"])
        ws.write(row, 1, dupes["target_duplicate_keys"], self.fmt["kpi_value"])
        row += 2

        # Source duplicates
        if dupes["source_samples"]:
            row = self._write_section(ws, f"{self.source_label} Duplicate Keys (sample)", row)
            row += 1
            key_headers = self.key_columns + ["Count"]
            row = self._write_headers(ws, key_headers, row)
            for rec in dupes["source_samples"]:
                for i, val in enumerate(rec):
                    ws.write(row, i, str(val) if val is not None else "", self.fmt["cell"])
                row += 1

        row += 1

        # Target duplicates
        if dupes["target_samples"]:
            row = self._write_section(ws, f"{self.target_label} Duplicate Keys (sample)", row)
            row += 1
            key_headers = self.key_columns + ["Count"]
            row = self._write_headers(ws, key_headers, row)
            for rec in dupes["target_samples"]:
                for i, val in enumerate(rec):
                    ws.write(row, i, str(val) if val is not None else "", self.fmt["cell"])
                row += 1

        ws.set_column(0, 0, 30)
        ws.set_column(1, 1, 20)

    # ── Sheet: Numeric Statistics ────────────────────────────────────────────

    def _write_numeric_statistics(self):
        ws = self.wb.add_worksheet("Numeric Stats")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Numeric Column Statistical Comparison")
        row += 1

        stats = self.results["numeric_stats"]
        if not stats:
            ws.write(row, 0, "No numeric columns found for comparison.", self.fmt["cell"])
            return

        stat_names = ["count", "min", "max", "mean", "stddev", "median", "p25", "p75", "sum"]

        for stat_entry in stats:
            row = self._write_section(ws, f"Column: {stat_entry['column']}", row)
            row += 1
            headers = ["Statistic", self.source_label, self.target_label, "Difference"]
            row = self._write_headers(ws, headers, row)

            for sn in stat_names:
                sv = stat_entry.get(f"source_{sn}")
                tv = stat_entry.get(f"target_{sn}")
                dv = stat_entry.get(f"diff_{sn}")
                ws.write(row, 0, sn.upper(), self.fmt["cell"])
                ws.write(row, 1, sv if sv is not None else "N/A", self.fmt["cell_float"])
                ws.write(row, 2, tv if tv is not None else "N/A", self.fmt["cell_float"])
                if dv is not None and dv != 0:
                    ws.write(row, 3, dv, self.fmt["cell_float"])
                elif dv == 0:
                    ws.write(row, 3, 0, self.fmt["pass"])
                else:
                    ws.write(row, 3, "N/A", self.fmt["cell"])
                row += 1
            row += 1

        for c in range(4):
            ws.set_column(c, c, 20)

    # ── Sheet: Value Distributions ───────────────────────────────────────────

    def _write_distributions(self):
        ws = self.wb.add_worksheet("Distributions")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Value Distribution Comparison")
        row += 1

        for dist in self.results["distributions"]:
            col = dist["column"]
            row = self._write_section(ws, f"Column: {col}", row)
            row += 1
            ws.write(row, 0, f"{self.source_label} Distinct Values:", self.fmt["kpi_label"])
            ws.write(row, 1, dist["source_cardinality"], self.fmt["cell_num"])
            ws.write(row, 2, f"{self.target_label} Distinct Values:", self.fmt["kpi_label"])
            ws.write(row, 3, dist["target_cardinality"], self.fmt["cell_num"])
            row += 1

            if dist["distribution"]:
                headers = ["Value", f"{self.source_label} Count",
                           f"{self.target_label} Count", "Difference"]
                row = self._write_headers(ws, headers, row)

                for dr in dist["distribution"]:
                    ws.write(row, 0, dr["value"], self.fmt["cell"])
                    ws.write(row, 1, dr["source_count"], self.fmt["cell_num"])
                    ws.write(row, 2, dr["target_count"], self.fmt["cell_num"])
                    diff = dr["difference"]
                    diff_fmt = self.fmt["pass"] if diff == 0 else self.fmt["fail"]
                    ws.write(row, 3, diff, diff_fmt)
                    row += 1
            else:
                ws.write(row, 0, "(High cardinality - distribution skipped, see Numeric Stats)",
                         self.fmt["meta"])
                row += 1
            row += 1

        for c in range(4):
            ws.set_column(c, c, 25)

    # ── Sheet: Data Quality ──────────────────────────────────────────────────

    def _write_data_quality(self):
        ws = self.wb.add_worksheet("Data Quality")
        ws.hide_gridlines(2)
        row = self._write_title(ws, "Data Quality Metrics")
        row += 1

        headers = ["Dataset", "Column", "Total Rows", "Null Count", "Null %",
                    "Distinct Values", "Empty Strings", "Completeness %", "Uniqueness %"]
        row = self._write_headers(ws, headers, row)

        for i, q in enumerate(self.results["data_quality"]):
            fmt = self.fmt["cell_alt"] if i % 2 else self.fmt["cell"]
            fmt_num = self.fmt["cell_num_alt"] if i % 2 else self.fmt["cell_num"]
            ws.write(row, 0, q["dataset"], fmt)
            ws.write(row, 1, q["column"], fmt)
            ws.write(row, 2, q["total_rows"], fmt_num)
            ws.write(row, 3, q["null_count"], fmt_num)
            ws.write(row, 4, q["null_pct"], self.fmt["cell_pct_display"])
            ws.write(row, 5, q["distinct_count"], fmt_num)
            ws.write(row, 6, q["empty_count"], fmt_num)
            ws.write(row, 7, q["completeness"], self.fmt["cell_pct_display"])
            ws.write(row, 8, q["uniqueness"], self.fmt["cell_pct_display"])
            row += 1

        for c in range(9):
            ws.set_column(c, c, 18)


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="ETL Comparator - High-performance source vs target data comparison.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s source.csv target.csv -k id
  %(prog)s source.csv target.csv -k "id,date" -o report.xlsx
  %(prog)s source.csv target.csv -k customer_id --delimiter "|"
  %(prog)s source.parquet target.parquet -k record_id
  %(prog)s source.tsv target.tsv -k key_col --source-label "Raw" --target-label "Transformed"
        """
    )

    parser.add_argument("source", help="Path to source data file (CSV, TSV, Parquet)")
    parser.add_argument("target", help="Path to target data file (CSV, TSV, Parquet)")
    parser.add_argument("-k", "--key", required=True,
                        help="Key column(s) for matching records (comma-separated)")
    parser.add_argument("-o", "--output", default=None,
                        help="Output Excel report path (default: etl_comparison_report.xlsx)")
    parser.add_argument("-d", "--delimiter", default=",",
                        help="CSV delimiter (default: comma)")
    parser.add_argument("-s", "--sample-limit", type=int, default=100,
                        help="Max sample rows for detail tabs (default: 100)")
    parser.add_argument("--source-label", default="Source",
                        help="Label for source dataset (default: Source)")
    parser.add_argument("--target-label", default="Target",
                        help="Label for target dataset (default: Target)")
    parser.add_argument("--memory-limit", default="4GB",
                        help="DuckDB memory limit (default: 4GB)")
    parser.add_argument("--threads", type=int, default=4,
                        help="Number of threads for DuckDB (default: 4)")

    args = parser.parse_args()

    # Validate inputs
    if not os.path.isfile(args.source):
        print(f"ERROR: Source file not found: {args.source}")
        sys.exit(1)
    if not os.path.isfile(args.target):
        print(f"ERROR: Target file not found: {args.target}")
        sys.exit(1)

    key_columns = [k.strip() for k in args.key.split(",")]
    output = args.output or "etl_comparison_report.xlsx"

    print("=" * 70)
    print("  ETL COMPARATOR - High-Performance Data Comparison")
    print("=" * 70)
    print(f"  Source:    {args.source} ({human_size(os.path.getsize(args.source))})")
    print(f"  Target:    {args.target} ({human_size(os.path.getsize(args.target))})")
    print(f"  Key(s):    {', '.join(key_columns)}")
    print(f"  Output:    {output}")
    print(f"  Engine:    DuckDB (memory: {args.memory_limit}, threads: {args.threads})")
    print("=" * 70)

    # Run comparison
    total_start = time.time()

    comparator = ETLComparator(
        source_path=args.source,
        target_path=args.target,
        key_columns=key_columns,
        delimiter=args.delimiter,
        sample_limit=args.sample_limit,
        source_label=args.source_label,
        target_label=args.target_label,
    )

    # Override DuckDB settings
    comparator.con.execute(f"SET memory_limit='{args.memory_limit}'")
    comparator.con.execute(f"SET threads TO {args.threads}")

    print("\n[1/3] Loading data...")
    comparator.load_data()

    print("\n[2/3] Running comparisons...")
    comparator.run_all_comparisons()

    # Store column type info for report
    comparator.results["_src_columns"] = comparator.src_columns
    comparator.results["_tgt_columns"] = comparator.tgt_columns

    print("\n[3/3] Generating Excel report...")
    report = ExcelReportGenerator(
        output_path=output,
        results=comparator.results,
        timings=comparator.timings,
        source_path=args.source,
        target_path=args.target,
        source_label=args.source_label,
        target_label=args.target_label,
        key_columns=key_columns,
    )
    report.generate()

    comparator.close()

    total_time = time.time() - total_start
    print(f"\nTotal time: {elapsed_str(total_time)}")
    print("Done!")


if __name__ == "__main__":
    main()
