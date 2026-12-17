# Bundled simulator source

`dev-sim-v0.2.9/` contains the bundled version 0.2.9 simulator source
snapshot, with private source identifiers redacted.
Git metadata, installed packages, and runtime data are not included.
The adjacent provenance JSON records the import and publication boundaries.

Run without installation using Node.js 22 or newer:

```sh
node vendor/dev-sim-v0.2.9/bin/dev_sim.js --version --json
node vendor/dev-sim-v0.2.9/bin/dev_sim.js --help
```

The five development-platform operations are simulations, not real builds,
deployments, functional tests, AB experiments, or releases. Local code
acceptance tests are separate. The CLI does not enforce the caller's workflow.
Its source README describes state, waiting, failures, and snapshot semantics.

This import does not rerun or alter historical experiment evidence, nor prove
that every historical client binary equals the bundled source snapshot.

The package declares `UNLICENSED`; sanitization alone
does not grant redistribution permission. Obtain appropriate authorization,
review source and evidence for private information, and decide on licensing
before a public release. Keep upstream source and provenance intact during
that review.
