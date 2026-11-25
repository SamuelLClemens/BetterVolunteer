"""How many places a volunteer day has left (slice SO1): the people signed up, the places held for crew members and buddies, and what remains. A mixin of `Event`, which keeps `taken_count`; the held places are counted by `apps/crews/holds.py` and cost nothing while both switches are off."""


class Capacity:
    """Needs `capacity` (None: no limit) and `taken_count` on the day it is mixed into."""

    @property
    def held_count(self):
        """Places held for a crew member or a buddy and not yet taken or lapsed: 0, without a query, while both switches are off. A list page counts them in its own query (`held`)."""
        from apps.crews import holds  # imported late: crews builds on the day model

        held = getattr(self, "held", None)
        return holds.live_count(self) if held is None else held

    @property
    def spots_left(self):
        """Places still free (not signed up and not held), or None when the day has no limit."""
        if self.capacity is None:
            return None
        return max(0, self.capacity - self.taken_count - self.held_count)

    @property
    def is_full(self):
        return self.capacity is not None and self.taken_count + self.held_count >= self.capacity
