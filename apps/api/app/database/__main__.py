from app.core.config import get_settings
from app.database.migrator import database_configured, migrate_database


def main() -> None:
    database_url = get_settings().database_url
    if not database_configured(database_url):
        raise SystemExit("DATABASE_URL is required to run migrations")
    applied = migrate_database(database_url or "")
    if applied:
        print(f"Applied migrations: {', '.join(applied)}")
    else:
        print("Database is already up to date")


if __name__ == "__main__":
    main()
