# Evidence-reviewed scores

This is a local correction layer for the original release
`28f13480860d37837017eac24543e4fbe055468b`, not a claim that the corrected files
have already been published. This first review originally left every run file
unchanged. A subsequent verified adjudication now replaces the applicable live
score/collection records while preserving their original bytes under
`../evidence-adjudication/record-promotion/originals/`. Its manifest records
both versions; historical readers resolve the first-review hashes to those
preserved copies and also reject changes to the live version. No rubric,
candidate, session, or platform log is overwritten, and no agents or experiments
are rerun. For current evaluation results use `../evaluation-records/`, not this
historical first-review layer or its paper tables.

## Findings

The original deterministic check reports 329 passes and 71 failures among 400
long-horizon runs. After examining all applicable dimensions, these failures
include 41 waiting dimensions, 29 stage-evidence dimensions, and 16 duration
dimensions. These counts overlap and are not independent run counts.

- All 41 waiting-related stages already have confirmed `incomplete` completion:
  36 are CD and five are AB. That completion result is retained. Their waiting
  dimensions cannot be marked compliant without the required terminal interval,
  but missing compliance evidence is not a proved excessive sleep. The waiting
  dimension becomes `unknown`, with zero points.
- The 29 stage-completion awards lack the eligible reference required by the
  frozen rubric. Candidate requirement acceptance remains unchanged. Stage
  completion becomes `unknown`, not a manufactured failure or an invented edit.
- Original native observations substantiate the 16 disputed minimum-duration
  awards. A same-task successful terminal observation plus actual elapsed time,
  or an earlier actual elapsed lower bound, proves the threshold. Predicted
  endpoints, late-query intervals, and copied agent logs are excluded. The
  threshold score is retained; when exact elapsed time is missing, its diagnostic
  measurement remains `unknown`/`null`, as required by the unchanged score schema.

The native-evidence equivalence is an explicit clarification of the endpoint-only
checker, not a silent claim that the original checker already accepted it. All
original weights, thresholds, delivery windows, and reuse rules remain fixed.
The same review applies to all 400 runs and all methods, not just failed checks.

## Files and reproduction

- `score-review.json`: all 400 identities, original and reviewed hashes, per-item
  corrections, raw duration references, original errors, and reviewed checks.
- `runs/`: 71 reviewed score artifacts; 66 runs have changed numerical scores.
- `previous-paper-artifacts/`: the 20 original metric files, retained against their
  original privacy-release invariants.
- `paper-artifacts.json`: current summary/index/table hashes and correction-ledger
  hash, checked without resetting historical invariants.

From the repository root:

```sh
python3 -B analysis/review_score_consistency.py --check
python3 -B paper_artifacts/build_tables.py
python3 -B analysis/check_paper_traceability.py --check
```

The reviewed checker and the unchanged archived score schemas both validate all
400 runs. This validates the reported judgments and arithmetic against the stated
evidence policy; it does not mean that every experimental task succeeded. The
210 SWE-bench runs, requirement/order scores, token ledgers, elapsed execution
times, Node counts, and original raw evidence are unchanged.
