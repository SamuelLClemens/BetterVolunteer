"""Management command: tell members when volunteer days open where they live (L9). Safe to run more than once a day; the go-live session schedules it daily."""

from django.core.management.base import BaseCommand

from apps.belonging import chat as day_chat
from apps.belonging import config as belonging
from apps.crews import config as crews
from apps.crews import holds
from apps.events import openings
from apps.giving import config as giving
from apps.giving import draw as prize_draw
from apps.nearme.find import digest
from apps.profiles import digest as impact_digest
from apps.profiles import impactconfig, viewcount
from apps.quests import config as quests
from apps.quests import nextday
from apps.socials import config as socials
from apps.socials import purge as socials_purge


class Command(BaseCommand):
    help = (
        "Tell members who joined with a city or country, once, that volunteer days are open there."
    )

    def handle(self, *args, **options):
        if impactconfig.digest_enabled():  # IM1 (legal item 151b): first, while the day's emails are not yet spent; it keeps its own budget and the last emails of the day free
            self.stdout.write(f"{impact_digest.send_due()} impact digests")
        if (
            quests.settings().next_day_enabled
        ):  # V2 (legal item 620): its own budget, the last emails of the day kept free
            self.stdout.write(f"{nextday.send_due()} next-day emails")
        viewcount.prune()  # IM1: daily view totals older than `views_keep_days` go, whether or not the email is on
        self.stdout.write(f"{openings.notify()} notices")
        self.stdout.write(
            f"{digest.send_due()} find digests"
        )  # FD1: saved searches ride on this daily job
        if (
            crews.any_enabled()
        ):  # SO1: places held for crews and buddies whose time has passed lapse here too
            self.stdout.write(f"{holds.lapse_due()} held places lapsed")
        if (
            giving.winners_enabled()
        ):  # BZ9: closed draws are drawn, unanswered prizes pass on, old entry lists go
            self.stdout.write(f"{prize_draw.run_due()} draws and second draws made")
        if belonging.chat_enabled():  # SO2: chats that closed long ago lose their messages here too
            deleted = day_chat.purge()
            if deleted:
                self.stdout.write(f"{deleted} chat messages deleted")
        if socials.socials_enabled():  # SO3: replies to socials that started long ago go here too
            gone = socials_purge.run()
            if gone:
                self.stdout.write(f"{gone} socials replies deleted")
