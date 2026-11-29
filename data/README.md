# Data, licences and provenance

Verified on 25 November 2026. Machine-readable source comparisons and file hashes are in [dataset_sources.json](../evidence/dataset_sources.json).

| Supplied file | Records | Actual use |
|---|---:|---|
| `raw/nea_hawker_centres.csv` | 107 | Genuine NEA reference records; first five addresses locate fictional operational branches |
| `raw/uci_yelp_labelled.txt` | 1,000 | Genuine UCI Yelp sentences and binary labels; imported into MongoDB `external_examples` and evaluated with VADER |
| `raw/uci_sentiment_readme.txt` | Documentation | Original format, provenance and citation instructions |
| `sentiment_validation.csv` | 24 | Manually authored synthetic regression examples, evaluated separately |

## UCI Yelp

Source: [Kotzias, D. (2015), Sentiment Labelled Sentences, UCI](https://archive.ics.uci.edu/dataset/331/sentiment+labelled+sentences), [DOI 10.24432/C57604](https://doi.org/10.24432/C57604). Licence: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/), as stated on the UCI page. Credit the dataset and Kotzias, Denil, de Freitas and Smyth, *From Group to Individual Labels Using Deep Features*, KDD 2015.

The supplied filename differs from the archive's `yelp_labelled.txt`; all original lines and their order match, allowing for newline encoding. No text or labels were edited. There are 500 negative (`0`) and 500 positive (`1`) sentences, but 996 distinct exact texts: four text/label rows repeat in the official source. All 1,000 rows are retained. No duplicate `(source, source_row)` identities exist in MongoDB, including after reimport. This does not mean the original corpus contains no repeated text. Text is intentionally not unique.

`sentiment` remains ground truth, which the importer never overwrites. `prediction` separately stores the VADER label, compound score, method/version, text hash and timestamp. Sentences have no invented purchase, branch or customer links and never enter operational reviews or website feedback charts. No model is trained or tuned on this data. This balanced, selected English benchmark does not estimate HawkerFlow customer sentiment prevalence or general real-world accuracy.

## NEA hawker centres

Contains information from [List of Government Markets Hawker Centres, NEA](https://data.gov.sg/datasets/d_68a42f09f350881996d83f9cd73ab02f/view), accessed and verified on 25 November 2026, made available under the [Singapore Open Data Licence version 1.0](https://data.gov.sg/open-data-licence). The catalogue describes January-September 2016 data, last updated 6 June 2024. This is not a current census of centres.

All 107 supplied records, including source identifiers and addresses, matched the official API response at verification. All 107 source IDs and names are distinct. The CSV is reference data, not 107 fictional business branches. The five SQL addresses match Adam Road, Amoy Street, Bedok, Beo Crescent and Berseh exactly. The Phase 1 snapshot retained the then-existing numbered branch names; current seed definitions use fictional named kitchens. Treat the historical snapshot as dated evidence rather than a statement of every installation's current display names. See [branch mappings](../evidence/dataset_integration.json).

## Synthetic operational records

Customers, accounts, menu, recipes, stock, purchases, points and operational feedback are project-generated demonstrations. Real addresses do not make these businesses or reviews genuine. Seeds and forecast fixtures stay separate from external examples. The 24 manually labelled examples are not Yelp data.

## Reproduction

With the current Docker image built, from the repository root:

```powershell
docker compose exec -T app python -m app.cli import-uci --file data/raw/uci_yelp_labelled.txt
docker compose exec -T app python scripts/evaluate_sentiment.py --dataset yelp
docker compose exec -T app python scripts/evaluate_sentiment.py
```

For combined import, repeatability checks, NEA verification and before/after operational fingerprints:

```powershell
docker compose exec -T app python scripts/integrate_datasets.py
docker compose cp app:/code/evidence/dataset_integration.json evidence/dataset_integration.json
docker compose cp app:/code/evidence/yelp_evaluation.json evidence/yelp_evaluation.json
py scripts/verify_dataset_sources.py
```

The last command requires curl, network access and normal TLS verification. It compares official downloads without modifying supplied files. Container-generated reports must be copied out before rebuilding. Reruns replace reports with latest actual results; retain prior evidence if needed. See [dataset verification](../evidence/DATASET_INTEGRATION.md).
