"""Size of the database around a register load (H6, PostgreSQL only): read before and after, and a stop before Neon Free's 1 GB write block."""

from django.db import connection

MB = 1024 * 1024
STOP_MB = 700  # the owner's limit: Neon Free blocks writes at 1 GB, and volunteers could no longer log hours
ROOM_MB = 40  # what the largest list adds (the EO BMF: about 30 MB, estimated in H6); a load does not start without this much room


def read_bytes():
    """(database size, registry table size with its index) in bytes as the database reports them, or None where the size cannot be read (SQLite)."""
    if connection.vendor != "postgresql":
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_database_size(current_database()), pg_total_relation_size('orgs_registryentry')"
        )
        database, table = cursor.fetchone()
    return database, table


def read():
    """The same two sizes in megabytes to one decimal (a table of a few 8 KB pages reads 0.0), or None where the size cannot be read (SQLite)."""
    sizes = read_bytes()
    if sizes is None:
        return None
    return round(sizes[0] / MB, 1), round(sizes[1] / MB, 1)


def describe(sizes):
    """One line for the load's output."""
    if sizes is None:
        return "not measured (only PostgreSQL reports it)"
    return f"database {sizes[0]} MB, register table {sizes[1]} MB"


def room(sizes):
    """None while there is room for another list, otherwise the sentence that says why the load must stop."""
    if sizes is not None and sizes[0] + ROOM_MB > STOP_MB:
        return (
            f"The database is {sizes[0]} MB and a list can add about {ROOM_MB} MB: past the {STOP_MB} MB limit "
            "(Neon Free blocks writes at 1 GB). No further list was loaded; report this to the owner."
        )
    return None
