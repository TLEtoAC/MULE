"""Independent CLI. Legacy progress tokens are for the existing stage parser."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .pipeline import run
    from .schema import read_table
    from .evaluation import labels_for
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from mule_pipeline.pipeline import run
    from mule_pipeline.schema import read_table
    from mule_pipeline.evaluation import labels_for


def main(argv=None):
    parser = argparse.ArgumentParser(description="MANTA account review")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--mapping", type=Path, help="JSON canonical name to column")
    parser.add_argument("--as-of")
    parser.add_argument("--mirrored", action="store_true")
    parser.add_argument("--model", type=Path, help="MANTA review model JSON")
    parser.add_argument("--threshold", default="auto")
    parser.add_argument("--budget", type=int)
    parser.add_argument("--audit-size", type=int, default=0)
    parser.add_argument("--gnn", action="store_true")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--label", help="Inline outcome column, for post-scoring evaluation")
    parser.add_argument("--label-owner")
    parser.add_argument("--outcomes", type=Path, help="Separate account_id,outcome file")
    parser.add_argument("--routing", choices=["auto", "manta"], default="auto")
    parser.add_argument("--profile", action="store_true", help="Print input observability")
    args = parser.parse_args(argv)
    if args.threshold == "fixed" and not args.model:
        parser.error("fixed requires a model with a validation cutoff")
    threshold = None if args.threshold in ("auto","fixed") else float(args.threshold)

    def load(path):
        return json.loads(path.read_text(encoding="utf-8-sig")) if path else None

    def progress(stage):
        names = ["Markov Steady-State Computation", "BFS Chain Tracer",
                 "BGLR GNN Pipeline", "Review and evaluation"]
        phases = ["normalize", "behaviour, flow, graph", "learning and fusion", "review"]
        print(f"STAGE {stage}: {names[stage-1]} [compatibility token] / MANTA {phases[stage-1]}",
              flush=True)

    outcomes = labels_for(read_table(args.outcomes), "account_id", "outcome") if args.outcomes else None
    result = run(read_table(args.input), mapping=load(args.mapping), as_of=args.as_of,
                 mirrored=args.mirrored, model=load(args.model), threshold=threshold,
                 budget=args.budget, seed=args.seed, workers=args.workers, gnn=args.gnn,
                 label=args.label, label_owner=args.label_owner, outcomes=outcomes,
                 audit_size=args.audit_size, progress=progress)
    result.save(args.output)
    if args.profile:
        print(json.dumps(result.report["observability"]))
    print(f"Saved {len(result.verdicts)} owners, {result.report['flagged']} for review")
    print("PIPELINE COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
