# Proposed null ciphers in Shakespeare’s front matter: a fluency test against comparison texts

A computational test of whether two proposed counted-acrostic (skip-count) ciphers in Shakespearean paratexts produce hidden messages that are more coherent, or more neatly structured, than chance would produce. The two paratexts are the 1609 Sonnets dedication and Ben Jonson's "To the Reader" in the 1623 First Folio.

> **Start with [`PROTOCOL.md`](PROTOCOL.md).** It holds the corpus assessment, the decisions taken
> on 2026-11-22 (EEBO-TCP added, LM-only coherence score, key 11-9-2) and the work plan. Where
> PROTOCOL.md and this spec disagree, PROTOCOL.md is newer. Stylometry and the exploratory
> scans are side analyses in [`side_analyses/`](side_analyses/README.md), outside this test.

> **For the building agent.** This file is the full specification. Build the project it describes against the textual dataset you are given (place it in `data/raw/`).
> - **LOCKED** sections were decided by the project lead. Do not change them.
> - **Open items** (§12) are unresolved. Implement each one as a config switch, run every variant, and report all of them.
> - Never choose a convention, key or setting because of what it produces on the two target texts. That would be tuning on the answer, and it would invalidate the test.

---

## 1. Background and research question

**The proposed cipher.** A hidden message is spread among the words of a cover text. You read it by skip-counting words with a repeating sequence of key numbers. The key numbers are said to be visibly encoded in the text itself.

| | Target T1: Sonnets dedication (1609) | Target T2: "To the Reader" (1623) |
|---|---|---|
| Claimed key | 6-2-4 | 11-9-2: skip cycle 11-9, with 2 as a multiplier ((11+9)×2 = 40 metrical feet) |
| Claimed key source | Line-group sizes of the typeset dedication: 6, 2 and 4 lines | **11**: title letter count ("To the Reader") and gematria of the signature B.I. (2+9). **9**: gematria of "I" and the letter count of "Ben Jonson" |
| Other encoded numbers claimed | none | **2**, twice: acrostic TWO of the *outdented* lines 1, 3, 5 of the printed page (PROTOCOL O8), and gematria of "B". Per the proponent it multiplies the key sum: (11+9)×2 = 40 = feet in the poem |
| Structural claims | Exhausts the text. Closed loop. Key sum (see O3) | Exhausts the text. Closed loop. Key sum 20 |

**Research question.** Is each target's claimed message unusual relative to what the *same procedure, with the same freedoms*, produces on comparable period texts? "Unusual" means more coherent as language, or more often showing the structural properties above.

**Guiding principle.** A cipher claim is only as strong as the uniqueness of its method. Friedman & Friedman (*The Shakespearean Ciphers Examined*, 1957) made this the core test: independent decoders applying the method must reach the same plaintext. The proponent had freedom in several places: which textual features count as keys, how words are counted, and where counting starts. This project therefore models that freedom explicitly and grants exactly the same freedom to every control text.

---

## 2. The cipher, formally

Let `W[1..N]` be the word tokens of a text under a tokenization convention `C` (§5.3). Let `K = (k1, …, km)` be a key of positive integers, and let `s` be a start offset (default 0).

```
p1      = s + k1
p(j+1)  = p(j) + k[(j mod m) + 1]      # cycle through the key
stop when p(j) > N
message M = (W[p1], W[p2], …, W[pL])
```

Compute these properties for every extraction. **Never take them from the abstract.**

| Property | Definition |
|---|---|
| `key_sum` S | k1 + … + km |
| `L` | message length in words |
| `exhaustion` | `p_L == N`: the count lands exactly on the last word |
| `coverage_gap` | `N − p_L` |
| `closure` (strict) | `exhaustion` holds, AND the next key step `k_next == k1` (the key is back in phase), AND `((p_L + k_next − 1) mod N) + 1 == p1`. With `s = 0`, this is equivalent to exhaustion AND `N ≡ 0 (mod S)`. |
| `closure_alt` | Placeholder for the proponent's own definition if it differs (O2). Leave it disabled until it is supplied. |

---

## 3. Target texts and fixtures

Both texts are public domain. Use the dataset's transcriptions when they exist. Diff them against the reference transcriptions below, and log any differences in `reports/transcription_diffs.md`.

### 3.1 T1: Sonnets dedication (1609 quarto)

Reference transcription, original typography, with line groups marked:

