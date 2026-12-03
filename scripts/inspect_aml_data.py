"""Inspect IBM AML-Data HI-Small CSV schema and basic statistics."""
import os
import pandas as pd

RAW_DIR = os.path.join("data", "raw", "aml_data")


def inspect_csv(name, nrows=None):
    path = os.path.join(RAW_DIR, name)
    print(f"\n{'='*70}")
    print(f"FILE: {name}")
    print(f"{'='*70}")
    print(f"Path: {path}")
    print(f"Size on disk: {os.path.getsize(path):,} bytes ({os.path.getsize(path)/(1024*1024):.2f} MB)")

    # Read header only first
    df_head = pd.read_csv(path, nrows=5)
    print(f"\nColumns ({len(df_head.columns)}):")
    for i, col in enumerate(df_head.columns):
        print(f"  {i+1}. {col}")

    print(f"\nFirst 3 rows:")
    print(df_head.head(3).to_string())

    # Read full file for stats
    print(f"\nReading full file for statistics...")
    df = pd.read_csv(path)
    print(f"\nShape: {df.shape[0]:,} rows x {df.shape[1]} columns")

    print(f"\nData types:")
    for col in df.columns:
        print(f"  {col}: {df[col].dtype}")

    print(f"\nNull counts per column:")
    nulls = df.isnull().sum()
    for col in df.columns:
        n = nulls[col]
        pct = (n / len(df)) * 100 if len(df) > 0 else 0
        print(f"  {col}: {n:,} nulls ({pct:.2f}%)")

    print(f"\nDuplicate rows: {df.duplicated().sum():,}")

    # Label distribution
    label_cols = [c for c in df.columns if 'launder' in c.lower() or 'label' in c.lower() or 'suspicious' in c.lower()]
    if label_cols:
        for lc in label_cols:
            print(f"\nLabel distribution for '{lc}':")
            print(df[lc].value_counts(dropna=False).to_string())

    return df


def main():
    trans = inspect_csv("HI-Small_Trans.csv")
    accts = inspect_csv("HI-Small_accounts.csv")

    # Check timestamp column
    ts_cols = [c for c in trans.columns if 'time' in c.lower() or 'date' in c.lower()]
    print(f"\n{'='*70}")
    print("TIMESTAMP ANALYSIS (HI-Small_Trans.csv)")
    print(f"{'='*70}")
    for tc in ts_cols:
        print(f"\nColumn: {tc}")
        print(f"  dtype: {trans[tc].dtype}")
        try:
            parsed = pd.to_datetime(trans[tc], errors='coerce')
            print(f"  Parsed as datetime: {parsed.notna().sum():,} / {len(trans):,}")
            print(f"  Min: {parsed.min()}")
            print(f"  Max: {parsed.max()}")
        except Exception as e:
            print(f"  Could not parse: {e}")

    # Check account ID columns
    id_cols = [c for c in trans.columns if 'account' in c.lower() or 'id' in c.lower()]
    print(f"\n{'='*70}")
    print("ID COLUMN ANALYSIS (HI-Small_Trans.csv)")
    print(f"{'='*70}")
    for ic in id_cols:
        print(f"\nColumn: {ic}")
        print(f"  dtype: {trans[ic].dtype}")
        print(f"  Unique values: {trans[ic].nunique():,}")
        print(f"  Sample: {trans[ic].dropna().head(5).tolist()}")

    print(f"\n{'='*70}")
    print("ACCOUNTS FILE SUMMARY")
    print(f"{'='*70}")
    print(f"Shape: {accts.shape[0]:,} rows x {accts.shape[1]} columns")


if __name__ == "__main__":
    main()