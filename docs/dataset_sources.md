# Data sources and splits

The final experiments use [MultiMWP](https://github.com/OmegaGamage/multiMWP/tree/master/dataset), Simple split, English and Urdu. Gamage et al. (2025), DOI [10.1109/TASLPRO.2025.3552936](https://doi.org/10.1109/TASLPRO.2025.3552936). The [dataset card](https://huggingface.co/datasets/NLPC-UOM/MultiMWP) lists CC BY 4.0.

- The [v1 manifest](../data/processed/multimwp_v1/expansion_manifest.json) records source hashes. The pool contains 240 demonstrations.
- The development set combines 31 original questions with [70 authored variants](../data/processed/multimwp_v1/dev_additions_70_verified.jsonl) across 14 families.
- [Version 2](../data/processed/multimwp_v2/README.md) applies 162 approved text corrections. See the [change log](../data/processed/multimwp_v2/changes.csv) and [review record](../data/processed/multimwp_v2/review.json). Run `python scripts/build_multimwp_v2.py --check` to verify the rebuild.

The earlier pilot used GSM8K training data under the [MIT license](../data/LICENSE_GSM8K.txt). The [pilot source notes](../archive/docs/dataset_sources.md) include the proposed MGSM evaluation, which was never run.
