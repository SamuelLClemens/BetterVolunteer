"""Renders the alert policy files in scripts/monitoring/ with the service and job names of country_matrix.py (slice SR1, docs/OPS.md, Monitoring and alerts)."""
# Usage: python3 -I scripts/alerts.py render NAME [--channel CHANNEL]    (NAME is uptime, 5xx or jobs-failed; prints the policy as JSON)
#        python3 -I scripts/alerts.py check                              (renders all three; exits 1 if a name or placeholder is wrong)
# The notification channel is a Cloud Monitoring resource name (projects/<id>/notificationChannels/<n>), never an email address:
# scripts/alerts-setup.sh creates the channel at apply time from the STAFF_EMAIL variable and passes only its resource name here.

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import country_matrix  # noqa: E402  (one definition of every service and job name)

POLICIES = ("uptime", "5xx", "jobs-failed")
DIR = HERE / "monitoring"
TEST_JOB = "bv-alert-test"  # the temporary failing job of `alerts-setup.sh test-start`; the job filter names it so the real policy is the one tested
PLACEHOLDER_CHANNEL = "CHANNEL_NAME_FILLED_AT_APPLY"
NAME = re.compile(r"^[a-z0-9-]+$")


def _legs():
    """Both countries' names; an Israeli name that is not live yet matches nothing, which costs nothing."""
    return [country_matrix.names("bv", "bv-web"), country_matrix.names("bv-il", "bv-web-il")]


def service_names():
    return [leg["service"] for leg in _legs()]


def job_names():
    """Every job that must never fail quietly: the four of the brief, for each country, plus the temporary test job."""
    keys = ("backup_job", "remind_job", "notify_job", "feeds_job")
    return [leg[key] for leg in _legs() for key in keys] + [TEST_JOB]


def _alternation(names):
    """A regular expression for Cloud Monitoring's full_match; names are plain lower-case words and hyphens, so nothing needs escaping."""
    bad = [n for n in names if not NAME.match(n)]
    if bad:
        raise ValueError("name not safe for a filter: %s" % bad[0])
    return "|".join(names)


def service_regex():
    return _alternation(service_names())


def job_regex():
    return _alternation(job_names())


def render(name, channel=PLACEHOLDER_CHANNEL):
    """The policy `name` as a dict, with the notification channel and the names filled in."""
    if name not in POLICIES:
        raise ValueError("unknown policy %s (one of %s)" % (name, ", ".join(POLICIES)))
    text = (DIR / ("policy-%s.json" % name)).read_text(encoding="utf-8")
    text = text.replace("__CHANNEL__", channel)
    text = text.replace("__SERVICE_REGEX__", service_regex()).replace("__JOB_REGEX__", job_regex())
    left = re.findall(r"__[A-Z_]+__", text)
    if left:
        raise ValueError("placeholder left in policy %s: %s" % (name, left[0]))
    return json.loads(text)


def main(argv):
    if argv[:1] == ["render"] and len(argv) >= 2:
        channel = argv[argv.index("--channel") + 1] if "--channel" in argv else PLACEHOLDER_CHANNEL
        print(json.dumps(render(argv[1], channel), indent=2))
        return 0
    if argv[:1] == ["check"]:
        for name in POLICIES:
            policy = render(name)
            print("%s: %s, %d condition" % (name, policy["displayName"], len(policy["conditions"])))
        return 0
    print(
        __doc__.strip() + "\nusage: alerts.py render NAME [--channel CHANNEL] | check",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
