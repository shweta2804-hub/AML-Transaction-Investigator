"""Phase 1 runner: executes the chunked validation/cleaning pipeline and
prints a concise summary. Exits non-zero if validation status is FAIL."""
import json
import sys

from aml_pipeline import run


def main() -> int:
    report = run()
    d = report.to_dict()
    print("=== Phase 1 pipeline summary ===")
    print(f"dataset_version : {d['dataset_version']}")
    print(f"status          : {d['status']}")
    print(f"txn rows        : {d['rows_total']:,}")
    print(f"duplicates      : {d['duplicates']:,} (flagged, kept)")
    print(f"accounts rows   : {d['accounts_rows']:,}")
    print(f"timestamp range : {d['ts_min']} -> {d['ts_max']}")
    print(f"label counts    : {d['label_counts']}")
    print("output sizes    :")
    for name, size in d["output_sizes"].items():
        print(f"  {name}: {size:,} bytes")
    print("checks          :")
    for c in d["checks"]:
        print(f"  - {c}")
    if d["status"] != "PASS":
        print("VALIDATION FAILED", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())