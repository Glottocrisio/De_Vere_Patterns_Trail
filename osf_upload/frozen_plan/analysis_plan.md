# Analysis plan `20261223T191020Z`

Frozen at 2026-12-23T19:10:30.772220+00:00
Bundle SHA-256: `ef73762619becab409f72fe945a6fe357d4e341e4a3a0e80df8126650c9c270b`

## File hashes

- `default.yaml`: `01904c69e76b6679bc268f2722ef5e00cef5d1b169231db16e0909652ae908a7`
- `genre_map.yaml`: `1d9b9891d873c588f16eddcea60d6481a7b4bbe2678b144f857822d533d6ee45`
- `number_lexicon.yaml`: `0224347e1cf1959d70c91b6b2232271c905bda237cb8101a4e14bc8605e52e9c`
- `menus/mirror.yaml`: `0402da565788bc99c3a2b7133215c59e82a54ad5dac9cec46907b3de45a736a6`
- `menus/broad.yaml`: `318678e3f32ca9df09e5fdc9e029fb221966cd6e61f7214048b2da28dec1218f`
- `emode_lexicon.txt`: `9417c70032b8dd9274a321f245ae356efa8bad4d0737e84063b646ad35ec1fbb`
- `src/cipher_test/feet.py`: `66185cd8463a71dfd3ade991ebad306fc64530015dfc90c47134b243f8548f7e`
- `decisions_log.md`: `09e3adc2ac729f045f17335928195f8fd5949ff986ee0c7b2fb65378de322a2f`
- `controls_manifest.csv`: `6189ed806c7215686be33a777a91599ba61c3d87ed111b4d939a389206db9372`
- `texts.jsonl`: `186c3809f35f3e3fcaa2fd27fd10db233842756ffdd7c2d9e885a35279e1fdd7`
- `runs/_lm/kn_5gram.npz`: `0353f1ae2356073f6fbe5cfe36e1aa48a4e655659afcee3ff92354e87f9a46aa`
- `runs/_lm/kn_3gram.npz`: `2b0184d44b4c360c821314c4e8d25eaeb751dcad9664bae4328189a043d47f0d`
- `runs/_lm/holdout.jsonl`: `e36b5617c72b8a7fe73dac8c16dfa80b9ebdb085f2d5affba2b68a4e98b2c6ff`

## Primary tests

