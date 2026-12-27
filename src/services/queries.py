from ..models.movie import Movie
from sqlalchemy.orm import Session


def get_missing_data_movies(db: Session, limit: int = 100):
    """Movies that still lack a poster or film image and can actually be scraped.

    Movies without a release_year are excluded: the scraper cannot build a
    Wikipedia page title for them, so they would only use up batch slots on
    every run. Results are ordered by id so batches are deterministic.
    """
    return (
        db.query(Movie)
        .filter(Movie.release_year.isnot(None))
        .filter((Movie.poster_url.is_(None)) | (Movie.film_image_url.is_(None)))
        .order_by(Movie.id)
        .limit(limit)
        .all()
    )
