from sqlalchemy import create_engine, text

# Check viralinmas_b03f privileges
engine = create_engine(
    "postgresql+psycopg://viralinmas:Viralinmas2707@localhost:5432/viralinmas_dev"
)
with engine.connect() as conn:
    result = conn.execute(text(
        "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole "
        "FROM pg_roles WHERE rolname IN ('viralinmas_b03f', 'viralinmas_staging', 'viralinmas_app')"
    ))
    print("Roles:")
    for row in result:
        print(f"  {row[0]}: super={row[1]}, createdb={row[2]}, createrole={row[3]}")

    # Check if viralinmas_b03f can create databases
    result = conn.execute(text(
        "SELECT has_database_privilege('viralinmas_b03f', 'postgres', 'CREATE')"
    ))
    print(f"\nviralinmas_b03f has CREATE on postgres: {result.scalar()}")

engine.dispose()

# Try connecting as viralinmas_b03f
try:
    engine2 = create_engine(
        "postgresql+psycopg://viralinmas_b03f:viralinmas_b03f@localhost:5432/postgres",
        connect_args={"connect_timeout": 3},
    )
    with engine2.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        result = conn.execute(text("SELECT current_user"))
        print(f"\nConnected as: {result.scalar()}")
        try:
            conn.execute(text("CREATE DATABASE viralinmas_b07c_test"))
            print("Database viralinmas_b07c_test created!")
        except Exception as e:
            print(f"Cannot create database: {e}")
    engine2.dispose()
except Exception as e:
    print(f"\nCannot connect as viralinmas_b03f: {e}")
