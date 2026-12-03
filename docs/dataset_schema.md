# Dataset Schema — IBM AML-Data HI-Small Subset

**Source:** Kaggle `ealtman2019/ibm-transactions-for-anti-money-laundering-aml` (HI-Small subset)
**Download date:** 2026-12-02
**Inspected from:** Actual CSV files in `data/raw/aml_data/` (not from memory or third-party docs)
**Status:** Observed schema — this is the ground truth for Phase 1 validation

---

## 1. HI-Small_Trans.csv

**File:** `data/raw/aml_data/HI-Small_Trans.csv`
**Size:** 475,664,283 bytes (453.63 MB)
**SHA-256:** `b19d39f515523373f991b689c07e11e7b0b95c17a2c27a87d91584ae16c5b040`
**Rows:** 5,078,345
**Columns:** 11
**Nulls:** 0 in every column
**Duplicates:** 9 rows
**Timestamp range:** 2022-09-01 00:00:00 to 2022-09-18 16:18:00 (18 days)
**Label distribution:** `Is Laundering` = 0: 5,073,168 (99.898%), 1: 5,177 (0.102%)

| # | Column | Observed dtype | Nulls | Notes |
|---|---|---|---|---|
| 1 | `Timestamp` | str | 0 | Format: `YYYY/MM/DD HH:MM`, all parseable as datetime |
| 2 | `From Bank` | int64 | 0 | Sending bank identifier |
| 3 | `Account` | str | 0 | Sending account number (alphanumeric, e.g. `8000EBD30`) |
| 4 | `To Bank` | int64 | 0 | Receiving bank identifier |
| 5 | `Account.1` | str | 0 | Receiving account number (alphanumeric) |
| 6 | `Amount Received` | float64 | 0 | Amount received by destination account |
| 7 | `Receiving Currency` | str | 0 | Currency of received amount (e.g. `US Dollar`) |
| 8 | `Amount Paid` | float64 | 0 | Amount paid by source account |
| 9 | `Payment Currency` | str | 0 | Currency of paid amount |
| 10 | `Payment Format` | str | 0 | Payment type (e.g. `Reinvestment`, `Cheque`) |
| 11 | `Is Laundering` | int64 | 0 | Binary label: 0 = normal, 1 = laundering |

**Unique values:**
- `Account` (sender): 496,995 unique
- `Account.1` (receiver): 420,636 unique
- `Amount Paid`: 923,873 unique

---

## 2. HI-Small_accounts.csv

**File:** `data/raw/aml_data/HI-Small_accounts.csv`
**Size:** 34,053,187 bytes (32.48 MB)
**SHA-256:** `786808526e33cfc441212dd6fccda7edfc24172149bed59c6ef59b186836b014`
**Rows:** 518,581
**Columns:** 5
**Nulls:** 0 in every column
**Duplicates:** 0

| # | Column | Observed dtype | Nulls | Notes |
|---|---|---|---|---|
| 1 | `Bank Name` | str | 0 | e.g. `Portugal Bank #4507` |
| 2 | `Bank ID` | int64 | 0 | Bank identifier |
| 3 | `Account Number` | str | 0 | Account number (alphanumeric) |
| 4 | `Entity ID` | str | 0 | Entity identifier (alphanumeric) |
| 5 | `Entity Name` | str | 0 | Entity type/name (e.g. `Sole Proprietorship #50438`) |

---

## 3. HI-Small_Patterns.txt

**File:** `data/raw/aml_data/HI-Small_Patterns.txt`
**Size:** 323,844 bytes (0.31 MB)
**SHA-256:** `2c546b5ce6009e73851f0139af053cf845f08bf92f3bc82fe1eb937dec2ef39b`

---

## 4. Important Observations for Phase 1

1. **Raw column names differ from any assumed canonical names.** The guide's rule ("do not hard-code column names from memory") is confirmed necessary. Raw names use spaces and dots (`From Bank`, `Account.1`, `Is Laundering`, `Amount Received`) and will need normalization to snake_case (`from_bank`, `account_1`, `is_laundering`, `amount_received`).

2. **`Timestamp` is stored as string** in `YYYY/MM/DD HH:MM` format. Must be parsed to datetime64 during cleaning.

3. **`Is Laundering` is the binary label** (0/1). No nulls, no values outside {0, 1}.

4. **No per-transaction country, no KYC fields, no pattern labels** in the IBM source — only binary ground truth. This matches the DATA_CARD findings.

5. **9 duplicate rows** exist in transactions — the schema validator should flag or dedupe these.

6. **Account overlap:** 496,995 unique senders and 420,636 unique receivers; some accounts appear on both sides.

7. **Date range is 18 days** (Sep 1–18, 2022), not a full month as previously reported in third-party docs. Time-based splits must use actual observed dates.
