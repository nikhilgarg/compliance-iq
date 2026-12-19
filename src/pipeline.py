import embed
import ingest
import build_graph
import detect_gaps
import extract_requirements
import remediate
import argparse
import time

def get_steps(limit):
    """The pipeline steps in order, as (name, function) pairs."""
    return [
        ("Ingesting documents", lambda: ingest.main()),
        ("Embedding chunks", lambda: embed.main()),
        ("Extracting requirements", lambda: extract_requirements.main(limit)),
        ("Detecting gaps", lambda: detect_gaps.main(limit)),
        ("Building graph and scores", lambda: build_graph.main()),
        ("Drafting remediations", lambda: remediate.main(limit)),
    ]


def main(limit=None, from_step=1):
    if from_step < 1 or from_step > len(get_steps(limit)):
        raise SystemExit("from_step must be between 1 and the number of steps")
    steps = get_steps(limit)
    total_start = time.time()
    for i, (step_name, step_func) in enumerate(steps, start=1):
        if i < from_step:
            continue
        print(f"Starting step: {step_name}")
        step_start = time.time()
        try:
            step_func()
        except Exception as e:
            print(f"\nStep {i} ({step_name}) failed: {e}")
            print("Fix the error, then rerun with "
                  f"--from-step {i} to continue from here.")
            raise SystemExit(1)
        step_end = time.time()
        print(f"Step {i} done in time: {step_end - step_start:.2f} seconds")
    total_end = time.time() 
    print(f"Total pipeline time: {total_end - total_start:.2f} seconds")

if __name__ == "__main__":
    # Need to check limit
    parser = argparse.ArgumentParser(description="Run the Compliance IQ pipeline")
    parser.add_argument("--limit", type=int,
                        help="Only process the first N items in each AI step")
    parser.add_argument("--from-step", type=int, default=1,
                        help="Start from this step number (1-6)")
    args = parser.parse_args()
    main(args.limit, args.from_step)