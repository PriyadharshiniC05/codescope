"""SQLite database setup (swap the URL for Postgres in production)."""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime, timezone

DATABASE_URL = "sqlite:///./codescope.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    filename = Column(String, default="untitled")
    language = Column(String, index=True)
    score = Column(Float)
    loc = Column(Integer)
    counts_json = Column(Text)      # {"critical":1,"high":2,...}
    sub_scores_json = Column(Text)  # {"bugs":8.2,"security":7.0,...}
    issues_json = Column(Text)      # full issue list, serialized
    code_snapshot = Column(Text)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
