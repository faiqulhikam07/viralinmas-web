from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.models import Base

# Alembic loads ``env.py`` itself into a throwaway module
# whose globals vanish with the command, so a registry kept
# here would be unreadable from the caller. Instead the
# consumed connection is recorded on the ``Config`` that the
# caller owns and keeps, under a private attribute:
#
#     config.attributes.setdefault(
#         "b09b_consumed_connections", []
#     )
#
# Only ``run_migrations_online`` writes to it, and only for
# a caller-supplied connection, so production Alembic usage
# is unaffected.
CONSUMED_CONNECTIONS_ATTRIBUTE = (
    "b09b_consumed_connections"
)


def _record_consumed_connection(
    connection,
) -> None:
    """Record the connection that is about to run DDL.

    Written on ``config.attributes`` so the CALLER can read
    the exact object Alembic consumed, without relying on
    this throwaway module's globals.
    """
    recorded = config.attributes.setdefault(
        CONSUMED_CONNECTIONS_ATTRIBUTE,
        [],
    )

    recorded.append(connection)


config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"),)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def _get_supplied_connection():
    """Connection supplied by the caller, or ``None``.

    Alembic's standard external-connection pattern: a
    caller (a test or an embedding application) may put an
    already-open :class:`sqlalchemy.engine.Connection`
    into ``config.attributes["connection"]``. env.py must
    then run the migration context on THAT connection, so
    the DDL executes on the exact object the caller
    prepared (for example a connection whose session
    ``search_path`` was pinned and verified).

    Returns ``None`` when no connection was supplied, which
    keeps the normal production/programmatic Alembic
    behavior (``engine_from_config`` against the URL in
    the config) completely unchanged.
    """
    supplied = config.attributes.get("connection")

    if supplied is None:
        return None

    if not getattr(supplied, "in_transaction", None):
        raise TypeError(
            "config.attributes['connection'] harus berupa "
            "SQLAlchemy Connection yang sudah terbuka; "
            f"got {type(supplied).__name__!r}."
        )

    return supplied


def run_migrations_with_connection(connection) -> None:
    """Run migrations on a caller-owned connection.

    The connection is used exactly as supplied:

    * its URL is never replaced and no engine is built;
    * it is not closed or disposed here: ownership stays
      with the caller;
    * the migration context is configured on it with the
      same options the online path uses.

    Two OPTIONAL context overrides may be supplied through
    ``config.attributes``. They default to absent, so the
    production behavior is exactly the Alembic default
    (``transactional_ddl`` inferred from the backend,
    ``transaction_per_migration`` off):

    ``transactional_ddl``
        Explicit override for the backend transactional DDL
        assumption.
    ``transaction_per_migration``
        Run each revision in its own transaction.

    The B09B rehearsal sets both so that a revision that
    raises (the downgrade guard) rolls back cleanly instead
    of poisoning the shared connection with an aborted
    transaction. No production caller sets them.
    """
    configure_kwargs = {
        "connection": connection,
        "target_metadata": target_metadata,
        "compare_type": True,
    }

    for option in (
        "transactional_ddl",
        "transaction_per_migration",
    ):
        if option in config.attributes:
            configure_kwargs[option] = (
                config.attributes[option]
            )

    context.configure(**configure_kwargs)

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    supplied = _get_supplied_connection()

    if supplied is not None:
        _record_consumed_connection(supplied)

        run_migrations_with_connection(supplied)

        return

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        run_migrations_with_connection(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
