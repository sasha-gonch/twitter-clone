from pathlib import Path
import sqlite3
from contextlib import closing


def initialize_database(database_path="social.db", demo_pages=False):
    """Create a missing database at this path; preserve an existing one."""
    database = Path(database_path)
    new_database = not database.exists()
    features = Path(__file__).with_name("features.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(database)) as connection:
        if new_database:
            schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
            connection.executescript(schema)
            if demo_pages:
                add_demo_posts(connection)
        connection.executescript(features)


def add_demo_posts(connection):
    """Make three pages of fictional campus projects on a fresh database."""
    projects = ["Bike route map", "Repair cafe", "Garden directory", "Bus stop guide"]
    updates = ["draft ready for review", "checklist updated", "looking for a volunteer"]
    with connection:
        for number in range(1, 99):
            project = projects[(number - 1) % len(projects)]
            update = updates[(number - 1) % len(updates)]
            connection.execute(
                "INSERT INTO messages (sender_id, message, created_at) VALUES (?, ?, ?)",
                (1 + (number - 1) % 3, f"Demo #{number}: {project} — {update}.", "2026-11-20 09:00:00"),
            )


if __name__ == "__main__":
    initialize_database(demo_pages=True)
