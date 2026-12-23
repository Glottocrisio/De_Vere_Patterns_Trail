# Protocol: testing the counted-acrostic hypothesis

Working protocol for improving this project. It turns the methodological plan (sections 1–5
below) into concrete work items, records the decisions already made, and lists what is still
open. Read this before you change code, data or the frozen analysis plan. `README.md` stays the
detailed technical specification. Where the two disagree, this file records the newer decision
and README must be updated to match.

Status: draft v5, 2026-11-23. Repository refactor done (§6). O1 and O3 resolved from the
proponent's own note. O6 (feet counter) fixed and validated. O7 (feet arm for controls) done.
O8 decided and implemented: printed indentation recorded, F7 offered to every text. Next: re-ingest.

---

## 0. The hypothesis (main focus of the project)

Two Shakespearean paratexts are claimed to hide messages. Each message is read by skip-counting
words with a repeating key, and the key numbers are said to be encoded in the layout of each text:

| | T1: Sonnets dedication (1609) | T2: "To the Reader" (First Folio, 1623) |
|---|---|---|
| Key | **6-2-4** | **11-9-2** (decision 2026-11-22). The skip cycle is 11-9 over **metrical feet**. 2 is a multiplier: (11+9)×2 = 40 = feet in the poem (proponent's Supplementary Material B) |
| Key source | Line counts of the three stanzas: 6, 2, 4 | Each number encoded twice. 11: title letter count, gematria of B.I. 9: gematria of I, letters in "Ben Jonson". 2: left-margin acrostic T-W-O, gematria of B |
| Key sum | 12 | 22 |

**Question.** Could the grammatically coherent output produced by these keys be explained by
chance? "Chance" means what the same procedure, with the same freedoms, produces on comparable
period texts.

**Out of scope for the main test:** authorship, intent, and readings of words as names or
allusions (EVER → E. Vere). See §4.

---

## 1. Corpus assessment (done 2026-11-22)

### 1.1 What the two `Dataset*.pdf` files are

- `Dataset 8.1.1_pp_5_498_Single-text_editions_to_1623.pdf`: 494 pp., about 324k words extracted.
- `Dataset 8.2.1_pp_501_614_Collected_editions_to_1623.pdf`: 114 pp., about 79k words extracted.
- Source: Berger & Massai, *Paratexts in English Printed Drama to 1642* (Cambridge UP, 2014;
  DOI 10.1017/CBO9780511842801), organised by Greg number. The paratext transcriptions are
  diplomatic: original spelling, `|` for line breaks, and tags such as `[c …]`, `[i …]`, `[p …]`
  and `[mn …]`.
- The underlying period texts are in the public domain, but the editorial transcriptions are
  under copyright. Use them for analysis only, and don't redistribute extracted text.

### 1.2 Quality

| Aspect | Finding | Consequence |
|---|---|---|
| Spelling | Original spelling preserved (u/v, i/j, long forms) | Good. Matches the targets' orthography |
| Line breaks | Preserved with `\|` for title pages, dedications and verse | Good. Line-based key features (F1, F6) are computable |
| Stanza/group breaks | Shown only indirectly, through paragraph tags `[p …]` and indentation `[i …]` | F1 (group sizes) must be derived from the tags, not from blank lines |
| Truncation | `[ . . . ]` occurs 201× in 8.1.1 and 118× in 8.2.1. Long paratexts are abridged | Truncated texts have the wrong N. Exclude them, or mark them `complete=false` |
| Extraction | Two-column layout. Running heads (`[c] To the Reader.` repeated on each page), catchwords `[cw]`, signatures (`a.ij.`), footnote digits glued to words (`Edward4`, `Publius2`), lost macron/tilde characters (`c�teyned`) | Needs a column-aware, tag-aware parser. The old ingest split a single paratext into page fragments (e.g. Kyd's *Cornelia* dedication became records `_71` and `_72`). Fixed 2026-12-15 (step 1b) |
| Genre | Drama paratexts only. No sonnet sequences, poetry books or prose works | A genre mismatch with T1 (a dedication to a poetry book) |
| Dates | Up to 1623 only | Leaves out 1624–1640 of the planned 1590–1640 window |
| Targets present | T2 appears in 8.2.1 (F1, Greg III). T1 does not appear (it isn't drama) | Use the 8.2.1 transcription for the T2 diff, and exclude it from the controls |

### 1.3 Quantity

- The last run (`runs/20261018T140000Z`) ingested 236 records and kept **36 controls (S1 = 20,
  S2 = 16)**. Both strata are below 40, so Holm-adjusted significance can't be reached (minimum
  p = 1/(n+1)).
- The LM trained on this material had **AUC 0.557 at L = 7** (the threshold is 0.80). It can't
  tell real phrases from random word draws, so it is unusable as the coherence proxy.
- T1 is about 30 words long. Very few drama dedications are under 60 words, so S1 can't reach
  200 texts from this source, however well it is parsed.

### 1.4 Verdict

**Not sufficient on their own.** The PDFs are a good-quality source of *drama* paratexts up to
1623, once they are parsed properly. They are too small and too narrow in genre for the
controls, and far too small to train the language model.

---

## 2. Decisions taken (2026-11-22)

| # | Decision | Choice |
|---|---|---|
| D1 | Corpus | **Add EEBO-TCP Phase 1** (public domain). It supplies the non-drama paratexts for 1590–1640 used as controls, and the LM training corpus (1580–1660, with targets, controls and duplicates excluded). The Greg PDFs stay as a second, drama-only control stratum |
| D2 | Coherence measure | **LM score only**, with no human panel. Its validity rests on the held-out AUC check (§3, step 1c). Report it as a limitation that no human validation (inter-rater agreement, LM–human ρ) was done |
| D3 | Discoverer's search history | **Unknown.** The freedom is modelled with the broad key and convention menus. The selection of the two texts out of the many examined goes in the report as an unquantified limitation |
| D4 | T2 key | **11-9-2**, applied as skip cycle 11-9 on metrical feet, with multiplier 2. Done: `claimed.T2` in config, the CLI reads keys from config, and fixtures are in `tests/test_fixtures_t2.py` |
| D5 | Repository focus | The cipher test is the main project. Stylometry and other side analyses move to a separate folder (§6) |
| D6 | Report | The final report, with all graphs, is also produced as a **PDF** |

D2 was revised on 2026-12-16 (§2a, point 3) to add one blind reader who would check the LM score on
control strings. That check was dropped on 2026-12-23, before it was run, so D2 stands as first
written: LM score only, no human validation.

## 2a. Review of 2026-12-16

An outside review raised six criticisms. All six were accepted, the third in part, and acted on
before the freeze. No target was scored for any of them. Each change is listed in
`config/decisions_log.md`.

1. **The H1 endpoint is narrower than the claim.** Since H1 moved to the fixed arm (§3, step
   1a, "Effective n"), it asks whether 6-2-4 gives T1 an unusually high z among the
   dedications, not whether the procedure, including reading a key off the page, does. A
   significant H1 would support only the narrow claim.
   *Change:* the analysis plan and the report state each hypothesis's question. A rule fixed
   now: the full claim for T1 counts as supported only if H1 is significant after Holm **and**
   6-2-4's rank p among all 27,000 three-number keys 1–30 on T1 is at most 0.05
   (`full_claim.other_keys_alpha`; other-keys control, after unblind). The rule applies to any
   hypothesis tested in the fixed or key-orders arm; since 2026-12-18 both H1 and H2 are in
   the key-orders arm, so it covers both (11-9 among the two-number skips in feet on T2), and
   the keys ranked are those that give a string of at least `min_len` (2,360 of 27,000 for T1,
   190 of 900 for T2; ties count against the claimed key). The exploratory Fisher
   combination is removed, since it did merge H1 and H2 into one number. Holm stays: it limits
   the chance of any false positive across the two tests and does not need them to ask the
   same question.
2. **"Best of sixteen" can crown another string.** The fixed arm took the best of all 16
   splittings, which can be a string other than the published reading.
   *Change:* the fixed arm reads only the splittings of the published readings, for the target
   and every control alike (`claimed.<T>.conventions`). T1: initials split and the signature
   counted (both published readings end on the *T* of *T.T.*; source B), hyphens split
   (*…Ever the Forth T*) or joined (*…Ever-living, Well-wishing T*), title either way since T1
   has none. These four splittings give exactly the two published readings, and the other
   twelve give neither (`tests/test_review_changes.py`). T2: title and signature left out (the
   40 feet). Best of 16 becomes a sensitivity row, and the report names the splitting and
   string each target statistic comes from. The other-keys control uses the same splittings.
   (The review described the first reading as leaving the signature out; source B gives
   *…Ever the Forth T*, with the T from the signature.)
3. **The LM is a weak stand-in for a message.** *Partly accepted.* The LM sees only the
   string: a message at skip positions is the same input as a contiguous phrase, and the LM
   check's random picks are the same draws as the test's null, so the check fits the test
   better than the review says. Accepted: a 5-gram rewards common words in a familiar order and
   has no notion of a sentence, and "message" or "reading" claims more than the score measures.
   *Change:* the report calls the score an "LM fit score" and the strings "extracted strings".
   New blind reader check, `cipher-test reader-check` (README §7.6), after `run` and before
   `unblind`: per stratum, 25 top-scoring and 25 random control strings of the primary arm,
   shuffled, without scores. The reader marks each `y` or `n`; the report gives the share
   marked in each group and the AUC of z for the marks. (Reader check dropped: "Decided
   2026-12-23".)
4. **Feet are scored as pieces the LM never saw.** A foot inside a longer word reaches the LM
   as non-words ("lo uing"), so feet that land on whole words score higher.
   *Change:* feet now mark word pieces with `·` (`lo·uing`, `·uer had`); the LM still sees the
   same chunks, so scores are unchanged. With `feet_null: matched`, every null draw has as many
   feet with 0, 1 and 2 piece chunks as the string it is compared with. T2's claimed string has
   two piece feet (*uer* ends *Grauer* and *euer*) and two whole-word feet; the smoke-run note
   of 2026-12-15 that called it all monosyllables was wrong. The maximum over words and feet in
   S2 stays: every text gets it, and the unit was part of the proponent's freedom. (Superseded
   on 2026-12-18: S2 counts in feet only; "Decided 2026-12-18 (later)" in §2.)
5. **The p ranks this corpus, and the controls cluster.** S1's 114 controls come from 84
   volumes and 77 attributed authors; S2's 755 from 426 volumes. The planned Clopper–Pearson
   interval treats them as independent.
   *Change:* p is described as a rank among these controls, with no interval (the planned
   Clopper–Pearson interval on it, step 2, is dropped). New: the rank p with one control per
   volume and one per author (median and 5–95% range over 1,000 picks), and structural rates
   with intervals that resample volumes (2,000 resamples) instead of Clopper–Pearson.
6. **Choices made with the corpus in view; the October target scores are easy to miss.**
   *Change:* `config/decisions_log.md` lists, with dates, every decision taken after seeing
   data, what had been seen, and the two October runs that scored the targets with an LM that
   failed its check. The freeze hashes it and copies it into `analysis_plan.md` and
   `bundle.json`, and the report prints it (§11).

**Smoke run of the changes** (2026-12-16, current controls, R = 200, no target touched; a check,
not a result):

| check | plain feet null | matched feet null |
|---|---|---|
| S2, 11-9 in feet (165 of 200 controls scored): Spearman of z with the share of whole-word feet | **0.45** | **−0.06** |
| S2 derived (104 controls): Zmax median / 95th pct / max | 0.80 / 2.09 / 2.88 | 0.75 / 2.00 / 2.34 |
| S2 derived: best string in feet / share of whole-word feet in those strings | 52 / 0.48 | 48 / 0.42 |
| S2 derived: seconds per control | 1.4 | 1.2 |

Under the plain null, a feet string's z rose with how many of its feet were whole words (point
4 was a real bias); the matched null removes that. S1 fixed arm under the published
splittings: 113 of 114 controls have a statistic, as under all 16; they come from 83 volumes,
so the one-per-volume p can still reach 1/84 ≈ 0.012, under Holm's 0.025. Power, a few plants
only: S1 fixed at L = 7, 5 of 10 detected, but only 3 controls can host a 7-word plant
(6-2-4 reads exactly 7 body words only when N is 30 or 31); S2 derived in feet at L = 8 with
the matched null, 3 of 6 (1 of 6 with the plain null on 2026-12-15). The full power run at
the freeze uses 40 plants per length.

---

## 3. Work plan, mapped to the methodological plan

Each step has a **done-when** criterion. Steps 1–3 must be finished before the analysis is
frozen.

### Step 1: Measure coherence with a rule fixed in advance

- **1a. Corpus ingest (EEBO-TCP).** Get the TCP Phase 1 XML. Extract `<div type>` paratexts
  (dedication, to the reader, commendatory/prefatory verse) dated 1590–1640, keeping `<lb/>`,
  `<l>`, `<lg>`, `<head>`, `<signed>`.
  *Done when:* each stratum has n ≥ 200 if possible, and in any case n ≥ 40. Counts reported.

  **Progress (2026-11-23).**
  - **Tooling:** `cipher-test select-tcp` writes a seeded manifest, and `fetch-tcp` downloads it
    from the TCP GitHub repositories into `data/raw/tcp/`. `ingest` reads TCP through
    `ingest_tcp_dir`.
  - **Ingest rules:**
    - only paratext genres are kept;
    - the body excludes headings, signatures, notes and page furniture, and TCP gap
      placeholders are stripped;
    - the year comes from TCP metadata;
    - the signer comes from a full-name signature, or else from the book's author for
      dedications and addresses (but not for printers' addresses);
    - the target volumes A11954 and A12043 are excluded entirely, and so is A12044, a second
      TCP transcription of the 1609 Sonnets that also contains T1 (added 2026-12-15);
    - ambiguous div types (`verse`, `poem`, `preface`) count only inside `<front>`;
    - controls must be English (`min_english_ratio` 0.10, applied to all sources).
  - **Genre map:** gained the TCP types `encomium`, `printer_to_the_reader`, `author_to_book`
    and the others in the list.

  | Controls by source | S1 dedications | S2 reader/verse |
  |---|---|---|
  | Greg drama only (before) | 20 | 16 |
  | Greg + TCP pilot (500 seeded texts, 1590–1640, 223 MB) | 28 | 55 |
  | Projected from the pilot for all free 1590–1640 texts | ≈ 95 | ≈ 390 |
  | Greg + all 4,749 free TCP texts 1590–1640 (1.78 GB; 2026-12-15) | 132 | 758 |
  | The same after the Greg parser rewrite (step 1b, 2026-12-15) | **114** | **755** |

  **Full download (2026-12-15).** `select-tcp` + `fetch-tcp` fetched all 4,749 free TCP texts
  for 1590–1640 (the target volumes excluded) in 82 minutes, with no failures. That is 1.78 GB;
  an earlier note here said about 3.1 GB, which was too high. `ingest` then gave 6,830 TCP
  paratext records, and `controls` gave S1 = 132 and S2 = 758 after dropping 166 near-duplicates
  (`dedup_jaccard`). The run was unattended, so the regenerated 50-row review sample
  (`reports/control_sample_for_review.md`) has not been checked by hand. The pilot-era outputs
  are kept in `runs/_pilot_20261215/`.

  Without the front-matter rule, S2 had looked like 290. 216 of those were ordinary body poems
  (TCP `verse` divs), so that figure was wrong. S1 is limited by T1's length window (15–60
  words): very few dedications are that short. Some of the TCP ones found are genuinely
  T1-like inscription dedications (e.g. A01076, A19165). The full download left S1 at 132, and
  the Greg parser rewrite (1b) brought it to 114: above the minimum of 40, below the target of
  200. Options: accept n = 114 and report it, or widen S1's window as a pre-registered
  sensitivity analysis.

  **Effective n of the derived arm (found 2026-12-15, while writing the power code).** A
  control whose mirror search space gives no message of at least `min_len` drops out of the
  derived arm (README §6). The report used to show only the manifest counts; it now shows
  both. On the current controls:

  | | manifest n | with any key | dropped |
  |---|---|---|---|
  | S1 | 114 | **4** | 110 |
  | S2 | 755 | **104** | 651 |

  In S1, 86 controls are TCP prose with no line breaks, so F1 (line-group sizes) is
  unavailable. Another 24 have lines but only one group, and F1 needs 2–4. KT2 keys need a
  value attested by two features, which is rare. Only 4 controls have any key at all. So H1, T1 against S1 in the derived
  arm, has n = 4, and its smallest possible p is 1/5 = 0.2: **H1 cannot be significant as
  the controls stand.** The fixed-key arm (6-2-4 applied to every S1 control) keeps all 114.
  S2 (n = 104) is above 40.
  A wider window helps little. Of the 3,325 dedications that pass selection, 4 have a key at
  15–60 words, 4 + 7 = 11 at 10–90 words (the wide sensitivity window), and 92 at any length.
  The options were: (a) accept and report H1 as unable to reach significance (power 0);
  (b) build S1 from lineated dedications only; (c) make the fixed-key arm primary for H1;
  (d) count a control with no key as "the procedure finds nothing" (Zmax = −∞). Option (d) was
  rejected: TCP's missing line breaks are a transcription gap, not a property of the texts, so
  it would bias p downwards.
  **Decided 2026-12-16: (c).** H1's primary test is the fixed-key arm. Its statistic is T1's
  best z of 6-2-4 over the splittings of the two published readings (all 16 mirror
  conventions until the review of 2026-12-16, §2a); each S1 control gets the same with 6-2-4
  applied to it. 113 of the 114 S1 controls give a message of at least `min_len` (one is too
  short), so H1's smallest possible p is 1/114 ≈ 0.009. H2 keeps the derived arm (n = 104;
  reconsidered and kept on 2026-12-17, below), with Holm across H1 and H2 as before. Each hypothesis's other arm is reported as supporting,
  outside the Holm family. H1's derived arm, with n = 4, is shown with its smallest possible
  p (0.2).
  What this changes: the fixed arm asks whether 6-2-4 applied to ordinary dedications gives
  text as coherent as it gives in T1. It does not model the freedom to pick 6-2-4 from T1's
  layout in the first place. That freedom is tested by the other-keys control (step 2, kind 3:
  where 6-2-4 ranks among all 27,000 3-number keys on T1), which therefore matters more for
  H1 than before.
  Code: config `primary_arm: {H1: fixed, H2: derived}`, which is frozen with the run and
  stated in `analysis_plan.md`. The report's primary table, figures and sensitivity table
  follow it; the "inconclusive" rule uses the primary arm's power.
  **Reconsidered 2026-12-17: H2 keeps the derived arm.** After a co-author's review (the
  published string comes from feet; a draft of the research statement wrongly called the poem
  test word-level), H2 was switched to the fixed arm (11-9 in feet; 637 of 755 S2 controls give
  a string) and switched back the same day. Reason for keeping the derived arm: 11-9 was chosen
  with T2 in view. The proponent reports trying the other orders of the attested numbers (2-9,
  9-2, 2-11, 11-2, 9-11) and keeping the one that read well. T2's derived search gives exactly
  the 12 orders of 2, 9 and 11, under 12 splittings, in words and feet (288 combinations),
  including 11-9 in feet; every control gets the same freedom from its own features. The
  fixed arm instead compares a key selected on T2 with the same key unselected on the
  controls, which favours T2, and the other-keys rank cannot correct that (a key kept because
  it read well ranks high among keys by construction). The derived search is not word-level:
  the published reading in feet is inside it, z is calibrated within text and unit, and the
  matched feet null removes the whole-word advantage (smoke run: the best string came from feet
  for 48 of the 104 controls). Cost: n = 104 (smallest possible p 1/105 ≈ 0.0095) and lower
  power than one fixed key. The fixed arm (11-9 in feet) is reported as supporting. Kept from
  the same day: the power report's target length for T2 is 4 feet, not 8 (the words of its
  message), so the "inconclusive" rule for H2 reads the power at 4 feet; the freeze now hashes
  the control manifest and `texts.jsonl`; the unused `open_items.O1` unit lines are gone. No
  target was scored.
  **Decided 2026-12-18: both hypotheses in the key-orders arm.** A second outside review
  (six comments, five accepted at least in part) showed that the derived arm did not give T2
  and its controls the same freedom. Counting keys, with nothing scored: T2's derived search has
  12 keys × 12 splittings × 2 units = 288 tries; of the 104 S2 controls with a key, 102 have
  one key, 1 has two and 1 has twelve, a median of 8 tries; only 2 of the 755 S2 texts have any
  value attested twice. A best-of-288 sits well above a best-of-8 with no message anywhere, so
  the derived arm favoured T2. The note of 2026-12-17 above, that the derived search charges T2
  for its freedom, was wrong. The review also noted that the fixed-key reasoning was applied to
  T2 only: 6-2-4 was also chosen with its target in view.
  *Change:* a third arm, `orders` (config `key_orders`, `primary_arm: {H1: orders, H2:
  orders}`). No systematic search for either key is reported, so every text in a stratum gets
  every order of its target's published key numbers:
  S1 the 6 orders of 6, 2, 4, in words; S2 the 12 orders of two or three of 2, 9, 11, in words
  and feet; both under the splittings of the target's published reading(s); statistic, the best
  z. With all 16 splittings T2 would still get 288 tries against a median of 96 for the S2
  controls (T2's title, signature and initials make more splittings differ); with the published
  splitting every S2 text gets exactly 24 tries, as T2 does. S1 texts get 6 to 24 (T1: 12, the
  median). Every control gives a string: n = 114 for H1 (smallest p 1/115) and 755 for H2
  (smallest p 1/756); after the TEI-reader fix the same day (below), 107 (1/108) and 741
  (1/742). The fixed and derived arms stay as supporting. The full-claim rule now
  covers both targets. The shuffled-target control computes each target's primary statistic.
  Power plants the phrase where the claimed key reads, and the statistic is the best z over the
  key orders. Not charged for: the choice of the numbers themselves, any search that was not
  reported, and the choice of the two texts.
  *Correction, same day.* This arm was first called `reported` (config `reported_keys`), on the
  premise, also in the note of 2026-12-17 above, that the proponent reports trying the other
  orders and keeping the one that read well. The co-authors' research statement (v3, section
  "Prior exploration") says otherwise: Rollett describes finding his key by eye, Armstrong
  does not report her method, and no systematic search is reported; one of the co-authors read
  all of these orders on 25–26 October 2026, with the targets known, and found no other
  grammatical string. The design is unchanged (every order of the published key numbers, the
  same for every text); only the name and the stated reason changed. Arm `orders`, config
  `key_orders`, outputs `target_orders.parquet` and `k_tried_orders.json`; report label "every
  order of 6, 2, 4 (6 keys)" and "every order of 2, 9, 11 (12 keys)".
  Same day: the "inconclusive" rule reads power at the Holm level (p ≤ 0.025), not at 0.05, since
  the smaller p must clear 0.025; the model check's figures at 4, 5 and 6 words (0.747, 0.782,
  0.797, below the 0.80 bar; `runs/_lm/proxy_auc.json`) are reported, since controls are scored
  from 4 words; neither the Second Folio (1632; not in the corpus) nor Benson's 1640 *Poems*
  (A12034; in the corpus, not picked for training) is in the training set, and a search of all
  1,596 training books found neither target's wording. No target was scored.
  **Fixed 2026-12-18: TEI reader.** Checking how feet are counted in the controls showed two
  faults in how EEBO-TCP files were read (`ingest/tei.py`). (a) Only `<l>` inside a top-level
  `<lg>` or `<sp>` was read as a verse line. TCP often puts the lines of a short poem directly
  in the `<div>`, and those poems were stored as one line: their feet ran on across line ends,
  while T2's restart at each line. In the old S2, 335 verse texts were stored this way; in 60 of
  them the feet came out the same, and in the median one only 37% of feet stayed in place (any
  line with an odd syllable count shifts the pairing for the rest of the text). They also had
  no line features in the derived arm. (b) In a div with an `<lg>`, prose beside it was dropped:
  8 S1 and 15 S2 controls had been cut down to a verse passage (a median of 3–32% of their
  text). *Change:* verse lines are read wherever they sit (`<lg>`, bare in the div, nested in
  `<q>`); prose beside verse is kept; a text that mixes the two keeps every word and its verse
  line breaks but is marked `layout_fidelity: none`, so line features are not offered for it
  (tests in `tests/test_tcp.py`). A div with no verse is read as before. Rebuilt `texts.jsonl`
  and the manifest (old files in `data/processed/backup_before_reader_fix_2026-12-18/`): 1,467
  TCP records changed and 5 are new; 182 of the changed ones differ in wording (mostly prose
  recovered), the rest only in line breaks. S1 114 → 107 (84 → 79 volumes, 77 → 71 attributed
  authors), S2 755 → 741 (426 → 414 volumes). The 7 + 15 controls that left are the cut-down
  ones, which at full length exceed the length window; one S2 text entered (33 → 80 words). No
  control now comes from a training volume and the near-duplicate pairs are unchanged (205), so
  the LM stands as trained. Counts now (positions only, no score): key-orders arm, all 107 and
  all 741 give a string (smallest p 1/108 ≈ 0.009 and 1/742 ≈ 0.0013; one per volume, 1/80 and
  1/415), tries as before (S1 6–24, median 12; S2 24); fixed arm, 106 of 107 (6-2-4) and 632 of
  741 (11-9 in feet); derived arm, 4 of 107 and 91 of 741 yield a key (89 one key, 1 two, 1
  twelve; median 8 tries against T2's 288), and still 2 S2 texts have two values each attested
  twice. The other-keys counts (2,360 and 190) concern the targets and do not change. The
  control sample sign-off must be redone on the new manifest (done 2026-12-23). No target was
  scored.
  **Decided 2026-12-18 (later): H2 in metrical feet only.** The claim counts 11-9 in feet, with
  (11+9)×2 = 40 feet, and the one reported look at other keys on T2 (Colombo, October 2026) was
  also in feet. Counting in words as well gave every S2 text 12 extra tries in a unit the claim
  does not use, which raises the controls' best scores and lowers power. *Change:*
  `counting_units.S2: [metrical_feet]`, for every arm; words are still scored for S2 and T2
  (`sensitivity_units`) but enter no statistic, K_tried, power or shuffle. New sensitivity rows,
  H2 only: the best over words and feet (the design until now), words alone, and the S2 texts
  recorded line by line as verse, as T2 is (514 of 741). Cost: the test no longer charges T2 for
  choosing feet as its unit (stated as a limitation; the words-and-feet row shows whether it
  matters). Counts (positions only): key-orders arm, 12 tries per S2 text (T2: 12); 736 of 741
  give a string of at least 4 feet (smallest p 1/737 ≈ 0.0014); derived arm, T2 144 tries
  against a median of 4. Tests: `tests/test_units.py`, `tests/test_power_negative.py`. No target
  was scored.
  **Decided 2026-12-23: three open points closed before the freeze.** No target was scored.
  (a) *Reader check dropped.* The research statement no longer includes the blind reader check of
  2026-12-16 (§2a, point 3), so it leaves the plan as well; it had never been run. Its command,
  report section, config block and tests are removed. Cost: no person checks whether the strings
  the model scores high read as phrases. The report states this as a limitation. (b) *Replication
  deferred.* Step 5 is left to a later study: no list was fixed, the statement does not promise
  one, and neither test depends on it. (c) *No English filter on the LM volumes.* The model in
  `runs/_lm/` stays as trained. It passes its check (0.825 at L = 7, 0.846 at L = 8, against
  0.80); the filter was expected to add about 0.02 and would need a retrained and rechecked model.
  Also fixed on 2026-12-15: gematria and letter counts crashed on letters outside A–Z (a Greek
  Φ in one signature). They now fold accents (É → E), split Æ/Œ, and ignore other scripts.
  TCP rarely marks indentation, so F7 is available mainly for the Greg controls. State this in
  the report.

  **LM:** `train-lm` now trains on whole TCP volumes from 1580–1660 (`lm_source: tcp`). It
  excludes target volumes, every volume that supplies a control, and (since 2026-12-15) every
  volume holding a near-duplicate of a control (`controls` writes these to
  `data/processed/controls_duplicates.csv`). It sets held-out volumes aside first, and caps
  training at `lm_max_tokens` (60M since 2026-12-15; 2M before, then briefly
  40M). Then `validate-lm` must pass AUC ≥ 0.80 at every gate length:
  L = 7 (T1's message) and L = 8 (T2's message as scored, feet split into syllable chunks).
  It uses 1000 contiguous and 1000 random sequences per L (`lm_auc_min`, `lm_gate_lengths`,
  `lm_auc_samples` in config). The model is now proper interpolated modified Kneser–Ney
  (`coherence/kneser_ney.py`). Lower orders use continuation counts, n-grams starting with `<s>`
  keep raw counts, the discounts are estimated per order, and the backoff weight is exact. The
  earlier approximation is kept for comparison: `validate-lm --scorer approx`. Comparison runs
  (`--scorer approx`, or `--samples N`) leave the gate files alone.

  **Backend (2026-12-13):** `lm_backend: compact`, the default, stores the same modified-KN model
  as 64-bit hashed n-gram keys in sorted NumPy arrays (`coherence/compact_kn.py`, files
  `kn_<order>gram.npz`). `lm_backend: dict` keeps the dict model (`kn_<order>gram.json`).
  Tests check that both give the same probabilities and sentence scores
  (`tests/test_compact_kn.py`). The approximate scorer exists only in the dict model. On the
  2M pilot set the compact model gives the dict model's gate figures to four decimals. It trains
  in 36 s instead of 109 s, peaks at 0.68 GB instead of 1.7 GB, and its 5-gram file is 125 MB
  instead of 325 MB. `train-lm --max-tokens N` overrides the budget for one run.
  On 2026-12-15 the trainer was rewritten to count one order at a time, from the highest down,
  with 32-bit word ids. It builds identical tables (checked on the pilot) and needs about 110
  bytes per training token at peak instead of about 150–180.

  **LM result on the full TCP download (2026-12-15): the proxy passes the gate.** `ingest` and
  `controls` were rerun first, so control volumes among the new texts are excluded from the LM.
  214 volumes are held out. The first run read 40.0M tokens from 1,006 volumes (12 minutes, peak
  4.5 GB). Its L = 7 margin was only about one standard error, so the budget was raised to 60M:
  60.0M tokens from 1,596 volumes, with the same held-out volumes and the 40M training volumes
  as its first part (20 minutes, peak 6.4 GB). `validate-lm`, 1000 + 1000 samples:

  | AUC at L | 4 | 5 | 6 | **7** | **8** | 9 | 10 |
  |---|---|---|---|---|---|---|---|
  | Full TCP, modified KN, 40M tokens | 0.738 | 0.769 | 0.784 | **0.812** | **0.832** | 0.817 | 0.826 |
  | Full TCP, modified KN, 60M tokens (gate, current) | 0.748 | 0.782 | 0.797 | **0.825** | **0.846** | 0.827 | 0.837 |

  - **PASS at both gate lengths.** At 60M the L = 7 margin is about 2.5 standard errors (about
    ±0.010 at 1000 samples). Other draws and held-out subsets give 0.816 to 0.820 at L = 7
    (0.7995 to 0.815 at 40M). The gain from 40M to 60M, +0.012 to +0.014, is what the learning
    curve predicted.
  - **English-only held-out volumes** (204 of 214): 0.840 at L = 7 and 0.873 at L = 8 at 60M
    (0.827 and 0.864 at 40M). The same draws on all held-out volumes give 0.820 and 0.854
    (0.807 and 0.840 at 40M).
  - The 40M model and its gate files are kept in `runs/_lm_20261215_40M/`.
  - **No target text in the LM** (checked for both models). All 4,760 volumes were searched for
    phrases of T1 and T2, with the long s (ſ) normalised. T2 occurs only in A11954, and T1 only in A12043 and A12044, all
    three excluded. A12044 is a second TCP transcription of the 1609 Sonnets, and it was not on
    the target list. It is now excluded from ingest, the LM and any lexicon rebuild, and
    everything was rerun. The 40M run before that fix gave 0.818 and 0.849
    (`runs/_lm_20261215_40M_before_A12044/`); it had not read A12044. The frozen lexicon
    was built from 21 other files and is unaffected.
  - **No reprint effect.** EEBO-TCP holds several editions of some works, so a held-out volume
    may reprint a training volume. At 40M the median held-out volume shares 4.4% of its 5-grams
    with the training text; 11 of 214 share over 30%, and 6 over 50%. Without the 6: 0.7995 at
    L = 7 and 0.828 at L = 8; without the 11: 0.815 and 0.832 (all: 0.807 and 0.840). At 60M the
    median is 5.8%, with 15 over 30% and 9 over 50%. Without the 9: 0.818 and 0.836; without the
    15: 0.816 and 0.839 (all: 0.820 and 0.854). These shifts are within sampling noise, so
    reprints do not inflate the gate.
  - **Why the jump from the pilot figures.** Learning curve on the new split, with the same
    held-out volumes and draws (the 40M and 60M columns are the models above):

  | Training tokens | 2M | 8M | 18.5M | 40M | 60M |
  |---|---|---|---|---|---|
  | AUC L = 7, all 214 held-out | 0.713 | 0.756 | 0.781 | 0.807 | **0.820** |
  | AUC L = 7, 204 English held-out | 0.727 | 0.772 | 0.800 | 0.827 | **0.840** |
  | AUC L = 8, all 214 held-out | 0.747 | 0.787 | 0.815 | 0.840 | **0.854** |
  | AUC L = 8, 204 English held-out | 0.780 | 0.813 | 0.843 | 0.864 | **0.873** |

    At equal training size, the new held-out set scores about 0.03 higher than the pilot's 24
    volumes (0.713 against 0.681 at 2M; 0.781 against 0.745 at 18.5M). The small pilot set was
    harder, so the pilot extrapolation was too pessimistic. AUC still grows about 0.022 per
    doubling of the training text, with no sign of levelling off.

  **History: LM result on the TCP pilot (2026-12-13), superseded by the full download above.
  The proxy failed the gate.** Training used 2,000,012
  tokens from 74 TCP volumes, with 24 volumes held out. All rows below score the same trained
  counts and the same held-out volumes.

  | AUC at L | 4 | 5 | 6 | **7** | **8** | 9 | 10 |
  |---|---|---|---|---|---|---|---|
  | Greg paratexts, approximate KN, 200 samples (2026-10-18) | 0.454 | 0.616 | 0.599 | **0.557** | **0.586** | 0.577 | 0.628 |
  | TCP pilot, approximate KN, 200 samples | 0.625 | 0.679 | 0.683 | **0.707** | **0.676** | 0.772 | 0.678 |
  | TCP pilot, approximate KN, 1000 samples | 0.628 | 0.639 | 0.658 | **0.671** | **0.710** | 0.716 | 0.702 |
  | TCP pilot, modified KN, 1000 samples (gate) | 0.620 | 0.631 | 0.655 | **0.665** | **0.710** | 0.710 | 0.700 |

  - The 200-sample 0.707 at L = 7 was a lucky draw. With 1000 samples the standard error is
    about ±0.012, and the true value is about 0.67.
  - **Correct smoothing changes nothing.** The two scorers are within 0.006 of each other at
    every length. So the shortfall is not caused by the Kneser–Ney approximation.
  - The refactored approximate scorer reproduces the morning's 200-sample figures to four
    decimals, so the comparison is like for like.
  - The compact backend reproduces the gate row exactly (0.6655 at L = 7, 0.7102 at L = 8).
    `runs/_lm/` now holds the compact 2M model and these gate files.

  **What limits the proxy: training size.** Learning curve with modified KN. Training sets are
  nested prefixes of the same volume order, scored against the same held-out volumes and the
  same 1000 + 1000 draws per L. Draws are only at L = 7 and 8, so the figures differ from the
  table above by sampling noise. Up to 2M the dict model was used; from 4M the compact model,
  which gives the same 2M figures to four decimals. 18.5M is all 454 training volumes of the
  pilot. English held-out means `english_ratio` ≥ 0.10 (`min_english_ratio`).

  | Training tokens (volumes) | 0.25M (14) | 0.5M (20) | 1M (39) | 2M (74) | 4M | 8M | 18.5M (454) |
  |---|---|---|---|---|---|---|---|
  | AUC L = 7, all 24 held-out | 0.620 | 0.636 | 0.661 | 0.681 | 0.700 | 0.721 | **0.745** |
  | AUC L = 7, 22 English held-out | 0.639 | 0.660 | 0.687 | 0.712 | 0.736 | 0.757 | **0.782** |
  | AUC L = 8, all 24 held-out | 0.642 | 0.660 | 0.689 | 0.714 | 0.729 | 0.745 | **0.768** |
  | AUC L = 8, 22 English held-out | 0.652 | 0.673 | 0.702 | 0.730 | 0.747 | 0.762 | **0.794** |

  - **AUC keeps rising, by about 0.02 per doubling from 2M to 18.5M** (0.025 per doubling
    below 2M). The curve is flattening only slowly.
  - **The whole pilot is not enough.** At 18.5M tokens the gate would give 0.745 (L = 7) and
    0.768 (L = 8) on all held-out volumes, and 0.782 and 0.794 on the English ones.
  - Extrapolating 0.02 per doubling: with English-only held-out volumes, about 23M (L = 8) to
    35M (L = 7) tokens; with all held-out volumes, about 70M (L = 8) to 125M (L = 7). Both are
    optimistic if the curve flattens further.
  - **Non-English volumes.** Two held-out volumes (A04857, A06792) and three of the first 74
    training volumes (A01429, A19578, A20781) are Latin. They cost about 0.02–0.04 AUC at
    every size.
  - `tcp_lm_plan` does not filter by language. Applying the controls' English filter
    (`min_english_ratio`) to LM training and held-out volumes is cheap and defensible, and it
    decides whether about 35M or over 100M tokens are needed. Not yet done. It changes the
    gate's held-out set, so decide it before the freeze.

  **Next steps (2026-12-15):**
  - The gate passes at 60M with a margin of about 2.5 standard errors at L = 7. The 60M model in
    `runs/_lm/` is the one to freeze, unless the corpus or the language filter changes first.
  - The English filter on LM volumes would add about +0.02 more at L = 7. It changes the
    held-out set, so it must be decided before the freeze. (Decided 2026-12-23: not applied.)
  - 80M tokens would need about 8.8 GB at peak. That is beyond the RAM usually free on this
    machine, and the 60M margin makes it unnecessary.
  - Raising `lm_auc_samples` after seeing these results would only narrow the error bar around
    the same values; it is not a way to gain margin.

  The October model is kept in `runs/_lm_20261018_greg/`. The morning's 200-sample approximate
  results are in `runs/_lm_20261213_approxkn/`.

  **Memory:** compact backend, per-order trainer (2026-12-15), orders 5 and 3. At 40M tokens,
  `train-lm` peaks at 4.5 GB and `validate-lm` at 2.1 GB; the model files are 1.8 GB (5-gram)
  and 0.4 GB (3-gram). At 60M tokens: 6.4 GB and 2.9 GB, with files of 2.6 GB and 0.5 GB. With
  only about 4 GB of RAM free, the 60M training paged and took 20 minutes. The first compact
  trainer needed 0.68 GB at 2M tokens and 3.3 GB at 18.5M.
  Dict backend: training now collects raw counts only, and each scorer
  derives its own tables when first used. Peak committed memory at 2M tokens: training 1.7 GB,
  validation 2.2 GB (modified) or 2.7 GB (approximate). Before this change the peaks were 3.6
  and 4.4 GB. Dict models saved before this change still load.
  **Machine stability (not a pipeline problem).** The machine has had five Windows blue screens,
  all bugcheck 0x50 at the same driver code offset: three on 2026-11-22 and two on 2026-12-13.
  They hit during `train-lm` and also during `select-tcp`, which uses almost no memory, so memory
  pressure is not the cause. The suspected cause is the Avast/AVG kernel drivers (`asw*.sys`),
  updated on 2026-11-21, the day before the first crash. This is not confirmed: the crash dump has
  not been analysed yet. A blue screen mid-run can leave partial outputs, so check outputs after
  any unexpected restart. On 2026-12-15 the full download, two rebuilds and two 40M trainings
  ran without a crash (none logged since 2026-12-13 11:31).
- **1b. Greg PDF parser rewrite.** Parse column by column (use `pdftotext -bbox` or pdfplumber
  words with x-coordinates) and merge page fragments by Greg number and signature range. Strip
  running heads, catchwords, signatures and footnote markers. Flag `[ . . . ]` as truncated.
  *Done when:* no paratext is split across records. A regression test on *Cornelia* (Greg 116)
  passes. A 50-record sample has been checked by hand against the PDF.

  **Status (2026-12-23): code done and tested; the hand check is done** (outcome in
  `config/decisions_log.md`; 2026-12-15: hand check open).
  - *Reading the PDF* (`ingest/greg_layout.py`, PyMuPDF line boxes). Lines are read left column
    first, then right, so a paratext that runs into the next column stays in order. Footnotes
    (8 pt and smaller) are kept per page and used only for imprint years. Running heads, page
    numbers and the DOI line are dropped. Superscript footnote numbers are removed from the text.
    The rule glyph (a "k" in a symbol font) becomes a line break; "C" plus that glyph is a
    paragraph mark (¶).
  - *Building paratexts* (`ingest/greg_pdf.py`). A paratext starts at a heading that
    `HEADING_RULES` classify; the rules are unchanged, except that they now also see period
    spellings ("In prayse of", "To the Reder", "Epistel"). It continues onto the next leaf when
    that leaf starts with the previous leaf's catchword (spelling variants allowed), or, with no
    catchword, when it is the next leaf and starts with plain text. A running head ("The
    Epistle.") at the top of a continuing leaf is dropped. When only the running head names the
    genre (Kyd's *Cornelia*: "To the vertuously Noble … Lady" on a2, "The Epistle." on a2v),
    the paratext is joined back to the leaf with its real heading and keeps that genre
    (`genre_evidence = running_head`; the genre map does not override it). A paratext ends at
    the next heading, at an end mark (FINIS, a prologue, a list of actors, an argument), at
    `[ . . . ]`, or at a title page, head title or running title. Signature marks, catchwords
    and marginal notes are removed. Record ids are now stable: edition and first leaf (e.g.
    `Dataset_8.1.1_116AI_a2`). Each record also stores its leaves, PDF and printed pages, and
    why it ended.
  - *Truncation.* A record is `complete = false` (and never a control) when `[ . . . ]` falls
    inside it, or when its catchword leads to a leaf that is not transcribed and the text stops
    unfinished. On the current PDFs no record is flagged. Every omission that follows a
    paratext skips a different section (an argument, a list of actors, play text, as Greg's
    notes say), so the concern in §1 that long paratexts are abridged did not hold for these.
  - *Target volume.* The First Folio's paratexts (8.2.1, Shakespeare 1623) are kept with
    `excluded = target_volume` and are never controls, like TCP A11954.
    `reports/transcription_diffs.md` now finds Greg's copy of T2 (`…shakespeare_1623_piA1v`).
  - *Result.* 157 Greg records (was 234): 77 dedications, 57 addresses to the reader,
    15 commendatory and 8 prefatory pieces. 90 of them span more than one leaf. Many old records
    were page fragments, or not paratexts at all: footnotes or play lines that happen to contain
    "dedicat" or "to the reader". Greg controls went from 20 to 2 in S1 and from 16 to 14 in S2.
    The old short S1 records were mostly fragments: *Cornelia*'s dedication is 257 words whole,
    against 31 and 41 as `_71` and `_72`, so it falls outside T1's 15–60 window. One TCP control
    (A06589, a 1591 printer's address) is now dropped as a near-duplicate of Greg `99a_A2`.
  - *LM unchanged.* The volumes `train-lm` excludes are the same 480 as for the 60M model
    (A06589 is now excluded as a duplicate's volume), so the model and its gate result stand
    without retraining.
  - *Known gaps.* A heading the rules don't match is missed unless a running head names the
    genre. Examples: "A Preface to the curteous Reader" (Greg 91), "To his friend the Author"
    (Greg 314). "To the Worthy …" headings classify as prefatory or commendatory even under
    an "Epistle Dedicatory" running head (Greg 351, an S2 control). One heading is garbled
    where a line break is missing in the PDF (Greg 91, A1v). Three records have no date.
  - *Hand check.* `reports/greg_check_sample.md` lists 50 records: all 16 Greg controls plus
    34 at random. Each row gives the PDF page, printed page and leaves, and has columns for
    start, end, clean and date.
- **1c. LM.** A KenLM 5-gram (plus a 3-gram for sensitivity), trained on EEBO-TCP 1580–1660 with
  §7.2 normalization.
  *Done when:* held-out AUC is at least 0.80 at L = 7 for T1 and at L = T2's message length. If
  not, stop and report that the proxy has failed. Don't go on to the test.
- **1d. Freeze the score definition.** This means the score formula, BOS/EOS handling,
  `min_len`, and the within-text null (R = 2000). Freeze it in `analysis_plan.md` before any
  target is scored.

### Step 2: Rule out chance with a rank-based (Monte Carlo) test

- **Statistic:** `Zmax` per *text*, the best score over that text's whole search space. Neighbouring
  start points and keys within a text are not independent, so the text is the unit.
  **For H1 (decided 2026-12-16):** the fixed-key arm is primary. Its statistic is the best z of
  6-2-4 over the splittings of the published readings, per text (§2a, point 2). The derived arm
  had only 4 usable S1 controls (see "Effective n" in §2). H1 is therefore a narrower question
  than H2; the full-claim rule (§2a, point 1) covers the rest. H2 keeps `Zmax` (reconsidered
  and kept on 2026-12-17, §2).
  **For H1 and H2 (decided 2026-12-18, §2):** the key-orders arm is primary for both. Its
  statistic is the best z over every order of the target's published key numbers (S1: the 6
  orders of 6, 2, 4, in words; S2: the 12 orders of two or three of 2, 9, 11, in metrical
  feet only since 2026-12-18), under the published splittings, the same for every text of the stratum. Both are
  narrower than the claim; the full-claim rule covers both.
- **p-value:** `(1 + #{controls with Zmax ≥ target}) / (1 + n)`, one-sided: the target's rank
  among these controls, with no interval on it. Report the clustered version beside it (one
  control per volume and per author, §2a point 5). Apply Holm correction across H1 (T1 vs S1)
  and H2 (T2 vs S2); no combined p.
- **Three kinds of control, all required:**
  1. period paratexts, length- and genre-matched (EEBO strata, plus a Greg drama stratum);
  2. the targets with their words shuffled (≥ 1000 permutations);
  3. the real targets read with *every other key of the same form*. For T1, all 3-number keys
     with values 1–30. For T2, all 2-number skip cycles (a, b) on the feet, both those with
     (a+b)·m = N for some small m and all the others. This tests whether 6-2-4 and 11-9(-2)
     are special, or whether many keys give something readable.
- *Done when:* all three are reported in one table per target.

### Step 3: Correct for the systematic distortions

- **Same freedom for every control.** The complete derivation procedure, feature menu → key
  templates → conventions → best result, runs on every control text. Log `K_tried` per text.
- **The freedoms to model:** words vs letters as the unit, start and stop points, hyphens,
  abbreviations and initials (`Mr.W.H.`, `B.I.`), title and signature in or out, and which layout
  features count as "encoding" a key. Both the mirror menu (primary) and the broad menu
  (sensitivity) are run.
- **The key menu must allow the "multiplier" rule:** attested values in which one value multiplies
  the sum of the others to give the unit count. It must also allow feet as the counting unit.
  Check that the mirror menu still reproduces T2's key from T2's own features through the *same*
  generic code, with no T2-specific special case. Then give the same rule to every control.
- **The proponent's own flexibility is documented.** For T1 they claim two readings under two
  hyphen conventions: *…Ever the Forth T* and *…Ever-living, Well-wishing T*. The first takes its
  last word, "T", from the signature, beyond the 30 words. Model both conventions, and the
  signature switch, for every control. The derived arm gives every text all 16 splittings;
  the fixed arm reads only the published ones, for every text alike (§2a, point 2).
- **Multiplicity of text selection:** can't be quantified (D3). State it, and give a sensitivity
  calculation: how many texts the proponent would have had to examine for the observed p to be
  expected by chance.
- **Interpretation stays out of the score.** No credit for names, puns or allusions.

### Step 4: Keep "unusual" separate from "intended"

- The report states that a small p means the output is rare under these controls. It does not
  show that someone planted the message, or who did.
- Apply the Friedman benchmark as a separate checklist, not as a statistic: (i) an unambiguous
  key, (ii) a unique solution, with independent decoders getting the same plaintext under the
  stated rules, and (iii) a plaintext that makes sense.
- Structural claims (exhaustion, closure, key sum) are secondary tests with base rates among the
  controls (README §8.4). For the T2 skip cycle 11-9, exhaustion holds when N mod 20 ∈ {0, 11}
  (≈ 2/20), and strict closure when N mod 20 = 0 (≈ 1/20). The "(a+b)×m = N" coincidence needs
  its own base rate among controls.

### Step 5: Replicate by prediction (out of sample)

**Deferred to a later study (2026-12-23).** Not part of this plan; kept here as a sketch.

- **Write down the rule exactly as stated**, before looking at any new text:
  - T1-type: key = stanza line counts, read from word 1.
  - T2-type: key = numbers encoded at least twice in the title, author name or initials, and a
    margin acrostic.
- **Apply the rules unchanged** to a pre-listed set of paratexts from the same printers and
  circle. Candidates in the Greg data: Thomas Thorpe's 1605 publications (2 hits), George Eld
  (29), Jaggard (4 + 2), Blount (3 + 8), and Jonson's own signed paratexts (about 55 hits for
  "B.I."/"Ben: Ionson"). Add EEBO items by Thorpe, Eld, Jaggard and Blount for 1600–1625.
- Fix the list in `analysis_plan.md` before running.
  *Done when:* the hit rate is reported. Note that the two targets use different kinds of key
  (layout vs name/title), so neither is a replication of the other.

---

## 4. Open items (blocking unless marked otherwise)

- **O1 (resolved 2026-11-22). T2's message and counting convention.** Source: the proponent's
  Supplementary Material B. The unit is metrical feet. Skip-count 11-9 from the start, giving feet
  11, 20, 31, 40. The message is *Ver had his wit, Ver writ his book*, credited to Charlotte
  Armstrong (1969); verify that before quoting it. For the record, counted in words, 11-9-2 gives
  N = 69/71 with no exhaustion, which is why the unit matters. **Don't search for a convention
  that makes T2 read well.** Run the word conventions too, and report them.
- **O2. The proponent's definition of "closed loop"**, if it differs from strict closure.
- **O3 (resolved).** T1 is counted in words (split at dots and hyphens). T2 is counted in metrical
  feet. The fact that the two texts use different units is itself a freedom to model (Step 3).
- **O6 (resolved 2026-11-22). Feet counter.** The old counter found 41 feet in T2. It missed
  u-as-v in *Grauer* and *euer*, and counted *Shakespeare* as three syllables. `feet.py` now has
  one rule-based syllabifier, and its rules are listed in the module docstring:
  - u/v letter values;
  - silent final e and silent -es;
  - suffix boundaries and compound boundaries.

  The compound rule uses a frozen period word list, `config/emode_lexicon.txt`. It is built by
  `cipher_test.lexicon` from 21 local TCP files, with the target files and the validation files
  excluded. The word list and `feet.py` are hashed at freeze.
  Feet are formed from the same syllable chunks that are counted, so mid-word feet arise
  naturally (*Gra|uer had*).

  | Validation: share of pentameter lines counted as 10 or 11 syllables | before | after |
  |---|---|---|
  | 1609 Sonnets, odd-numbered (development set) | 0.796 | 0.908 |
  | 1609 Sonnets, even-numbered (held out) | 0.812 | 0.928 |
  | Daniel *Delia* + Drayton *Ideas Mirrour* (held out, other authors) | 0.713 | 0.829 |

  The remaining misses are mostly metrical elisions (*euery* = 2, *heauen* = 1), which a
  syllable counter should not force. Known casualties: *value* (1 instead of 2) and *generate*
  (gene|rate). Result: T2 has exactly 40 feet, and feet 11/20/31/40 read *uer had · his wit ·
  uer writ · his Booke*, the claimed message.
  **Caveat for the report:** the rules were developed while looking at error classes that
  included T2's words. They are justified only by the held-out gains above. A test enforces a
  pentameter accuracy of at least 0.90 on the Sonnets (`tests/test_feet.py`).
- **O7 (resolved 2026-11-23). Feet arm for controls.** The counting units are now set per
  stratum in config (`counting_units`: S1 = words; S2 = words + metrical feet). They apply
  identically to the target and to its controls. Zmax per text is the maximum over units,
  conventions and keys, and `K_tried` counts every unit. The fixed and claimed arms use the
  claimed unit (T2: feet).

  Two fixes came with it:
  - The feet null draws now use the same token stream as the extraction (title and signature
    switches included).
  - Feet are scored by the LM as their syllable chunks (*uer had* → *uer*, *had*) in both the
    message and the null draws, instead of as one unknown token.

  Every extraction records `unit` and `multiplier`. `multiplier` is an attested value m with
  key sum × m = N, the kind behind "(11+9)×2 = 40". The report gives its base rate among the
  controls (structural, secondary). It also splits p-values into words-only and feet-only in the
  sensitivity table.
  Check: T2's own derived feet search space contains (11, 9) and the claimed reading. It was
  produced by the generic key menu, with no T2 case. Tests: `tests/test_units.py`.
  Power and negative controls (code added 2026-12-15; earlier, `power_negative.json` was
  written by hand). Both use the per-stratum units and write `runs/<id>/power_negative.json`:
  - `cipher-test power` (after `run`) plants a natural phrase from the LM's held-out volumes
    in a control, at the positions of one key that the procedure itself tries on that
    control. The phrase is L words in S1, or L feet in S2 (the targets' units). It then
    recomputes the statistic and counts a detection when the rank p against the other
    controls is ≤ α. It covers L = 4–10, 40 plants per length, both arms: derived (Zmax over
    the host's whole search space, in every unit of the stratum) and fixed (the claimed key,
    best over the published splittings). When too few controls have a statistic for p to reach α,
    power is 0 and nothing is planted. Each row also gives power at α/2 (Holm's first step).
    The plant is stored on a copy of the record and applied in `engine.unit_tokens`, so the
    title and signature stay as printed.
  - `cipher-test negative --arm shuffled` (after `freeze`) runs the whole derived procedure on
    1000 copies of each target. Each copy shuffles the body words across the body, and every
    line keeps its word count, its title and its signature. It writes one line per copy, so a
    stopped run resumes.
  - `cipher-test negative --arm other-keys` (refused before `unblind`, since it scores the
    claimed key on the real target) reads each target with every key of its form: T1, all
    27,000 3-number keys 1–30 in words; T2, all 900 2-number cycles 1–30 in feet. It takes
    each key's best z over the published splittings, and reports how many keys reach the
    claimed key's z, overall and among keys with the same sum, and the claimed key's rank p
    (used by the full-claim rule, §2a point 1).
  - Lower `--n-plant`, `--permutations` or `--null-draws` than the spec are logged as
    deviations. Tests: `tests/test_power_negative.py`.
  - Smoke run (2026-12-15, current controls, R = 200, 6 plants per length; a check, not a
    result). S2 derived: 104 control statistics in 2 minutes; planted feet detected 1/6 at
    L = 6 and 8, and 3/6 at L = 10. The fixed arm took 0.34 s per control; 27,000 keys on one
    text took 16 s. In feet, a planted natural phrase is scored as its syllable chunks, so
    polysyllabic words become non-words ("lo uing") and score low. (This note said T2's
    claimed message is all monosyllables; it is not: two of its four feet hold the end of a
    longer word. Since 2026-12-16 the matched feet null compares like with like; §2a point 4.)
- **O8 (decided 2026-11-23: add for all texts; implemented).** Each line now carries its printed
  indentation (`Line.indent`: 0 flush, 1 indented, None unknown). Here is where it comes from:
  - Greg ingest reads a bare `[i]` at a line's start. It occurs 1,840× as `| [i]` across the two
    PDFs, and `[i … i]` spans are not counted.
  - TEI ingest reads `rend="indent"`, and only when the encoder marked it somewhere in that
    paratext. Otherwise indentation is unknown.
  - Plain text leaves it unknown.
  - T2's indentation (lines 2, 4, 6, 8, 10) matches the dataset's own `[i]` marks. T1 is left
    unknown, because it has a centred layout.

  New mirror feature **F7**: the number-word acrostic of the first j flush lines only, and of the
  first j indented lines only (j = 2–5). It is available to any text with known indentation and
  both levels present, and it counts toward KT2 ("attested at least twice"). For T2, the flush
  lines spell TWO, so the attested values are {2, 9, 11}. KT2 now also generates 3-number keys
  such as 11-9-2. Every control with recorded indentation gets the same option. The multiplier
  flag is back on the mirror rule (`multiplier_min_sources: 2`). Tests: `tests/test_indent.py`.

  **To take effect**, re-run `cipher-test ingest` and `controls`: `data/processed/texts.jsonl`
  predates the indentation field. Note: like F6, F7 also matches number-word prefixes ("tw" fits
  two/twelue/twenty), which applies to all texts alike.

  The original analysis, kept for the record. **The TWO acrostic depends on indentation.** The line initials of T2
  are T-I-W-W-O. The proponent's Figure 3 (Supplementary Material B) reads TWO from the
  *outdented* lines of the printed Folio only (**T**his, **VV**herein, **O** could). Lines 2 and 4
  are indented. So README §1 is wrong to say "acrostic of lines 1–3", and F6 cannot find it,
  because the transcriptions don't record indentation. As a result 2 is attested only once (the
  gematria of B). The multiplier flag therefore uses `structural.multiplier_min_sources: 1`, a
  liberal setting that is conservative for the test.
  Options:
  - (a) Leave F6 as is and state the limitation.
  - (b) Record indentation in the schema (the Greg transcriptions mark it with `[i …]`), and add
    an "acrostic of outdented lines" feature. It would be given to every text, which widens
    everyone's search space.

  Don't adopt (b) because it makes T2 work. Decide it on whether the feature is a fair reading
  of "visibly encoded".
- **O4 (not blocking). TCP access:** which release, where it is stored in `data/raw/tcp/`, and
  whether the 25 XML files already there are a sample or a filtered subset.
- **O5 (not blocking). Citations to verify before quoting.** These were written from memory:
  - Witztum, Rips & Rosenberg (1994), *Statistical Science* 9(3);
  - McKay, Bar-Natan, Bar-Hillel & Kalai (1999), "Solving the Bible Code Puzzle", *Statistical
    Science* 14(2);
  - W. F. & E. S. Friedman, *The Shakespearean Ciphers Examined* (Cambridge UP, 1957).

---

## 5. Pre-registration and run order (unchanged from the README, restated)

1. Ingest and validate: schema, fixtures, transcription diffs.
2. Control manifest, then a pause for human review of the 50-row sample.
3. LM training and the proxy check (AUC gate).
4. **Freeze:** `runs/<id>/analysis_plan.md` plus its SHA-256 hash. No target is scored before
   this point.
5. Controls, positive control (power), negative controls.
6. Unblind and score the targets.
7. Report (markdown + HTML + **PDF**).

Any change after step 4 needs a new `run_id`, and is listed as a deviation.

---

## 6. Repository layout (refactored 2026-11-22)

```
de_vere_trails_patterns/
├── PROTOCOL.md                  # this file
├── README.md                    # technical spec
├── config/                      # cipher-test config only (default.yaml, menus, lexicon, genre map)
├── data/{raw,interim,processed}/
│   └── raw/{pdfs,tcp,targets}/  # Greg PDFs, EEBO-TCP XML, target transcriptions
├── src/cipher_test/             # main pipeline; report/pdf.py writes report.pdf
├── tests/
├── runs/                        # frozen runs (never edited)
├── reports/                     # report.md / .html / .pdf + figures/
├── source_docs/
│   ├── proponent/               # A.–J. PDFs and the draft .doc (reference only)
│   └── project_notes/           # earlier briefs (readme_project.txt, README_cursor_agent.md)
└── side_analyses/               # separate package and CLI: `side-analyses`
    ├── src/side_analyses/{stylometry,explore,cli.py,paths.py}
    ├── config/  data/  runs/  tests/
    └── reports/{stylometry,explore}/   # stylometry has its own report.md + report.pdf
```

What changed:

- Stylometry and explore were moved out of `cipher_test` into the `side_analyses` package. The
  `stylo-*` and `explore` commands left the main CLI. The stylometry section was cut out of the
  main `reports/report.md` and is now in `side_analyses/reports/stylometry/report.md`.
- The main CLI reads the claimed keys from config (`claimed.T1.key`, `claimed.T2.key`).
- `cipher-test report` also writes `reports/report.pdf` (PyMuPDF, no new dependency), with every
  figure embedded. Tests: `tests/test_report_pdf.py`.
- Byte-identical duplicates in the root were removed: the Dataset PDFs (copies remain in
  `data/raw/pdfs/`) and `de_vere_corpus.txt` (copy remains in `side_analyses/data/raw/oxford/`).
- A full backup from before the refactor is kept outside the project:
  `de_vere_trails_patterns_backup_20261122.tar`.

---

## 7. Checklist before calling a run "final"

- [ ] Each stratum has n ≥ 40 (target ≥ 200), with counts reported. (2026-12-15, after the
  Greg parser rewrite: S1 = 114, S2 = 755; 205 near-duplicates dropped. Both are at least 40;
  S1 is below 200. Before 1b: 132 and 758. In the derived arm only 4 S1 and 104 S2 controls
  have any key, so H1 now uses the fixed-key arm (decided 2026-12-16), where 113 of the 114
  S1 controls have a statistic, also under the published splittings (§2a); see "Effective n"
  in §2. 2026-12-18, after the TEI-reader fix: S1 = 107 from 79 volumes, S2 = 741 from 414
  volumes; both primary tests in the key-orders arm, where every control has a statistic.)
- [x] No fragmented or truncated controls, or they are excluded and counted. (2026-12-15: the
  parser joins pages and flags truncation, and 0 records are flagged. 2026-12-23: the 50-record
  hand check, `reports/greg_check_sample.md`, is done; the 16 Greg controls are whole. Known
  errors left in the groups by decision: `config/decisions_log.md`, 2026-12-23.)
- [x] LM AUC ≥ 0.80 at the target lengths. (2026-12-15: PASS with modified KN on 60M tokens
  of the full TCP download: 0.825 at L = 7 and 0.846 at L = 8, 1000 samples, a margin of about
  2.5 standard errors at L = 7. At 40M it was 0.812 and 0.832. Rerun if the corpus, the budget
  or the language filter changes before the freeze. See §3 step 1a.)
- [ ] T1 fixture passes. T2 fixtures pass, including the 40-feet count (O6 fixed). Every word
  convention is reported too.
- [x] Feet arm run on the S2 controls as well as T2 (O7; code done, applies from the next run).
- [x] O8 decided: indentation-based acrostic (F7) added for all texts.
- [x] Corpus re-ingested with indentation (2026-11-23). Indentation is known for 235/236 records.
  Among the controls, only 1 of 20 in S1 and 5 of 16 in S2 have both flush and indented lines,
  and **none** of them yields an F7 number word. So far the TWO acrostic has no counterpart
  among the controls, but only 6 controls could have shown one. This is not informative until
  the corpus grows (D1). The control sample was still unreviewed then (run with `--yes`); it was
  reviewed and signed off on 2026-12-23.
- [ ] Power and negative controls produced by code, with the same per-stratum units. (Code
  done 2026-12-15: `cipher-test power`, `cipher-test negative`. Tick after they run on the
  frozen run.)
- [ ] Syllabifier caveat (rules developed with T2 in view; held-out validation) stated in the report.
- [ ] `config/decisions_log.md` up to date before the freeze (every decision taken after
  seeing data, and the October runs that scored the targets; §2a point 6).
- [x] Analysis frozen before any target score was computed. (2026-12-23: run `20261223T191020Z`.
  The October 2026 runs, which scored the targets, are described in `config/decisions_log.md`.)
- [ ] Three control kinds reported (period, shuffled, other keys).
- [ ] Power reported. A non-significant result with power < 0.80 at the Holm level (p ≤ 0.025) is labelled *inconclusive*.
- [ ] Limitations stated: LM fit score only, with no human check (D2), unknown
  search history (D3), unusual ≠ intended, both tests narrower than the claim (§2a point 1),
  model check below 0.80 at 4–6 words.
- [ ] Report delivered as MD, HTML and PDF, with all graphs.
