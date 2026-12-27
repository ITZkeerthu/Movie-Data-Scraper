from src.db.connection import Base, SessionLocal, engine
from src.models.movie import Movie
from src.services.queries import get_missing_data_movies


def _session_with(*movies):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    s = SessionLocal()
    s.add_all(movies)
    s.commit()
    return s


def test_excludes_movies_without_release_year_and_complete_movies():
    s = _session_with(
        Movie(id=1, title="NoYear"),
        Movie(id=2, title="Done", release_year=2000, poster_url="p", film_image_url="f"),
        Movie(id=3, title="NeedsPoster", release_year=2001, film_image_url="f"),
    )
    try:
        assert [m.id for m in get_missing_data_movies(s)] == [3]
    finally:
        s.close()
        Base.metadata.drop_all(engine)


def test_results_are_ordered_by_id_and_limited():
    s = _session_with(*[Movie(id=i, title=str(i), release_year=2000) for i in (5, 2, 9, 1)])
    try:
        assert [m.id for m in get_missing_data_movies(s, limit=3)] == [1, 2, 5]
    finally:
        s.close()
        Base.metadata.drop_all(engine)
