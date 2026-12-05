from ..db.connection import SessionLocal
from ..models.movie import Movie
from ..models.batch_progress import BatchProgress
from ..services.queries import get_missing_data_movies
from ..services.scraper import fetch_wikipedia_page, parse_poster_url, parse_synopsis, parse_film_image_url
from ..services.update_service import apply_scraped_fields
from sqlalchemy import func
from sqlalchemy.orm import Session
import uuid
import time
import logging

logger = logging.getLogger(__name__)


def _scrape_one(movie) -> None:
    """Scrape one movie from Wikipedia and store the result.

    Per-movie problems (no release year, missing page, network error) are
    logged and skipped so a single bad title does not abort the whole batch.
    """
    if not movie.release_year:
        logger.warning("Skipping movie %s: no release_year", movie.id)
        return
    try:
        html = fetch_wikipedia_page(movie.title, movie.release_year)
    except Exception as exc:
        logger.warning("Could not fetch page for movie %s: %s", movie.id, exc)
        return
    apply_scraped_fields(
        movie.id, parse_poster_url(html), parse_synopsis(html), parse_film_image_url(html)
    )


def start_batch(batch_size: int, rate_limit: float):
    if rate_limit <= 0:
        raise ValueError("rate_limit must be greater than 0")
    db: Session = SessionLocal()
    batch_id = str(uuid.uuid4())
    try:
        movies = get_missing_data_movies(db, batch_size)
        batch = BatchProgress(
            batch_id=batch_id,
            total_records=len(movies),
            processed_records=0,
            status="running"
        )
        db.add(batch)
        db.commit()
        try:
            for movie in movies:
                time.sleep(1.0 / rate_limit)
                _scrape_one(movie)
                batch.processed_records += 1
                batch.last_processed_id = movie.id
                db.commit()
            batch.status = "completed"
        except Exception:
            # Don't leave the batch stuck in "running" forever.
            db.rollback()
            batch.status = "failed"
            raise
        finally:
            batch.end_time = func.current_timestamp()
            db.commit()
    finally:
        db.close()
    return batch_id
