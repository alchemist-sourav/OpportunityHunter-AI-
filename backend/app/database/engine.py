import contextvars
from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import DatabaseNotConfiguredError

_engine: Engine | None = None
_session_factory: sessionmaker | None = None

_user_id_context: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "app.user_id", default=None
)


def set_user_context(user_id: str) -> None:
    _user_id_context.set(user_id)


def get_user_context() -> str | None:
    return _user_id_context.get()


def reset_user_context() -> None:
    _user_id_context.set(None)


class _RLSSession(Session):
    """Session that re-applies the RLS user context on every transaction.

    ``SET LOCAL`` is scoped to a single transaction, so services that call
    ``commit()`` mid-request must have the setting re-applied when the next
    transaction begins.
    """


def _apply_user_context(session: Session, transaction, connection) -> None:
    user_id = _user_id_context.get()
    if user_id and connection.dialect.name == "postgresql":
        connection.execute(
            text("SELECT set_config('app.user_id', :user_id, true)"),
            {"user_id": user_id},
        )


event.listen(_RLSSession, "after_begin", _apply_user_context)


def get_engine() -> Engine:
    global _engine, _session_factory
    settings = get_settings()
    if not settings.database_url:
        raise DatabaseNotConfiguredError()
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_pre_ping=True,
        )
        _session_factory = sessionmaker(
            bind=_engine,
            class_=_RLSSession,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _engine


def get_session_factory() -> sessionmaker:
    if _session_factory is None:
        get_engine()
    assert _session_factory is not None, "session factory was not created"
    return _session_factory


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    factory = get_session_factory()
    session = factory()
    try:
        user_id = get_user_context()
        if user_id is not None:
            session.execute(
                text("SELECT set_config('app.user_id', :user_id, true)"),
                {"user_id": user_id},
            )
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        reset_user_context()


@contextmanager
def session_with_user_context() -> Generator[Session, None, None]:
    """Create a session with RLS user context applied via SET LOCAL.

    Services that bypass session_scope() (direct session_factory() usage)
    must use this to ensure app.user_id is set on every database transaction.
    """
    factory = get_session_factory()
    session = factory()
    try:
        user_id = get_user_context()
        if user_id is not None:
            session.execute(
                text("SELECT set_config('app.user_id', :user_id, true)"),
                {"user_id": user_id},
            )
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        reset_user_context()


def get_session() -> Generator[Session, None, None]:
    with session_scope() as session:
        yield session
