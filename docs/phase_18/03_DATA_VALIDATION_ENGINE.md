# Dataset parsing and row validation

## Container checks (before any row is read)
| Check | Code | HTTP |
| --- | --- | --- |
| Empty body | `EMPTY_FILE` | 422 |
| Larger than `BATCH_MAX_UPLOAD_BYTES` | `FILE_TOO_LARGE` | 413 |
| Missing / unsupported extension (`.xls`, `.xlsm`, `.xlsb`, `.exe`, `.zip`, …) | `UNSUPPORTED_FILE_TYPE` | 422 |
| CSV not decodable as UTF-8/UTF-16/CP1252 | `UNSUPPORTED_ENCODING` | 422 |
| Binary bytes in a CSV | `CORRUPT_FILE` | 422 |
| No header row / blank header cell | `MISSING_HEADERS` | 422 |
| Duplicate headers after normalisation | `DUPLICATE_HEADERS` | 422 |
| More than `BATCH_MAX_COLUMNS` | `TOO_MANY_COLUMNS` | 422 |
| More than `BATCH_MAX_ROWS` | `TOO_MANY_ROWS` | 422 |
| CSV record wider than the header | `MALFORMED_ROW` (names the row) | 422 |
| Cell longer than `BATCH_MAX_CELL_CHARS` | `CELL_TOO_LONG` | 422 |
| Header but no data | `NO_DATA_ROWS` | 422 |
| XLSX not a ZIP / unreadable workbook | `CORRUPT_FILE` / `INVALID_WORKSHEET` | 422 |

Limits are checked while reading, so an oversized file is rejected before it becomes hundreds of
thousands of Python objects. XLSX is opened with `read_only=True`, `data_only=True`,
`keep_links=False`, and the first worksheet is used.

## Row classification
Each data row becomes one record:

* `row_number` — 1-based index among data rows (stable across the session and exports);
* `source_row` — the file row, with the header counted as row 1;
* `status` — `valid`, `warning`, `invalid`, later `predicted` or `prediction_failed`;
* `inputs` — mapped raw cell values (for search and export);
* `issues[]` — machine code, field and human message;
* `warnings[]` — readable predictor warnings.

Validation is **not re-implemented**. `validate_dataset` builds the payload and calls
`FarePredictor.validate_payload`, so a batch row and a live `/predict` request always agree on
categories, numeric support, stops and required fields. The module adds only file-shaped concerns:
blank cells, `nan`/`inf` spellings, stop aliases (`non-stop`, `direct`, `2+`), minutes→hours
conversion and friendlier warning text.

## Reasons seen by a user
`MISSING_FIELD`, `MISSING_COLUMN`, `UNKNOWN_CATEGORY`, `SAME_CITY`, `INVALID_NUMBER`,
`OUT_OF_SUPPORT`, `INVALID_VALUE`, plus `PROCESSING_TIME_LIMIT` and `PREDICTION_FAILED`.
No row is removed: invalid rows remain in results, in the errors endpoint and in both exports.
