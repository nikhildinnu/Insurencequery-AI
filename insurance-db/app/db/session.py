# app/db/session.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://ins_user:ins_pass@localhost:5432/insurance_db")

# echo=True can be helpful during development
engine = create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)

# convenience alias for scripts
def create_tables():
    from app.db.models import Base
    Base.metadata.create_all(bind=engine)
