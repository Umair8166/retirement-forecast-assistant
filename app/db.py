import json

from sqlalchemy import ForeignKey, create_engine, select
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    selectinload,
    sessionmaker,
)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    scenarios: Mapped[list["Scenario"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str]
    params_json: Mapped[str]
    projected_pot: Mapped[float]
    user: Mapped[User] = relationship(back_populates="scenarios")


def make_session_factory(url: str = "sqlite:///./app.db", **kwargs) -> sessionmaker:
    engine = create_engine(url, **kwargs)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def save_scenario(session: Session, email: str, name: str, params: dict, pot: float) -> Scenario:
    user = session.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email)
        session.add(user)
    scenario = Scenario(user=user, name=name, params_json=json.dumps(params), projected_pot=pot)
    session.add(scenario)
    session.commit()
    return scenario


def users_with_scenarios_naive(session: Session) -> list[User]:
    """Lazy-loads scenarios per user: 1 query + N queries (the N+1 problem)."""
    users = list(session.scalars(select(User)))
    for u in users:
        _ = len(u.scenarios)
    return users


def users_with_scenarios(session: Session) -> list[User]:
    """Eager loading: always 2 queries, however many users there are."""
    return list(session.scalars(select(User).options(selectinload(User.scenarios))))
