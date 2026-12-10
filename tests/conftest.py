import os
import sys
import tempfile

os.environ.setdefault("DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "t.db"))
os.environ.setdefault("SESSION_SECRET", "test-secret-0123456789abcdef")
os.environ.setdefault("APP_PEPPER", "test-pepper-0123456789abcdefghijkl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def pytest_sessionstart(session):
    from app.models import Base
    from app.db import engine
    Base.metadata.create_all(engine)