```
TO.THE.ONLIE.BEGETTER.OF.          # group 1 (6 lines)
THESE.INSVING.SONNETS.
Mr.W.H. ALL.HAPPINESSE.
AND.THAT.ETERNITIE.
PROMISED.
BY.
OVR.EVER-LIVING.POET.              # group 2 (2 lines)
WISHETH.
THE.WELL-WISHING.                  # group 3 (4 lines)
ADVENTVRER.IN.
SETTING.
FORTH.
T.T.                               # signature
```

**Regression fixture** (must pass before anything else runs). Use convention `C_A`: hyphens split, `Mr.W.H.` split into 3 tokens, signature excluded, no title. With key 6-2-4 and `s = 0`, the expected result is:

- `N = 30`
- positions `[6, 8, 12, 18, 20, 24, 30]`
- message `THESE SONNETS ALL BY EVER THE FORTH`. This is the reading usually cited for this key.
- `key_sum = 12`, `exhaustion = True`
- `closure = False`, because 30 mod 12 = 6, so the next step (+2) lands on word 2, not word 6.

The abstract claims closure. Report the strict result alongside any `closure_alt` the lead supplies. Do not adjust conventions to make closure hold.

### 3.2 T2: "To the Reader" (First Folio, 1623)

Reference transcription. Verify it against the dataset or a facsimile.

```
To the Reader.
This Figure, that thou here seest put,
It was for gentle Shakespeare cut;
Wherein the Grauer had a strife
With Nature, to out-doo the life:
O, could he but haue drawne his wit
As well in brasse, as he hath hit
His face; the Print would then surpasse
All, that was euer writ in brasse.
But, since he cannot, Reader, looke
Not on his Picture, but his Booke.
                                        B.I.
```

**Fixtures that must pass:**

- title letter count `TOTHEREADER = 11`
- `len("BenJonson") = 9`
- gematria(B) = 2, gematria(I) = 9, gematria("BI") = 11, under both the 24- and 26-letter alphabets

