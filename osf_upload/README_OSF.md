# OSF upload: comparison texts, code and configuration

The plan was frozen on 2026-12-23 as run `20261223T191020Z`, before any target was scored under it.
This folder holds the project as it was frozen. Two earlier runs, of October 2026, did score the
targets; `code/config/decisions_log.md` describes them.

To check the plan's hash, load `frozen_plan/bundle.json` in Python:
`hashlib.sha256(json.dumps(json.load(open("bundle.json")), sort_keys=True).encode()).hexdigest()`
gives `ef73762619becab409f72fe945a6fe357d4e341e4a3a0e80df8126650c9c270b`.

## Contents

| File | What it is |
|---|---|
| `frozen_plan/` | `analysis_plan.md` (the plan in readable form) and `bundle.json` (the same in full, for checking): the questions, every setting, the decisions log, and the SHA-256 of 13 files, including the control manifest, the texts and the language models |
| `comparison_texts_S1_dedications.csv` | The 107 dedications compared with T1: 105 EEBO-TCP divisions from 77 volumes, and 2 Berger–Massai paratexts |
| `comparison_texts_S2_poem_group.csv` | The 741 reader-addresses, commendatory and prefatory texts compared with T2: 727 EEBO-TCP divisions from 400 volumes, and 14 Berger–Massai paratexts. 736 enter the ranking (`enters_ranking`) |
| `lm_training_ids.json` | The EEBO-TCP files the language model was trained on (`train_ids`), held out for its check (`hold_ids`), and kept out because they hold controls or targets |
| `code/` | The `cipher-test` package (`src/cipher_test`), its tests, `pyproject.toml`, the configuration (`config/`), the decisions log (`config/decisions_log.md`), `README.md`, `PROTOCOL.md`, and `data/raw/tcp_manifest.csv` (the EEBO-TCP files fetched) |
| `SHA256SUMS.txt` | SHA-256 of every file above |

Files in `code/` are byte-identical copies of the project files. Their tests pass from this folder
(178 passed, 3 skipped). Two of the skipped tests need the Berger–Massai PDFs. The third is the syllabifier's
accuracy check on the 1609 Sonnets, which needs `side_analyses/data/raw/shakespeare_sonnets.txt`. Neither file is included.

## Columns of the comparison lists

- `record_id`: the text's id in the analysis.
- EEBO-TCP texts:
  - `tcp_id`: the TCP number. `stc_estc` and `eebo_id` come from the TCP catalogue.
  - `tcp_div`: the position of the `<div>` among all `<div>` elements of that TCP XML file, in document order, counting from 0. `tcp_div_xpath` selects it.
  - `heading_as_printed`: the division's TCP `<head>`.
- Berger–Massai texts:
  - `bm_dataset`: 8.1.1 is single-text editions to 1623; 8.2.1 is collected editions to 1623, which Greg lists by author without a number.
  - `greg_number`, `greg_edition` (Greg's edition letter), `signatures` (the leaves the paratext occupies).
  - `bm_pages`: the page(s) as printed in Berger & Massai, *Paratexts in English Printed Drama to 1642* (Cambridge UP, 2014).
  - No heading is given: it would come from the editors' transcription, which is under copyright.
- `genre`, `genre_evidence`, `layout`, `words`: as in the analysis. `words` is the length used for the length window.
- `enters_ranking`: whether any of the stratum's key orders gives a string of at least 4 units. For S1 that is the 6 orders of 6, 2, 4, in words; for S2 the 12 orders of two or three of 2, 9, 11, in metrical feet. Both use the target's published splitting. This is an extraction-only check: nothing was scored. All 107 dedications enter. In the poem group, 5 do not: A01342_div6, A01794_div1, A12313_div5, A14380_div5, A17042_div13.

## Not uploaded, and why

- **The Berger–Massai PDFs, and anything extracted from them.** This covers `data/processed/texts.jsonl` and the full `controls_manifest.csv`, which holds the paratexts' headings. The editors' transcriptions are under copyright. The freeze still pins both files by their SHA-256.
- **The EEBO-TCP XML files (1.7 GB).** They are public. `cipher-test fetch-tcp` downloads them from `data/raw/tcp_manifest.csv`.
- **The language-model files.** They are large (3.1 GB). `cipher-test train-lm` rebuilds them; the training ids are in `lm_training_ids.json`. The freeze pins the files used by their SHA-256.
- **The two runs of 18 October 2026 that scored the targets.** `config/decisions_log.md` describes them.
- **`side_analyses/`** (stylometry and exploratory scans). It is not part of the pre-registered test. Its Sonnets
  file is what the syllabifier check reads; add it if its source allows redistribution.
- **`source_docs/`** (the proponent's documents) and **`reports/`** (reports from earlier runs, and samples of control text).
