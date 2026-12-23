Hashed and copied into every freeze (`analysis_plan.md`, `bundle.json`) and printed in the report.
Add an entry whenever a choice is made after seeing any data, and say what had been seen.

**Earlier looks at the targets**

- **2026-10-18.** Two runs, `runs/20261018T133000Z` and `runs/20261018T140000Z`, were frozen
  and unblinded, so T1 and T2 were scored. The controls were 36 drama paratexts from Greg's
  bibliography (S1 = 20, S2 = 16), and the language model, trained on those paratexts, failed
  its check (AUC 0.557 at L = 7; the threshold is 0.80). A report with those target figures was
  written (`reports/report.md`, generated 2026-10-18; a copy is in `runs/_pilot_20261215/reports/`).
  Those figures exist. They are superseded and are not used or quoted as results. Every
  decision below may have been taken by someone who had seen them.
- No target has been scored since. The claimed strings of T1 and T2 are public (the proponent's
  papers), so their lengths (7 and 8 LM tokens) were used to set the LM check lengths, and the
  T1/T2 fixture tests rebuild those strings without scoring them.

**Decisions taken after seeing the corpus or the controls (no target scores)**

- **2026-11-22.** After the October runs showed the Greg material too small and the LM
  unusable: EEBO-TCP added for controls and LM training (PROTOCOL D1); coherence measured by
  the LM alone (D2); T2's key read as the skip cycle 11-9 on metrical feet with multiplier 2,
  from the proponent's Supplementary Material B (D4).
- **2026-11-22.** Syllabifier rules (O6) written while looking at error classes that included
  T2's words. They are justified only by held-out pentameter accuracy.
- **2026-11-23.** S2 controls and T2 scored in both words and feet, every text alike (O7).
- **2026-12-13 to 2026-12-15.** LM training size raised (2M, then 40M, then 60M tokens) until
  the LM check passed (AUC 0.83 at L = 7). Decided on the check's figures only.
- **2026-12-15.** Greg parser rewritten after a look at fragmented records (step 1b); controls
  rebuilt: S1 = 114, S2 = 755.
- **2026-12-16.** H1's primary test moved from the derived arm to the fixed-key arm, after
  counting how many S1 controls yield a key of their own (4 of 114). That count is not an
  outcome, and no target was scored for it.
