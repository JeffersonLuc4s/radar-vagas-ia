"""Entry point: `python -m app.extract --limit 50` sends pending jobs to the LLM.

Only jobs whose content hash has no row in `extractions` are sent, so running
this twice never pays for the same posting twice.
"""

import argparse
import logging

import anthropic
from dotenv import load_dotenv

from app import db
from app.extraction import MODEL, PROMPT_VERSION, ExtractionError, extract_job

# Claude Haiku 5.5 list prices in USD per million tokens (prompts up to 100K tokens).
# Used only to log an estimate; check https://www.anthropic.com/pricing for current values.
PRICE_INPUT_PER_MTOK = 0.10
PRICE_OUTPUT_PER_MTOK = 0.50

log = logging.getLogger("extract")


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    return (input_tokens * PRICE_INPUT_PER_MTOK + output_tokens * PRICE_OUTPUT_PER_MTOK) / 1_000_000


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract structured data from pending jobs.")
    parser.add_argument("--limit", type=int, default=50, help="max jobs to process in this run")
    args = parser.parse_args()

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    done = failed = total_in = total_out = 0

    with db.connect() as conn:
        jobs = db.pending_jobs(conn, args.limit)
        log.info("%d jobs pending extraction", len(jobs))

        for job in jobs:
            try:
                result = extract_job(client, job.title, job.company, job.location, job.description)
            except (ExtractionError, anthropic.BadRequestError) as exc:
                # Problem with this posting only: log it and move on.
                failed += 1
                log.warning("skipped %s (%s): %s", job.content_hash[:12], job.title, exc)
                continue
            # Other API errors (auth, rate limit after SDK retries, outage) stop the run.

            db.save_extraction(conn, job.content_hash, result, MODEL, PROMPT_VERSION)
            done += 1
            total_in += result.input_tokens
            total_out += result.output_tokens

    log.info(
        "done: %d extracted, %d skipped, %d input + %d output tokens, ~US$ %.4f",
        done, failed, total_in, total_out, estimate_cost(total_in, total_out),
    )


if __name__ == "__main__":
    main()
