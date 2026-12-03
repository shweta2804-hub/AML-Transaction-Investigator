# Phase 1 Validation Report — hi_small_v1

**Status:** PASS

## Source files (read-only, unmodified)

- `HI-Small_Trans.csv`: 475,664,283 bytes, sha256=`b19d39f515523373f991b689c07e11e7b0b95c17a2c27a87d91584ae16c5b040`
- `HI-Small_accounts.csv`: 34,053,187 bytes, sha256=`786808526e33cfc441212dd6fccda7edfc24172149bed59c6ef59b186836b014`

## Row / quality summary

- Transactions read: 5,078,345
- Duplicate rows (flagged, kept): 9
- Accounts read: 518,581
- Timestamp range: 2022-09-01 00:00:00 -> 2022-09-18 16:18:00
- Label distribution: {'0': 5073168, '1': 5177}

### Null counts per raw column

- Timestamp: 0
- From Bank: 0
- Account: 0
- To Bank: 0
- Account.1: 0
- Amount Received: 0
- Receiving Currency: 0
- Amount Paid: 0
- Payment Currency: 0
- Payment Format: 0
- Is Laundering: 0
- accounts.Bank Name: 0
- accounts.Bank ID: 0
- accounts.Account Number: 0
- accounts.Entity ID: 0
- accounts.Entity Name: 0

## Validation checks

- rows_ingested == 5,078,345
- duplicates_flagged == 9 (kept, not discarded)
- null_rate <= threshold for all columns
- labels within {0,1}
- timestamps parseable and within observed range
- accounts_rows == 518,581
- label_isolated: is_laundering absent from transactions_clean

## Output files

- `transactions_clean.parquet`: 220,641,379 bytes
- `labels.parquet`: 87,322,718 bytes
- `accounts_clean.parquet`: 21,493,977 bytes

> Dataset is synthetic; results describe simulated typologies only.