- H1 (T1 against S1), orders arm: do all orders of the target's published key numbers (config `key_orders`: T1, the 6 orders of 6, 2, 4; T2, the 12 orders of two or three of 2, 9, 11), counted in the stratum's units (S1: words; S2: metrical feet) under the splittings of the published reading(s), give the target a higher best z than they give the controls? Every control gets the same keys, units and splittings. No systematic search for the keys is reported, so each target is charged for every order of its numbers. (z: the extracted string's LM fit score against random picks from its own text; raw scores are not compared.) Narrower than the claim: the freedom to read a key off the page is not tested
- H2 (T2 against S2), orders arm: do all orders of the target's published key numbers (config `key_orders`: T1, the 6 orders of 6, 2, 4; T2, the 12 orders of two or three of 2, 9, 11), counted in the stratum's units (S1: words; S2: metrical feet) under the splittings of the published reading(s), give the target a higher best z than they give the controls? Every control gets the same keys, units and splittings. No systematic search for the keys is reported, so each target is charged for every order of its numbers. (z: the extracted string's LM fit score against random picks from its own text; raw scores are not compared.) Narrower than the claim: the freedom to read a key off the page is not tested
- p is the target's rank among the controls of its stratum, a description of this set of controls.
- Holm correction across H1 and H2: it limits the chance of any false positive; it does not make them one question. No combined p. The other arms of each hypothesis are supporting.
- Full-claim rule (each hypothesis tested in the key-orders or fixed arm: H1, H2): the full claim counts as supported only if the hypothesis is significant after Holm and the claimed key has an other-keys rank p <= 0.05 among the keys of its form on its target that give a string of at least min_len units (ties count against the claimed key). A hypothesis in the derived arm needs no extra rule.
- Power: a non-significant result is called inconclusive when fewer than 80% of plants at the target's length are detected at the Holm level (p <= alpha / 2).
- Feet null: `matched` (matched = the same mix of whole-word and part-word feet as the string scored).
- Clustered controls: one control per volume and per author, as a sensitivity; structural intervals resample volumes.

## Config

```yaml
seed: 20261018
alpha: 0.05
min_len: 4
null_draws: 2000
primary_arm:
  H1: orders
  H2: orders
key_orders:
  T1:
    numbers:
    - 6
    - 2
    - 4
    lengths:
    - 3
  T2:
    numbers:
    - 2
    - 9
    - 11
    lengths:
    - 2
    - 3
length_window:
- 0.5
- 2.0
date_range:
- 1590
- 1640
min_english_ratio: 0.1
lm_date_range:
- 1580
- 1660
lm_holdout_frac: 0.05
lm_source: tcp
lm_backend: compact
lm_max_tokens: 60000000
lm_order: 5
lm_order_sensitivity: 3
lm_auc_min: 0.8
lm_auc_samples: 1000
lm_gate_lengths:
- 7
- 8
score_bos: true
score_eos: false
feet_null: matched
dedup_jaccard: 0.8
min_stratum_for_significance: 40
target_n_per_stratum: 200
interactive_pause: true
paths:
  raw: data/raw
  interim: data/interim
  processed: data/processed
  texts_jsonl: data/processed/texts.jsonl
  controls_manifest: data/processed/controls_manifest.csv
  reports: reports
  runs: runs
  config_dir: config
open_items:
  O1:
    claimed_t2_message: Ver had his wit, Ver writ his book
    role_of_twos: attested_kt2_only
  O2:
    closure_alt_enabled: false
  O3:
    test_t1_sum_20: false
  O4:
    dataset_identity: 'The two dataset PDFs (8.1.1 and 8.2.1) hold the transcriptions
      of T. L. Berger and S. Massai, Paratexts in English Printed Drama to 1642 (Cambridge
      University Press, 2014), arranged by the numbers of W. W. Greg''s bibliography.
      They supply 16 of the 848 comparison texts. The other 832, and the texts the
      language model was trained on, come from EEBO-TCP.

      '
counting_units:
  S1:
  - words
  S2:
  - metrical_feet
sensitivity_units:
  S2:
  - words
structural:
  multiplier_min_sources: 2
claimed:
  T1:
    id: T1_sonnets_dedication
    key:
    - 6
    - 2
    - 4
    counting_unit: words
    key_source: stanza line counts 6, 2, 4
    message_ca: THESE SONNETS ALL BY EVER THE FORTH
    messages_claimed:
    - These Sonnets all by Ever the Forth T
    - These Sonnets all by Ever-living, Well-wishing T
    conventions:
      hyphen:
      - split
      - join
      initials:
      - split
      title:
      - include
      - exclude
      signature:
      - include
  T2:
    id: T2_to_the_reader
    key_numbers:
    - 11
    - 9
    - 2
    key:
    - 11
    - 9
    multiplier: 2
    claimed_n_units: 40
    counting_unit: metrical_feet
    message: Ver had his wit, Ver writ his book
    claimed_positions:
    - 11
    - 20
    - 31
    - 40
    conventions:
      hyphen:
      - split
      initials:
      - split
      title:
      - exclude
      signature:
      - exclude
    attribution: Charlotte Armstrong, Seven Seats to the Moon (1969), per the proponent;
      verify
power:
  phrase_lengths:
  - 4
  - 5
  - 6
  - 7
  - 8
  - 9
  - 10
  n_plant: 40
  alpha: 0.05
full_claim:
  other_keys_alpha: 0.05
clusters:
  draws: 1000
  bootstrap: 2000
negative:
  permutations: 1000
  key_min: 1
  key_max: 30
sensitivity:
  length_windows:
  - - 0.75
    - 1.33
  - - 0.33
    - 3.0
  min_lens:
  - 3
  - 5
  exclude_jonson_from_s2: true
  exclude_title_regex: true

```

## Number lexicon

```yaml
entries:
  '1':
  - one
  - 'true'
  - oon
  - oone
  '2':
  - two
  - twoe
  - twoo
  - twaine
  - twain
  - tweine
  - tweyne
  - twi
  - twy
  - twye
  '3':
  - three
  - thre
  - thrie
  - tri
  - trey
  - tre
  '4':
  - foure
  - four
  - fower
  - fowre
  - fowr
  '5':
  - fiue
  - five
  - fyue
  - fyve
  '6':
  - six
  - sixe
  '7':
  - seuen
  - seven
  - seauen
  - seavn
  '8':
  - eight
  - eighte
  - eyght
  - eyghte
  - aight
  '9':
  - nine
  - nyne
  '10':
  - ten
  - tenne
  '11':
  - eleuen
  - eleven
  - eluen
  - eleauen
  - elevn
  '12':
  - twelue
  - twelve
  - twelfe
  '13':
  - thirteene
  - thirteen
  - thrittene
  - thirtene
  '14':
  - fourteene
  - fourteen
  - fourtene
  - fowretene
  '15':
  - fifteene
  - fifteen
  - fyftene
  - fiueteene
  '16':
  - sixteene
  - sixteen
  - sixtene
  '17':
  - seuenteene
  - seventeen
  - seauenteene
  '18':
  - eighteene
  - eighteen
  - eyghtene
  '19':
  - nineteene
  - nineteen
  - nyntene
  '20':
  - twentie
  - twenty
  - twentye
  - twentie
  '21':
  - twentieone
  - twentyone
  - oneandtwentie
  '22':
  - twentietwo
  - twentytwo
  - twoandtwentie
  '23':
  - twentiethree
  - twentythree
  - threeandtwentie
  '24':
  - twentiefoure
  - twentyfour
  - foureandtwentie
  '25':
  - twentiefiue
  - twentyfive
  - fiueandtwentie
  '26':
  - twentiesix
  - twentysix
  - sixandtwentie
  '27':
  - twentieseuen
  - twentyseven
  - seuenandtwentie
  '28':
  - twentieeight
  - twentyeight
  - eightandtwentie
  '29':
  - twentienine
  - twentynine
  - nineandtwentie
  '30':
  - thirtie
  - thirty
  - thirtie
  - xxx

```

## Genre map

```yaml
tei_div_type:
  dedication: dedication
  dedicatory: dedication
  dedicatoryLetter: dedication
  epistle: dedication
  epistleDedicatory: dedication
  preface: prefatory_verse
  prefatory: prefatory_verse
  toTheReader: to_the_reader
  to_the_reader: to_the_reader
  address: to_the_reader
  commendatory: commendatory_verse
  commendatoryVerse: commendatory_verse
  encomium: commendatory_verse
  commendatory_verses: commendatory_verse
  printer_to_the_reader: to_the_reader
  author_to_the_reader: to_the_reader
  author_to_book: prefatory_verse
  verse: prefatory_verse
title_regex:
- pattern: to the readers?
  genre: to_the_reader
- pattern: to the general reader
  genre: to_the_reader
- pattern: ad lectorem
  genre: to_the_reader
- pattern: dedicat
  genre: dedication
- pattern: the epistle
  genre: dedication
- pattern: epistle dedicatory
  genre: dedication
- pattern: to the (right|most|honou?rable|worshipf)
  genre: dedication
- pattern: in (praise|commendation) of
  genre: commendatory_verse
- pattern: upon the
  genre: commendatory_verse
- pattern: to (my|his|the) (worthy|honou?red|loving|ingenious|learned)
  genre: commendatory_verse
- pattern: to the author
  genre: commendatory_verse
- pattern: to his (worthy|honored|honoured|loving)
  genre: commendatory_verse
strata:
  S1:
    genres:
    - dedication
    match_target: T1_sonnets_dedication
  S2:
    genres:
    - to_the_reader
    - commendatory_verse
    - prefatory_verse
    match_target: T2_to_the_reader

```

## Decisions made after seeing data, and earlier looks at the targets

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

## Guardrail

No coherence score may be computed on T1 or T2 until this freeze file exists.
Scoring targets is the `unblind` step.
