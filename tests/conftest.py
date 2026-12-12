"""Pytest configuration.

The suite creates and drops tables (``Base.metadata.drop_all``), so it must never
run against a real database. ``DATABASE_URL`` is forced to an in-memory SQLite
database before any ``src`` module reads the settings, which also lets the tests
run without a ``.env`` file or a local PostgreSQL server.
"""
import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
