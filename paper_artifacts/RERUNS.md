# Summarizing independently rerun experiments

There are two separate operations:

- `build_tables.py` deterministically recomputes the paper's published results
  from the reviewed `facts-pass-8` records. It deliberately uses the frozen
  publication index, not newly executed batches.
- `summarize_reruns.py` reads the batch and experiment configuration supplied
  on its command line. It invokes no model, changes no scores, and does not
  consult the publication index. New summaries do not replace the paper results.

## Prerequisites and execution

Live experiments require the Linux environment documented in
`run_scripts/runner/README.md`, `run_scripts/ablation/README.md`, and
`swe-bench-verified-cases/README.md`. Ariadne is installed from its public source;
the simulator is available under `vendor/dev-sim-v0.2.9`. Independently install
and authenticate the compatible TRAE CLI, with the intended model settings.
This repository distributes neither authentication material nor access to model
services. Check namespace privileges and case-specific build tools before running.

Keep the published experiment definitions unchanged. Use private configuration
copies with your local authenticated CLI homes, and give each rerun a new batch
identifier. Run the appropriate runner, then collect and score that new batch
using its existing scripts. The summarizer requires every case/mode/repeat in
the supplied configuration; it does not silently discard missing score records.
For a small verification, create a correspondingly smaller private configuration
rather than claiming that a partial batch is a complete rerun of the paper.

## Summarization commands

From the evaluation repository root, set `ROOT` to its absolute path. `E`, `A`,
and `SWE_CONFIG` below refer to the exact private configurations used to execute
the corresponding new batches, not to edited publication definitions:

```sh
ROOT="$PWD"
TOOL="$ROOT/paper_artifacts/summarize_reruns.py"
E="$ROOT/reproduction-configs/ariadne-effectiveness-full/experiment.json"
A="$ROOT/reproduction-configs/ariadne-ablation-full/experiment.json"
SWE_CONFIG=/path/to/private/swe-experiment.json

python3 -B "$TOOL" --repository "$ROOT" --study effect \
  --batch "$ROOT/reproduction-effect" --config "$E" \
  --output "$ROOT/reproduction-results/effect"

python3 -B "$TOOL" --repository "$ROOT" --study ablation \
  --batch "$ROOT/reproduction-ablation" --config "$A" \
  --output "$ROOT/reproduction-results/ablation"

python3 -B "$TOOL" --repository "$ROOT" --study swe \
  --batch "$ROOT/swe-bench-verified-cases/run_scripts/batches/reproduction-swe" \
  --config "$SWE_CONFIG" --output "$ROOT/reproduction-results/swe"
```

Pass the actual batch paths if a runner used a different batch parent. The output
must not already exist and must be outside the input batch. Within this checkout,
only `reproduction-results/` is accepted as an output location; a fresh directory
outside the checkout is also allowed. Existing outputs are never overwritten.

## Results and traceability

- `summary.json` and `summary.csv`: aggregate scores and costs; the JSON also
  preserves all indexed runs and the configuration/batch-metadata fingerprints.
- `tables/quality.tex`: requirement /25, development stage /50, order /25, total
  /100, and the main comparison's task execution completion percentage. SWE uses
  its native resolved count and percentage instead of the long-horizon rubric.
- `tables/cost.tex`: token and time means; ablations additionally report started
  logical Step/Node counts. Multiple Attempts of the same Step count once.
- `case-scores.csv`: case-level repeat means or native SWE resolved counts.
- `run-index.csv`: per-run values, score/collection/rubric paths and SHA-256
  hashes, final-stage verdict pointers, and the ablation's Step/Attempt sources.
- `manifest.json`: hashes of the generated files.

Means average repeats within each case and then weight every configured case
equally. All configured runs are required, including unsuccessful runs. Missing
or incomplete long-task token ledgers produce `null`/`--` costs, not excluded
tasks or invented costs. SWE token values retain their observed coverage label.
The task execution completion percentage counts a run only when the score's
required final CD completion dimension is `passed`; queuing is not completion.

Evidence paths are relative to the input batch. A rubric fallback explicitly
marked `scoring_root=repository` is relative to the evaluation checkout. The
tool fingerprints private configuration and batch metadata without copying
their contents or authentication homes into the outputs. Retain the underlying
batch when sharing a new result; summaries alone do not replace execution evidence.

## Verification

```sh
python3 -B -m unittest discover -s paper_artifacts -p 'test_summarize_reruns.py'
```

These fixture-based tests check aggregation, score budgets, identities, native
SWE grading, Node retries, missing-run rejection, evidence paths and output
protection. They do not authenticate a model service or represent a new long-task
experiment. Live Linux/model execution must be verified in the operator's own
authorized environment.
