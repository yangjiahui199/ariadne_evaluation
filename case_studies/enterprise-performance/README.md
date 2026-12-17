# Industrial performance-optimization case study

This folder is the author-approved industrial supplement to the runtime-harness paper. It is separate from the 610-run benchmark and its metric manifest.

- `source-manuscript.pdf`: byte-identical copy of the 17-page companion manuscript.
- `reported-task-records.csv`: anonymized fields exported from that manuscript's underlying reporting data. Resource-capacity projections, model labels and token volumes are intentionally not copied.
- `manifest.json`: source/export hashes, reporting units, aggregate checks and evidence limitations.

The source describes Ariadne CPU/memory workflows on nine services in six business domains. Eleven task records contain 272 rounds and 1,269.86 elapsed task-hours. The longest record spans 322.78 hours (13.45 days); eight records contain 29 non-voluntary stops.

Stop counts are not autonomous-recovery or human-intervention counts. The source contains task-level durations and endpoints, not timestamped stop/resume/checkpoint traces. The separate author-reported continuation observation is qualitative. A 5 pp endpoint threshold is not a task-completion verdict.

The author confirmed that the PDF is de-identified and authorized its public upload on 2026-12-17. Named authors and their scholarly contact information are retained intentionally. The source manuscript remains attributed to its named authors; third-party materials retain their existing rights and are not automatically relicensed by the repository's MIT license.

For review, read the companion PDF first, then compare its Section 4.1, Section 4.3, Figure 5, Table 1 and Figure 4 with `reported-task-records.csv`. `manifest.json` records the source/export hashes, units and interpretation. The runtime-harness paper links these artifacts at a fixed Git commit rather than a local filesystem path.
