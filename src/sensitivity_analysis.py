"""Two sensitivity analyses. Post-hoc, not preregistered; section S12 of the supplement.

``sensitivity_13`` leaves out MiniMax M3, Qwen 3.7 Plus and GLM 5.2, released after
the vignette bank became publicly accessible on 22 May 2026.
``sensitivity_reasoning`` treats as absent the 70 analysed voices whose call
generated more than 100 reasoning tokens although reasoning had been disabled.

Both read indices that were recomputed from the embeddings: dropping rows from the
main files would not be equivalent, because each contribution depends on the other
voices of its run. The single-model baselines and the comparison with the 560
possible thirteen-model panels need the embeddings and are not computed here.

    python3 src/sensitivity_analysis.py [--only NAME] [--permutations N] [--skip-bootstrap]
"""
import argparse
import json

import numpy as np
import pandas as pd

import confirmatory
import exploratory
import paths

#: Directory under data/indices/ and the models left out entirely.
ANALYSES = {"sensitivity_13": {"minimax/minimax-m3", "qwen/qwen3.7-plus", "z-ai/glm-5.2"},
            "sensitivity_reasoning": set()}


def analyse(name: str, excluded: set, permutations: int, bootstrap: bool) -> dict:
    source = paths.INDICES / name
    data = pd.read_csv(source / "per_model_dissent.csv")
    runs = pd.read_csv(source / "ensemble_indices.csv").merge(
        pd.read_csv(paths.VIGNETTE_STRATA), on="vignette_id")
    panel = pd.read_csv(paths.INDICES / "panel.csv")
    panel = panel[~panel["model"].isin(excluded)]
    if set(data["model"]) != set(panel["model"]):
        raise SystemExit("the data do not match the panel")

    def rng():
        return np.random.RandomState(exploratory.SEED)

    within = {}
    for picture, group in runs.groupby("clinical_picture"):
        means = group.groupby("openness_stratum")["n_eff"].mean()
        within[picture] = means["genuinely_distinct"] - means["shared_frame_ineffective"]
    results = {
        "post_hoc": True, "excluded": sorted(excluded), "n_obs": len(data),
        "variance_components": confirmatory.variance_components(data),
        "anova": confirmatory.sensitivity_anova(data),
        "permutation": confirmatory.permutation_test(data, permutations),
        "n_eff": runs["n_eff"].agg(["mean", "min", "max"]).to_dict(),
        "s_norm_mean": runs["s_norm"].mean(),
        "n_eff_by_picture": runs.groupby("clinical_picture")["n_eff"].mean().to_dict(),
        "n_eff_by_openness": runs.groupby("openness_stratum")["n_eff"].mean().to_dict(),
        "distinct_minus_ineffective": within,
        "rq2_family": exploratory.rq2_family_grouping(data, panel, rng()),
        "rq3_scale": exploratory.rq3_scale_pairs(data, panel, rng()),
        "rq4_most_divergent": exploratory.rq4_most_divergent_voice(data, rng()),
    }
    if bootstrap:
        results["rq5_variance"] = exploratory.rq5_variance_partition(data, rng())
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=sorted(ANALYSES))
    parser.add_argument("--permutations", type=int, default=confirmatory.N_PERMUTATIONS)
    parser.add_argument("--skip-bootstrap", action="store_true",
                        help="skip the variance-partition bootstrap, which refits the model")
    args = parser.parse_args()

    results = {name: analyse(name, excluded, args.permutations, not args.skip_bootstrap)
               for name, excluded in ANALYSES.items() if args.only in (None, name)}
    output = paths.ensure_results() / "sensitivity_analysis.json"
    output.write_text(json.dumps(results, indent=1, default=float))
    print(f"written: {output.relative_to(paths.ROOT)}")


if __name__ == "__main__":
    main()
