from config import settings

# The compiled graph is a module-level singleton, so the checkpointer must be
# one too -- calling get_checkpointer() twice would otherwise open a second
# SQLite connection to the same file.
_checkpointer = None
_sqlite_conn = None


def get_checkpointer():
    """Returns the checkpointer instance to hand to graph.compile().

    Production uses SQLite so sessions survive a server restart; development
    uses an in-memory saver.

    Note on construction: AsyncSqliteSaver.from_conn_string() returns an async
    context manager, not a saver, so it cannot be used here -- the checkpointer
    has to outlive any `with` block. Constructing AsyncSqliteSaver(conn)
    directly gives a saver whose lifetime is the process; it starts the
    connection and creates its tables lazily on first use.
    """
    global _checkpointer, _sqlite_conn

    if _checkpointer is not None:
        return _checkpointer

    if settings.ENV == "production":
        import aiosqlite
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        settings.SESSIONS_DB.parent.mkdir(parents=True, exist_ok=True)
        _sqlite_conn = aiosqlite.connect(str(settings.SESSIONS_DB))
        _checkpointer = AsyncSqliteSaver(_sqlite_conn)
    else:
        from langgraph.checkpoint.memory import MemorySaver

        _checkpointer = MemorySaver()

    return _checkpointer


async def close_checkpointer() -> None:
    """Closes the SQLite connection. Call from the FastAPI shutdown/lifespan
    handler -- without it, aiosqlite's worker thread outlives the event loop
    and raises "Event loop is closed" during interpreter teardown."""
    global _checkpointer, _sqlite_conn

    if _sqlite_conn is not None:
        try:
            await _sqlite_conn.close()
        except Exception:
            pass
        _sqlite_conn = None

    _checkpointer = None
