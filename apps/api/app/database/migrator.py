import hashlib
import re
from dataclasses import dataclass
from importlib.resources import files

import psycopg

_MIGRATION_PATTERN = re.compile(r"^(?P<version>\d{4})_(?P<name>[a-z0-9_]+)\.sql$")
_MIGRATION_LOCK_ID = 4_604_768_443_277_104


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    sql: str
    checksum: str


def discover_migrations() -> list[Migration]:
    discovered: list[Migration] = []
    for resource in files("app.database.sql").iterdir():
        match = _MIGRATION_PATTERN.match(resource.name)
        if not match:
            continue
        sql = resource.read_text(encoding="utf-8")
        discovered.append(
            Migration(
                version=match.group("version"),
                name=match.group("name"),
                sql=sql,
                checksum=hashlib.sha256(sql.encode("utf-8")).hexdigest(),
            )
        )
    migrations = sorted(discovered, key=lambda migration: migration.version)
    versions = [migration.version for migration in migrations]
    if len(versions) != len(set(versions)):
        raise RuntimeError("Duplicate database migration version")
    return migrations


def migrate_database(database_url: str) -> list[str]:
    """Apply pending migrations and return the versions applied by this run."""

    applied_now: list[str] = []
    with psycopg.connect(database_url, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", (_MIGRATION_LOCK_ID,))
            try:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS fourthdahn_schema_migrations (
                        version TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        checksum TEXT NOT NULL,
                        applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
                cursor.execute(
                    "SELECT version, checksum FROM fourthdahn_schema_migrations"
                )
                applied = {str(row[0]): str(row[1]) for row in cursor.fetchall()}

                for migration in discover_migrations():
                    prior_checksum = applied.get(migration.version)
                    if prior_checksum:
                        if prior_checksum != migration.checksum:
                            raise RuntimeError(
                                f"Migration {migration.version} checksum does not match "
                                "the applied migration"
                            )
                        continue
                    with connection.transaction():
                        cursor.execute(migration.sql)
                        cursor.execute(
                            """
                            INSERT INTO fourthdahn_schema_migrations
                                (version, name, checksum)
                            VALUES (%s, %s, %s)
                            """,
                            (migration.version, migration.name, migration.checksum),
                        )
                    applied_now.append(migration.version)
            finally:
                cursor.execute("SELECT pg_advisory_unlock(%s)", (_MIGRATION_LOCK_ID,))
    return applied_now


def database_configured(database_url: str | None) -> bool:
    return bool(database_url and database_url.strip())
