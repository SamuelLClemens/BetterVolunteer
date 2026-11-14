"""A member's waiting lists in "Download my data" (NP2): the days they wait for. The private note and tags a nonprofit keeps about a person are not part of it (legal item 129)."""

from apps.accounts import services as accounts


@accounts.exporter("waiting_lists")
def waiting(user):
    return [
        {
            "title": wait.event.title,
            "organization": wait.event.org.name,
            "starts_at": wait.event.starts_at.isoformat(),
            "joined_list": wait.created_at.isoformat(),
        }
        for wait in user.day_waits.select_related("event__org")
    ]
