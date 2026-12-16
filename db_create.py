from pathlib import Path
import sqlite3
from contextlib import closing


def initialize_database(database_path="social.db", demo_pages=False):
    database = Path(database_path)
    if database.exists():
        return
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript(schema)
        if demo_pages:
            add_demo_posts(connection)


def add_demo_posts(connection):
    race_groups = [
        "Super sprint · Singapore",
        "Sprint · Auckland, New Zealand",
        "Olympic distance · Hamburg, Germany",
        "70.3 · Florianópolis, Brazil",
        "Full distance · Cairns, Australia",
        "Full distance · Québec, Canada",
    ]
    updates = [
        "Practiced laying out transition gear in the order I use it.",
        "Pool session today: worked on settling into a rhythm after the start.",
        "Rode in a crosswind and practiced holding a steady effort.",
        "Did a short run off the bike and kept the first kilometer easy.",
        "Packed my race bag and made a separate list for race morning.",
    ]
    with connection:
        for number in range(1, 99):
            race_group = race_groups[(number - 1) % len(race_groups)]
            update = updates[(number - 1) % len(updates)]
            connection.execute(
                "INSERT INTO messages (sender_id, message, created_at) VALUES (?, ?, ?)",
                (1 + (number - 1) % 3, f"{race_group} — Training log #{number}: {update}", "2026-11-20 09:00:00"),
            )


if __name__ == "__main__":
    initialize_database(demo_pages=True)
