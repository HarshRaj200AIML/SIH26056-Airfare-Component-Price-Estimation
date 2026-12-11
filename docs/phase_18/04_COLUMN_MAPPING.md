# Column mapping

## Model inputs (the only allowed features)
`airline`, `source_city`, `destination_city`, `duration`, `stops`, `days_left`, `cabin`, and the
optional `departure_slot`, `arrival_slot`.

## Detection order
1. Header normalised: trim, BOM removal, lower-case, non-alphanumerics → `_`.
2. Canonical name is tried first, then the documented alias list (`ALIASES`).
3. A header can feed only one input; a duplicate is reported and ignored.
4. Anything unmatched is `extra`; fare-like headers go to `ignored_columns`.
5. A minutes column (`duration_minutes`, `duration_in_minutes`, `flight_duration_minutes`) is
   divided by 60 and the conversion is reported in `conversions` and warnings.

Examples: `Origin` → `source_city`; `Class` → `cabin`; `Days Before Departure` → `days_left`;
`Non-stop`/`Direct` → `zero`; `2+` → `two_or_more`.

## Fare columns are never inputs
`FARE_COLUMNS` = `actual_fare`, `fare`, `price`, `actual_price`, `ticket_price`, `true_fare`,
`target`, `target_price`, `observed_fare`.
They are reported (so the user is not surprised) and excluded. A mapping override that points an
input at one is rejected with `UNSUPPORTED_REQUEST`.

## Overrides
`POST /{job_id}/validate {"mapping": {"airline": "Carrier Name"}}` replaces the detected mapping for
the named inputs, then revalidates and clears any previous prediction. Unknown fields, absent
columns, fare columns and one column mapped to two inputs are rejected.

## Preview
The upload response contains the first `BATCH_PREVIEW_ROWS` rows verbatim and one entry per model
input with `matched`, `required` and a note, so the user can see exactly what the model will read.
