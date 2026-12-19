from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import DB_URL


class Base(DeclarativeBase):
    pass


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    expense_date: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(50), index=True)
    description: Mapped[str] = mapped_column(String(200), default="")
    payment_method: Mapped[str] = mapped_column(String(30), default="UPI")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Budget(Base):
    __tablename__ = "budgets"

    category: Mapped[str] = mapped_column(String(50), primary_key=True)
    monthly_limit: Mapped[float] = mapped_column(Float)


_is_sqlite = DB_URL.startswith("sqlite")
engine = create_engine(
    DB_URL, hide_parameters=True, connect_args={"check_same_thread": False} if _is_sqlite else {}
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)
