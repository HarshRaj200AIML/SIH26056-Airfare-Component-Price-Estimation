# Dataset Licence Report

## 1. Primary corpus

| Item | Detail |
|---|---|
| Dataset | Kaggle "Flight Price Prediction" (`shubhambathwal/flight-price-prediction`) |
| Owner | Shubham Bathwal |
| Licence as displayed on the canonical dataset page | **CC0: Public Domain** |
| Licence URL | https://creativecommons.org/publicdomain/zero/1.0/ |
| Verification method | Read directly from the dataset page's **License** section during acquisition (2026-11-15) |
| Status | `verified_on_canonical_page` |
| Permitted | Copy, modify, distribute, commercial use, without attribution (CC0 waives rights to the extent the publisher holds them) |
| Our usage | Research/education; no redistribution of the raw file inside the repository |

### Caveat we record deliberately

The dataset description states the data was **scraped from EaseMyTrip using Octoparse**. A CC0
declaration by an uploader cannot, by itself, grant rights the uploader never held. Practical
consequences for this project:

1. We treat the corpus as **research data**, not as a licensed commercial fare feed.
2. We do not re-publish the raw file as a product or bundle it into a deployed artefact.
3. We do not scrape any OTA ourselves, and no live scraping is part of the pipeline.
4. If the SIH deployment ever needs live fares, it goes through an official API
   (Amadeus self-service / Duffel) under that provider's terms — see `dataset_feasibility.md` in
   Phase 1 (`05-dataset-feasibility.md`).

## 2. Secondary corpus (booking-window ablation)

The 2019 ~10,683-row Kaggle corpus referenced in Phase 1 was **not** acquired in this run. It is not
needed for any Phase 2 gate: the primary corpus has a real booking-window feature, so the ablation
question ("what happens without `days_left`?") is answered analytically in
`booking_window_feasibility.md` §6 without a second dataset. If Phase 3 wants the cross-corpus
comparison, its licence must be recorded here first, in the same format.

## 3. Code and models

- Pipeline code in `src/`, `tests/` and `notebooks/` is our own work; a repository-level licence is a
  Phase 3 decision (MIT is the working assumption in `13-github-foundation.md`).
- No model artefacts are produced in Phase 2, so no model licence question arises yet.

## 4. Attribution

Even though CC0 does not require it, the corpus is credited to its publisher in the README, the
manifest, and the dataset documentation:

> Bathwal, S. *Flight Price Prediction* [Data set]. Kaggle.
> https://www.kaggle.com/datasets/shubhambathwal/flight-price-prediction (CC0: Public Domain).

## 5. Compliance checklist

| Check | Result |
|---|---|
| Licence recorded before use | ✅ |
| Licence read from the canonical source, not a mirror | ✅ |
| Hash of the exact bytes used is recorded | ✅ |
| Raw file excluded from version control | ✅ |
| Redistribution status stated | ✅ (not redistributed) |
| Scraping provenance disclosed | ✅ |
| Second corpus licence recorded before acquisition | ⬜ not acquired |
