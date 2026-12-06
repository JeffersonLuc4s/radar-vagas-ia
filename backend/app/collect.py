"""Entry point: `python -m app.collect` downloads jobs and stores the new ones."""

import logging

import httpx
from dotenv import load_dotenv

from app import db
from app.collectors import remotive

USER_AGENT = "radar-vagas-ia/0.1 (portfolio project; +https://github.com/JeffersonLuc4s/radar-vagas-ia)"

log = logging.getLogger("collect")


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    with httpx.Client(headers={"User-Agent": USER_AGENT}) as client:
        jobs = remotive.fetch_jobs(client)
    log.info("remotive: %d jobs downloaded", len(jobs))

    with db.connect() as conn:
        new = db.save_jobs(conn, jobs)
    log.info("remotive: %d new jobs saved", new)


if __name__ == "__main__":
    main()