- **2026-12-16.** After an outside review, six changes before the freeze (PROTOCOL, "Review of
  2026-12-16"): fixed arm read under the published splittings only; matched null for feet;
  clustered p and volume-resampled intervals; a pre-stated full-claim rule for H1 and no
  combined p; a blind reader check of the score; this log. No target was scored for any of them.
- **2026-12-18.** After a second outside review, both primary tests moved to a new
  key-orders arm: every text of a stratum gets every order of its target's published key
  numbers (S1: the 6 orders of 6, 2, 4, in words; S2: the 12 orders of two or three of 2, 9, 11,
  in words and feet), under the published splittings, and the statistic is the best z. Reason:
  in the derived arm T2 had 288 tries against a median of 8 for the 104 S2 controls with a key
  (102 of them have one key), so it favoured T2, and the note of 2026-12-17 that it charged T2
  for its freedom was wrong; and the fixed key was chosen with its target in view for T1 as for
  T2. The published splitting was kept for S2 because all 16 would still give T2 288 tries
  against a median of 96. Seen before deciding: those key and try counts, the number of controls
  that give a string under the new arm (114 of 114, 755 of 755), and the number of keys that
  give each target at least 4 units in the other-keys control (2,360 of 27,000; 190 of 900);
  all counts of positions, no score. Same day: the "inconclusive" power rule reads detection at
  p ≤ 0.025 instead of 0.05; the full-claim rule covers both targets. No target was scored.
- **2026-12-18 (correction).** The key-orders arm was first named `reported` (config
  `reported_keys`), on the premise that the proponent reports trying the other orders. The
  co-authors' research statement v3 ("Prior exploration") says no systematic search is
  reported; one co-author read all the orders on 25–26 October 2026, targets known, and found no
  other grammatical string. Renamed to `orders` / `key_orders`, with the reason restated as "no
  systematic search is reported, so each target is charged for every order of its key numbers".
  The design and every count are unchanged. No target was scored.
- **2026-12-18 (TEI reader).** While explaining how feet are counted, a count of verse and prose
  in S2 showed that the EEBO-TCP reader stored 335 verse texts without their line breaks (bare
  `<l>` outside `<lg>`) and cut 23 controls (8 S1, 15 S2) down to a verse passage by dropping
  their prose. The reader was fixed and the texts and manifest rebuilt: S1 = 107, S2 = 741 (the
  22 that left are the cut-down texts, now too long; one S2 text entered). Seen before deciding:
  counts of verse and prose markup, of kept characters, and of feet that change place; after
  rebuilding, the counts of controls, volumes, strings and keys listed in PROTOCOL ("Fixed
  2026-12-18: TEI reader"). All are counts of positions or markup; no score. No target was scored.
- **2026-12-23 (known errors left in the comparison groups).** Before the control sample was
  reviewed, a look at the headings and opening words of all 107 S1 texts, and a comparison of all
  848 texts that ignores spelling, showed two errors. (a) Five S1 texts are letters inside a
  story, not dedications: A22598 (*Love and valour*, 1638), divs 66, 67, 72, 75 and 76. The genre
  map reads every TCP `epistle` div as a dedication, wherever it stands in the book. (b) 16 pairs
  are the same text printed twice, 3 pairs in S1 and 13 in S2. The duplicate filter compares exact
  spellings, so it missed 15 of them, which are spelled differently; it missed the first S1 pair,
  just over the 80% limit, because it only estimates the overlap. S1: A13415_div116 = A13519_div1;
  A07510_div1 = Greg 367A; A07515_div1 = Greg 383A. S2: A00825_div6 = A00826_div2; A04632_div11 =
  A04640_div4; A15635_div2 = A68914_div6; A12460_div4, 5, 6 and 7 = A12461_div52, 53, 54 and 100;
  A10252_div189 = A68936_div2; A09744_div6 = A09757_div2; A12399_div1 = A12406_div27;
  A13415_div397 = A13441_div3; A14872_div6 = Greg 389a; A01645_div66 = A01648_div1. Four more S1
  texts carry TCP's label `dedication` but address readers (A13446_div2) or the book's author
  (A00982_div3, A10749_div2, A10821_div21). A fix was proposed (it would leave about 99 S1 and
  728 S2 texts) and declined: the groups stay at 107 and 741. Seen before deciding: headings,
  opening words and text overlap; no score. No target was scored.
- **2026-12-23 (hand check of the Greg records).** A co-author checked the 50 records of
  `reports/greg_check_sample.md` against the PDFs and reported all of them correct. 15 rows were
  annotated as correct and one as "start wrong" (row 35, no note); the other 34 were checked
  without annotation. The PDF shows row 35 starts where it should. A second look at the rows
  flagged by an automatic scan found errors in three records that are not controls: row 20 (a leaf
  mark left in the text), row 46 (a second poem joined on after FINIS) and row 2 (the name left
  in the text). One control, row 37 (*Othello*, 1622), has its signature at the end of the text
  instead of in the signature field. Nothing was changed. No target was scored.
- **2026-12-23 (three open points closed before the freeze).** (a) The blind reader check added on
  2026-12-16 was dropped before it was ever run, because the research statement no longer includes
  it. No person now checks whether high-scoring strings read as phrases; the report says so.
  (b) The out-of-sample replication (PROTOCOL, step 5) was left to a later study; no list had been
  fixed. (c) The language model's training volumes are not filtered for English: the model passes
  its check as trained. No target was scored.
