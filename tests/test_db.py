from sqlalchemy import event
from sqlalchemy.pool import StaticPool

from app.db import make_session_factory, save_scenario, users_with_scenarios, users_with_scenarios_naive


def make_db(users=5, per_user=3):
    factory = make_session_factory(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    with factory() as s:
        for u in range(users):
            for n in range(per_user):
                save_scenario(s, f"user{u}@example.com", f"plan{n}", {"a": 1}, 1000.0 * n)
    return factory


def count_queries(factory, fn):
    session = factory()
    queries = []
    event.listen(session.get_bind(), "before_cursor_execute", lambda *a, **k: queries.append(1))
    fn(session)
    return len(queries)


def test_naive_version_has_n_plus_one_queries():
    assert count_queries(make_db(users=5), users_with_scenarios_naive) == 1 + 5


def test_eager_loading_uses_constant_queries():
    assert count_queries(make_db(users=5), users_with_scenarios) == 2
    assert count_queries(make_db(users=20), users_with_scenarios) == 2


def test_same_user_email_reuses_the_user_row():
    factory = make_db(users=1, per_user=3)
    with factory() as s:
        users = users_with_scenarios(s)
    assert len(users) == 1 and len(users[0].scenarios) == 3
