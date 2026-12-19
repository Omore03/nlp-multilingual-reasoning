# Runner 1.5.0 provenance

- This is the runner that produced B1+B4 and B5, recovered on 18 December 2026. It is the 1.6.0 source without the PROPOSED_STRATEGIES allow-list.
- Its SHA-256 is b15a1e2432f8ba7333158815c3152577e66c9b73da417ff51fece2b78d35f05b. That equals the hash recorded in both manifests, so the file is byte-identical to the one that ran.
- It is kept for provenance only. It is not importable from here and does not need to run.
- Recheck it with sha256sum archive/runner_1.5.0/runner.py and compare the result with identity.sources["src/inference/runner.py"] in both manifests.
