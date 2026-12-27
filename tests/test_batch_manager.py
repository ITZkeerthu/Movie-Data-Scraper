import pytest
from src.db.connection import Base, SessionLocal, engine
from src.models.batch_progress import BatchProgress
from src.models.movie import Movie
from src.services import batch_manager


@pytest.fixture(autouse=True)
def db(monkeypatch):
    monkeypatch.setattr(batch_manager.time, "sleep", lambda s: None)
    # Never reach Wikipedia from tests; individual tests override this.
    monkeypatch.setattr(batch_manager, "fetch_wikipedia_page", lambda t, y: "<p>x</p>")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    s = SessionLocal()
    s.add_all([Movie(id=1, title="A", release_year=2001), Movie(id=2, title="B", release_year=2002)])
    s.commit()
    s.close()
    yield
    Base.metadata.drop_all(engine)


def _batch(batch_id):
    s = SessionLocal()
    try:
        b = s.query(BatchProgress).filter_by(batch_id=batch_id).one()
        return b.status, b.processed_records, b.last_processed_id, b.end_time
    finally:
        s.close()


def test_invalid_rate_limit_rejected():
    with pytest.raises(ValueError):
        batch_manager.start_batch(10, 0)


def test_batch_completes_and_records_progress():
    status, done, last_id, end = _batch(batch_manager.start_batch(10, 5.0))
    assert (status, done, last_id) == ("completed", 2, 2)
    assert end is not None


def test_batch_marked_failed_on_error(monkeypatch):
    def boom(_):
        raise RuntimeError("stop")
    monkeypatch.setattr(batch_manager.time, "sleep", boom)
    with pytest.raises(RuntimeError):
        batch_manager.start_batch(10, 5.0)
    s = SessionLocal()
    b = s.query(BatchProgress).one()
    assert b.status == "failed" and b.end_time is not None
    s.close()


def test_batch_scrapes_and_stores_fields(monkeypatch):
    s = SessionLocal()
    s.add(Movie(id=3, title="C", release_year=2020))
    s.commit()
    s.close()
    html = ('<table class="infobox"><img src="https://x.org/p.jpg"></table>'
            '<h2 id="Plot">Plot</h2><p>A plot.</p>')
    monkeypatch.setattr(batch_manager, "fetch_wikipedia_page", lambda t, y: html)
    status, done, _, _ = _batch(batch_manager.start_batch(10, 5.0))
    assert (status, done) == ("completed", 3)
    s = SessionLocal()
    m = s.get(Movie, 3)
    assert m.poster_url == "https://x.org/p.jpg" and m.synopsis == "A plot."
    s.close()


def test_batch_continues_when_a_fetch_fails(monkeypatch):
    s = SessionLocal()
    s.add(Movie(id=3, title="C", release_year=2020))
    s.commit()
    s.close()

    def fail(t, y):
        raise RuntimeError("network down")
    monkeypatch.setattr(batch_manager, "fetch_wikipedia_page", fail)
    status, done, _, _ = _batch(batch_manager.start_batch(10, 5.0))
    assert (status, done) == ("completed", 3)