**Claimed reading** (proponent's Supplementary Material B, `source_docs/proponent/B. …pdf`):
the unit is the **metrical foot** (10 lines × 4 iambs = 40). Skip-count 11-9 from foot 0, giving
positions 11, 20, 31, 40, which exhaust the 40 feet and close. The claimed message is
*Ver had his wit, Ver writ his book*. Config: `claimed.T2` in `config/default.yaml`.

- Fixture tests: the key arithmetic and the positions on N = 40 (`tests/test_fixtures_t2.py`).
- Feet come from the general rule-based syllabifier in `feet.py` (PROTOCOL O6). It is
  validated on held-out pentameter and gives T2 exactly 40 feet. The feet arm must also run on
  the controls (PROTOCOL O7).
- Also run T2 under every word-unit convention in the mirror set (§5.3), and do not search for
  a convention that makes T2 read well.

---

## 4. Proxy decisions (LOCKED)

These are the measurable stand-ins for the project's abstract constructs. The project lead chose them.

| ID | Construct | Proxy |
|---|---|---|
| **P1** | "The extracted text is a coherent message" | **Period language-model score.** An n-gram LM trained on early modern English (EEBO-TCP), scored against same-length random word draws from the same text (§7). |
| **P2** | "Comparable period texts" | **Matched paratexts.** Dedications, epistles or addresses to the reader, and commendatory or prefatory verse, dated 1590–1640, with length matched to each target (§6.1). |
| **P3** | "Key numbers visibly encoded in the text" | **Mirror, then widen.** The primary analysis derives keys only from the feature types the proponent used. A sensitivity analysis repeats everything with a broader feature menu (§6.2–6.3). |
| **P4** | "Elegant, intentional structure" | **Separate secondary tests.** Report base rates of exhaustion, closure and key-sum properties among controls. These are not folded into the primary statistic (§8.4). |

Both a **fixed-key arm** and a **derived-key arm** are run:

- **Fixed-key arm:** 6-2-4 and 11-9 (the T2 skip cycle; key numbers 11-9-2) are applied to every control text, under the splittings of the published readings (`claimed.*.conventions`; §8.3). The keys are read from `claimed.*.key` in config.
- **Derived-key arm:** keys are derived from each control text's own features.

Both hypotheses are tested in a third arm, the **key-orders arm** (config `primary_arm` and `key_orders`, decided 2026-12-18, PROTOCOL §2a). No systematic search for either key is reported (the discoverers found them by eye), so every text in a stratum gets every order of its target's published key numbers: the 6 orders of 6, 2 and 4 for S1, and the 12 orders of two or three of 2, 9 and 11 for S2. They are counted in the stratum's units (S1 words; S2 words and feet), under the splittings of the target's published reading(s), and each text's statistic is its best z. This charges each target for every order of its key numbers, and every control gets the same search: each S2 text gets 12 tries in metrical feet (T2: 12), each S1 text 6 to 24 in words (T1: 12); 107 of 107 S1 and 736 of 741 S2 controls give a string. The fixed arm (the claimed key alone) and the derived arm (keys read off each text's own printing) are reported as supporting. Neither is primary any more: the fixed key was chosen with its target in view; and in the derived arm T2 got 288 tries while the 91 S2 controls with a key got a median of 8 (89 of them have a single key), and only 4 of the 107 S1 controls offer any key, because EEBO-TCP drops the line breaks of prose. The key-orders arm does not test the freedom to read a key off the page; a pre-stated full-claim rule covers part of that (§8.2).

---

## 5. Data

### 5.1 Accepted inputs

- **TEI XML (EEBO-TCP style).** Use `<div type=…>` to identify paratexts, `<lg>`/`<l>` for stanzas and lines, `<lb/>` for typographic line breaks, and `<head>` for titles. Use `<signed>` and `<byline>` for signatures and attribution.
- **JSONL in the canonical schema** (§5.2).
- **Plain text with a sidecar metadata CSV.** Blank line = group break, newline = line break.

Write one ingester per format. All ingesters must produce the canonical schema.

### 5.2 Canonical schema (`data/processed/texts.jsonl`, one object per text)

```json
{
  "id": "A12345_div3",
  "source": "EEBO-TCP:A12345",
  "date": 1609,
  "genre": "dedication | to_the_reader | commendatory_verse | prefatory_verse | other",
  "genre_evidence": "tei_div_type | title_regex | manual",
  "title_as_printed": "To the Reader.",
  "signature_as_printed": "B.I.",
  "author_attributed": "Ben Jonson",
  "is_target": false,
  "layout_fidelity": "typographic_lines | verse_lines | none",
  "groups": [
    {"group_id": 1, "lines": [
      {"n": 1, "text": "TO.THE.ONLIE.BEGETTER.OF.", "syllables": null}
    ]}
  ]
}
```

- `layout_fidelity` records whether typographic line breaks were preserved. EEBO-TCP often drops them in prose.
- When `layout_fidelity == "none"`, the line-based features (F1, F6) are **unavailable**. Never infer line breaks.
- TEI verse lines are read wherever EEBO-TCP puts them: `<l>` inside `<lg>`, directly inside the `<div>`, or nested in `<q>` and the like. A paratext that mixes prose and verse keeps every word, and its verse lines keep their breaks, so feet restart at each verse line as they do in T2. It is marked `none`, because its prose has no verse lines, so the line features are not offered for it. Before 2026-12-18 only `<l>` inside a top-level `<lg>` was read: verse with bare `<l>` lost its line breaks, and prose next to an `<lg>` was dropped (PROTOCOL, "Fixed 2026-12-18: TEI reader").
- `syllables` is optional. It is only used by the broad menu.

### 5.3 Tokenization conventions

Punctuation, interpuncts and line-end marks are never tokens. Each convention is a tuple of binary switches:

| Switch | Values |
|---|---|
| `hyphen` | `split` / `join` |
| `initials` (e.g. `Mr.W.H.`, `B.I.`) | `split` / `join` |
| `title` | `include` / `exclude` |
| `signature` | `include` / `exclude` |
| `ampersand` | `token` / `drop` (broad menu only) |

- **Mirror convention set:** all 16 combinations of the first four switches. Where a switch has no effect on a text (e.g. no title), collapse duplicate conventions.
- `C_A` = (`split`, `split`, `exclude`, `exclude`). It reproduces the T1 fixture.
- Original spelling is preserved in the tokens. LM normalization is separate (§7.2).

---

## 6. Corpus and key derivation

### 6.1 Control corpus (P2)

- **Candidate selection:**
  - Use TEI `div@type` values first. Inventory every distinct value, map it to the `genre` enum, and save the mapping to `config/genre_map.yaml`.
  - Fall back to title regexes (`to the reader`, `dedicat`, `epistle`, `in (praise|commendation) of`, `upon the`, `to (my|his|the) (worthy|honou?red|loving)`, …). Mark these with `genre_evidence = title_regex`.
- **Filters:**
  - date 1590–1640;
  - English;
  - not a target;
  - not a reprint or duplicate of a target (deduplicate by normalized-text MinHash at Jaccard ≥ 0.8).
- **Strata:**
  - **S1 (matched to T1):** dedications. Word count under `C_A` in [0.5 N_T1, 2 N_T1].
  - **S2 (matched to T2):** addresses to the reader, plus commendatory and prefatory verse. Word count in [0.5 N_T2, 2 N_T2].
- **Size:** aim for at least 200 texts per stratum. Report the actual counts. The smallest achievable p is 1/(n+1), so a stratum below 40 texts cannot reach significance after Holm correction. Flag that loudly if it happens.
- **Output:** `data/processed/controls_manifest.csv`, plus a random sample of 50 rows in `reports/control_sample_for_review.md`.
- **Pause for human review here** when running interactively. When unattended, proceed and flag in the report that the sample was not reviewed.

### 6.2 Mirror key menu (primary, P3)

Each feature is computed by the same code for targets and controls.

| ID | Feature | Value(s) | Requires |
|---|---|---|---|
| F1 | Line-group sizes, in order | sequence, e.g. (6, 2, 4) | `layout_fidelity != none`, 2–4 groups |
| F2 | Letter count of the title as printed | integer | title |
| F3 | Letter count of the signer's full name | integer | `author_attributed` |
| F4 | Gematria of the full signature or initials | integer | signature |
| F5 | Gematria of each single initial | integers | signature |
| F6 | Line-initial acrostic of the first *j* lines (j = 2–5) matching a number word or prefix | integer | line breaks |
| F7 | Line-initial acrostic of the first *j* **flush** lines only, and separately of the first *j* **indented** lines only (j = 2–5), matching a number word or prefix (PROTOCOL O8) | integers | recorded indentation (`Line.indent`), with both levels present |

- **Gematria** is simple ordinal on the 24-letter alphabet (I=J, U=V). The 26-letter alphabet is used only in the broad menu.
- **F6 lexicon.** A fixed list of number words and prefixes in period spellings (`one, two, twi, tri, three, foure, …, twelue`), read forward only. Write the lexicon to `config/number_lexicon.yaml` before any target is scored.

**Key templates.** Both templates apply to every text.

- **KT1, layout key:** the F1 sequence itself.
- **KT2, attested values:** any ordered sequence of length 2–3 with no repeated values, drawn from values attested by **at least two distinct features** among F2–F6. This mirrors T2's logic.
- Keep only key values from 1 to 30.

**Search space per text:** every key from KT1 and KT2 × the mirror convention set × `s = 0`. Log the number of (key, convention) pairs tried as `K_tried`. It is the multiplicity each text was given.

### 6.3 Broad key menu (sensitivity only)

The broad menu adds:

- word, line and letter counts of the whole text and its first line;
- digits and digit-sums of the date;
- syllables per line (the modal value);
- gematria on the 26-letter alphabet, and of full names;
- singly attested values;
- KT1 reversed and rotated;
- key lengths up to 4;
- start offsets `s ∈ {0, 1}`;
- the `ampersand` switch;
- reverse reading direction.

---

## 7. Coherence scoring (P1)

### 7.1 Language model

- **Training corpus:** EEBO-TCP texts (the given dataset if it is EEBO-TCP), dated 1580–1660.
- **Exclusions:** every target and every control text, plus their duplicates, are excluded from training. Hold out 5% of documents for validation.
- **Model:** a KenLM 5-gram with modified Kneser-Ney smoothing (`lmplz -o 5`), scored with the `kenlm` Python module.
  - Fallback if KenLM won't build: an interpolated Kneser-Ney model implemented in-repo, with identical scoring.
  - A 3-gram model is built too, for sensitivity.

### 7.2 Normalization (applied to the training data and to scored text alike)

- lowercase;
- `ſ→s`, `vv→w`, `v→u`, `j→i`;
- strip punctuation;
- expand `&` to `and`.

Spelling is not otherwise modernized.

### 7.3 Score and within-text calibration

- **Raw score:** `score(M) = log10 P(M | <s>) / L`. That is, mean log-probability per token, with a beginning-of-sentence marker and no end-of-sentence marker. Make both choices configurable.
- **Within-text null:** draw R = 2,000 random *order-preserving* subsequences of length L from the same token sequence. Choose L positions uniformly at random and sort them. Score each draw. Cache the results by (text, convention, L).
- **Feet: matched null** (`feet_null: matched`). The LM was trained on words, and a foot reaches it as syllable chunks, so a foot inside a longer word gives non-words ("lo·uing" → "lo uing"). Each foot is classed by how many of its chunks are word pieces (0, 1 or 2; the `·` mark in a foot shows where a word goes on), and every null draw takes as many feet of each class as the string it is compared with. A string is then neither rewarded nor penalised for landing on whole words. The cache key adds the class counts. `plain` (any feet) needs its own run_id.
- **Coherence excess:** `z(M) = (score(M) − mean_null) / sd_null`. Also record the percentile.
- **Minimum length:** messages with `L < 4` are not scored (`min_len` is configurable). A text where no key yields `L ≥ 4` drops out of the stratum, and the dropout count is reported.

### 7.4 Validating the proxy (before freezing)

- On the held-out documents, take natural contiguous word sequences of length L = 4–10. Compare them against random order-preserving subsequences from the same passages.
- Report ROC AUC by L.
- If AUC is below 0.80 at L = 7 (the T1 message length), stop and report. The proxy cannot detect coherence reliably at that length, so a negative result would be uninformative.

### 7.5 Known limitation (put this in the report)

The score is an **LM fit score**: how probable a 5-gram model finds a string's words in that order, against random picks from the same text. It mostly rewards familiar words in a familiar order and has no notion of a sentence. The report calls the strings "extracted strings"; "message" and "reading" are the proponent's words. It gives no credit for puns or cryptic references, such as reading EVER as E. Vere. A cipher whose meaning depends on such readings may score as incoherent. The lexical/name-hit proxy was considered and not adopted. No human reader checks the score; the report states this.

---

## 8. Statistical design

### 8.1 Per-text statistic

`Zmax(text)` = the maximum `z` over the text's mirror search space (§6.2). This applies to targets and controls alike.

Also record, for each target, `z_claimed`: the `z` of the claimed key under each convention in the mirror set. The fixed arm's statistic uses only the published splittings (§8.3); the other splittings are kept for a sensitivity row. The key-orders arm (§8.3a) records the `z` of every key order under the published splittings, in every scored unit of the stratum.

### 8.2 Primary tests

- **H1:** T1 against stratum S1. **H2:** T2 against stratum S2.
- `p = (1 + #{c : Zmax(c) ≥ Zmax(T)}) / (1 + n)`, one-sided. p is the target's **rank among these n controls**, the texts that passed the date, length, language and near-copy filters. It describes this set; it is not a sample from a wider population, and no interval is put on it.
- Both hypotheses use the key-orders arm's statistic instead of `Zmax` (§8.3a; config `primary_arm`): the best z over every order of the key numbers, in the stratum's units, under the published splittings, for the target and every control alike. H1 asks: do the 6 orders of 6, 2 and 4, counted in words, give T1 a higher best z than they give the dedications? H2 asks: do the 12 orders of two or three of 2, 9 and 11, counted in metrical feet, give T2 a higher best z than they give the S2 paratexts? Raw LM scores are never compared between texts (§7.3). The fixed and derived arms are reported as supporting.
- Apply Holm–Bonferroni across H1 and H2, with α = 0.05. Holm limits the chance of any false positive across the two tests; it does not make them one question. No combined p-value is reported.
- **Full-claim rule (H1 and H2).** A significant result supports only the narrow claim: the keys tried give the target an unusually fluent best string among texts of its kind. The full claim, that the claimed key itself stands out, counts as supported only if the hypothesis is significant after Holm **and** the claimed key's other-keys rank p (§8.6) is ≤ `full_claim.other_keys_alpha` (0.05): 6-2-4 among the three-number keys 1–30 that give T1 at least 4 words (2,360 of 27,000), 11-9 among the two-number skips 1–30 that give T2 at least 4 feet (190 of 900), published splittings, ties counted against the claimed key. The rule applies to any hypothesis tested in the reported or fixed arm; a derived-arm hypothesis would need none.
- **Clustered controls.** Many controls share a volume or an author. The report adds, per hypothesis, the rank p with one control per volume and one per author, picked at random 1,000 times (`clusters.draws`): the median p, its 5th–95th percentile range, and the smallest possible p for that many clusters. Unattributed texts count as their own author.

### 8.3a Key-orders arm (primary for H1 and H2)

- Give every S1 text the 6 orders of 6, 2 and 4, and every S2 text the 12 orders of two or three of 2, 9 and 11 (`key_orders`): every order of each target's published key numbers. No systematic search is reported, so the test charges for all of them; one co-author later read every order, with the targets known, and found no other grammatical string. The claimed key is one of them.
- Count them in the stratum's units (`counting_units`: S1 words; S2 metrical feet only, since 2026-12-18, the unit of the claim; words are also scored for S2, `sensitivity_units`, but enter no statistic), under the splittings of the target's published reading(s) (`claimed.*.conventions`), and take each text's best `z`. Targets get exactly the same.
- Every text in a stratum thus gets the same search: each S2 text 12 keys × 1 splitting × 1 unit = 12 tries; each S1 text 6 keys × 1 to 4 distinct splittings = 6 to 24 tries (T1: 12, the median). Every control gives a string of at least 4 units, so n = 107 for H1 (smallest p 1/108); for H2, 736 of the 741 give a string of at least 4 feet, so n = 736 (smallest p 1/737).
- What it does not charge for: choosing the numbers themselves (6, 2, 4 from T1's line groups; 2, 9, 11 from T2's printing), any search the proponent did not report, and the choice of the two texts.

### 8.3 Fixed-key arm (supporting)

- Apply 6-2-4 to every S1 control and 11-9 to every S2 control, under the splittings of the published readings (`claimed.*.conventions`). Take each control's maximum `z` over those splittings.
  - T1: initials split and the signature counted (both published readings end on the T of *T.T.*), hyphens split (*…Ever the Forth T*) or joined (*…Ever-living, Well-wishing T*), title either way (T1 has none). These four splittings give exactly the two published readings, and the other twelve give neither (`tests/test_review_changes.py`).
  - T2: title and signature left out, which gives the 40 feet.
- Compare against the target's maximum `z_claimed` over the same splittings. The report names the splitting and string each target statistic comes from.
- The best over all 16 mirror splittings is a sensitivity row (§8.7).
- Report the p-value computed the same way as in §8.2.

### 8.4 Structural secondary tests (P4)

Report each of the following among controls, with 95% intervals that resample whole volumes (2,000 resamples, `clusters.bootstrap`), since texts from one volume are not independent:

- (a) **Fixed-key arm** (published splittings): the rate of `exhaustion` and of `closure`.
- (b) **Derived-key arm:** the rate at which a text's highest-scoring key shows `exhaustion` or `closure`, and the rate at which *any* key in its search space does.
- (c) The distribution of `key_sum`, and how often derived keys share a common sum across two texts.

Compare (a) with analytic expectations under a uniform N, which also serve as a sanity check on the simulation:

| Key | Exhaustion holds when | Expected exhaustion rate | Expected strict closure rate |
|---|---|---|---|
| 6-2-4 | N mod 12 ∈ {0, 6, 8} | ≈ 3/12 | ≈ 1/12 |
| 11-9 | N mod 20 ∈ {0, 11} | ≈ 2/20 | ≈ 1/20 |

The secondary p-values form one family, corrected with Holm.

### 8.5 Positive control (power)

- **Planting:** in S1 and S2 controls, overwrite the tokens at a menu key's positions with a natural L-word phrase drawn from the held-out corpus.
- **Detection:** run the full pipeline on the planted texts and estimate the detection rate at α = 0.05 and at the Holm level α / 2 = 0.025. In the key-orders and fixed arms the phrase is planted where the claimed key reads, in the claimed unit; the statistic is the arm's own.
- **Power curve:** report power as a function of L.
- **Interpretation rule:** if power at the Holm level (p ≤ 0.025) is below 0.80 at the target's L, call a non-significant result **inconclusive**, not negative. The smaller of the two p-values must clear 0.025, so detection at 0.05 would overstate power (decided 2026-12-18).

### 8.6 Negative controls

- **Permutation:** permute the targets' word order 1,000 times and compute each target's primary statistic (now the best z over the key orders) for each permutation. This shows what the search procedure extracts from scrambled versions of the same vocabulary.
- **Other keys:** read each unpermuted target with every key of its claimed form, values 1–30 (T1: 27,000 three-number keys in words; T2: 900 two-number cycles in feet), each under the published splittings. Report how many keys reach the claimed key's `z`, overall and among keys with the same sum, and the claimed key's rank p = (1 + keys at or above it) / (1 + keys scored). Keys whose string is shorter than `min_len` are left out of the ranking (T1: 2,360 of 27,000 keys remain; T2: 190 of 900), and ties count against the claimed key. This rank p enters the full-claim rule for both targets (§8.2).

### 8.7 Sensitivity analyses

Re-run the primary tests under each of the following:

- the broad menu;
- the 3-gram LM;
- length windows [0.75, 1.33] and [0.33, 3];
- excluding Jonson-authored controls from S2;
- excluding `genre_evidence = title_regex` controls;
- `min_len` of 3 and of 5;
- the claimed key alone (fixed arm, supporting): best of all 16 mirror splittings instead of the published ones;
- H2 only: the poem test in words and feet, best of both (the design before 2026-12-18), and in words alone;
- H2 only: the S2 texts recorded line by line as verse (`layout_fidelity: verse_lines`), as T2 is;
- the plain feet null (`feet_null: plain`; a separate run_id).

---

## 9. Pre-registration and run order

1. **Ingest and validate.** Schema checks, fixture tests (§3), and transcription diffs.
2. **Build the control manifest.** Then pause for review (§6.1).
3. **Train the LM and validate the proxy** (§7.4).
4. **Freeze.**
   - Write `runs/<run_id>/analysis_plan.md`, containing the full config, menus, lexicon and genre map, and their SHA-256 hash. The control manifest and `texts.jsonl` are hashed too, so the list of comparison texts and their text are locked with the plan. So are the language models (`runs/_lm/kn_5gram.npz`, and `kn_3gram.npz` for sensitivity) and the held-out texts the planted phrases come from; a file that is missing is named as such. Folder paths of the computer used are left out of both files.
   - Until this point, **no coherence score may be computed on T1 or T2**. The T1 fixture checks tokens and positions only.
   - `analysis_plan.md` and `bundle.json` also carry `config/decisions_log.md` (hashed): every decision taken after seeing data, and the earlier runs that scored the targets.
5. **Run controls**, the positive control and the shuffled negative control.
6. **Unblind.** Score the targets. Then the other-keys negative control.
7. **Report.**

Any change after step 4 creates a new `run_id`. The report must list every run and every deviation from the frozen plan.

---

## 10. Implementation

### 10.1 Stack

- Python ≥ 3.11
- data and XML: `lxml`, `pandas`, `numpy`, `scipy`, `pyyaml`, `datasketch` (MinHash)
- language model: `kenlm` (pip from the KenLM GitHub archive, plus the `lmplz` binary)
- output and tooling: `matplotlib`, `jinja2`, `pytest`

Pin all versions in `pyproject.toml`. Set all random seeds from `config.seed`.

### 10.2 Layout

```
cipher-test/
├── README.md                     # this file
├── pyproject.toml
├── config/
│   ├── default.yaml              # all switches, seeds, thresholds, paths
│   ├── menus/{mirror,broad}.yaml
│   ├── genre_map.yaml
│   └── number_lexicon.yaml
├── data/{raw,interim,processed}/
├── src/cipher_test/
│   ├── ingest/{tei.py,jsonl.py,plaintext.py}
│   ├── corpus/{select.py,dedup.py,strata.py}
│   ├── tokenize.py               # conventions (§5.3)
│   ├── cipher.py                 # extraction + properties (§2)
│   ├── keys/{features.py,gematria.py,acrostic.py,templates.py,menus.py}
│   ├── coherence/{normalize.py,train_lm.py,score.py,null.py,validate.py}
│   ├── stats/{primary.py,structural.py,power.py,negative.py,sensitivity.py}
│   ├── freeze.py                 # analysis_plan + hash (§9)
│   └── report/{build.py,templates/}
├── tests/
│   ├── test_fixtures_t1.py       # §3.1 exact positions and tokens
│   ├── test_fixtures_t2.py       # §3.2 counts and gematria
│   ├── test_cipher.py            # property definitions, closure equivalence
│   ├── test_keys.py              # menus identical for targets and controls
│   ├── test_null.py              # analytic exhaustion and closure rates (§8.4)
│   └── test_no_leakage.py        # targets and controls absent from LM training
├── runs/<run_id>/                # frozen config, logs, raw scores (parquet)
├── reports/                      # report.md / .html / .pdf, results.json, figures/
├── source_docs/                  # proponent PDFs (A.–J.), project notes (reference only)
└── side_analyses/                # NOT part of this test: stylometry, exploratory scans
    ├── src/side_analyses/{stylometry,explore,cli.py,paths.py}
    ├── config/  data/  runs/  tests/
    └── reports/{stylometry,explore}/
```

### 10.3 CLI

```
python -m cipher_test ingest      --config config/default.yaml
python -m cipher_test controls    --config …        # writes manifest, pauses if interactive
python -m cipher_test train-lm    --config …
python -m cipher_test validate-lm --config …
python -m cipher_test freeze      --config …
python -m cipher_test run         --config … [--menu mirror|broad] [--arm orders|fixed|derived|all]
python -m cipher_test power       --run-id … [--arm orders|fixed|derived|all]   # after run
python -m cipher_test negative    --run-id … --arm shuffled                # after run
python -m cipher_test unblind     --run-id …
python -m cipher_test negative    --run-id … --arm other-keys              # after unblind
python -m cipher_test report      --run-id … [--no-pdf]   # also writes reports/report.pdf
```

Side analyses have their own entry point (`side-analyses` or `python -m side_analyses`):
`stylo-ingest`, `stylo-index`, `stylo-validate`, `stylo-freeze`, `stylo-run`, `stylo-report`,
`explore`.

---

## 11. Deliverables

`reports/report.md` (also rendered to HTML, and to PDF with every figure embedded) contains:

1. **Data summary.** Corpus size, stratum counts, genre-evidence breakdown, layout-fidelity coverage, and transcription diffs.
2. **Proxy validation.** AUC by L.
3. **Primary results.** The question each hypothesis asks, a table of the statistic per target, p-value (rank among the controls), Holm-adjusted p, and `n`, the splitting and string each target statistic comes from, the clustered p (one control per volume and per author), and the full-claim rule for H1. Include a null histogram with the target marked.
4. **Fixed-key arm** results.
5. **Structural secondary tests,** set against the analytic expectations.
6. **Power curve and negative controls.**
7. **Sensitivity table.** One row per analysis, showing how the p-values move.
8. **The 25 highest-scoring control extractions,** with their source, key, convention and extracted string. These show readers what chance coherence looks like.
9. **Multiplicity ledger.** `K_tried` for every text, including the targets.
10. **Limitations and open items.**
11. **Decisions made after seeing data, and earlier looks at the targets,** copied from the frozen `config/decisions_log.md`.

Machine-readable output goes to `reports/results.json`, and figures to `reports/figures/`.

---

## 12. Open items (need project-lead input)

| ID | Item | Agent behaviour until resolved |
|---|---|---|
| **O1** (blocking for T2 replication) | The proponent's exact counting rules for T2: which units are counted, whether the title and signature count, the start position, the expected message, and what role the two 2s play | Run the full mirror convention set and report every output. Treat the 2s only as attested values in KT2. |
| **O2** | The proponent's definition of "closed loop" | Report strict closure only. Leave `closure_alt` stubbed. |
| **O3** | The abstract says both keys sum to 20, but 6 + 2 + 4 = 12 | Report the computed `key_sum`. Do not test a "sum = 20" property for T1 unless the claim is clarified. |
| **O4** | Dataset identity, licence, and whether it preserves typographic line breaks | Detect and report `layout_fidelity` coverage. Warn if F1 or F6 are unavailable for more than 50% of controls. |

---

## 13. Guardrails for the agent

- **Symmetry.** Any freedom the targets get (features, templates, conventions, offsets), every control gets too. A test in `test_keys.py` must enforce this.
- **No tuning on targets.** Choose thresholds, lexicons, genre maps and menus before freezing. Never revise them because of target outputs.
- **No leakage.** Targets and controls must never appear in the LM's training data.
- **Report everything.** That includes failed fixtures, AUC below threshold, small strata and inconclusive power. A clean negative and an inconclusive result are different findings. Label them correctly.
- **Claim scope.** The report states statistical results about pattern frequency. It does not assert or deny authorship or intent.

## Done when

- [ ] All tests pass, including the T1 fixture and the no-leakage test.
- [ ] Proxy validation has been reported, and the freeze is recorded with its hash.
- [ ] H1 and H2 have been computed, with Holm adjustment, power and negative controls.
- [ ] Every sensitivity analysis in §8.7 is present in the report.
- [ ] `report.md` and `results.json` have been generated from a single command sequence on a clean checkout.
