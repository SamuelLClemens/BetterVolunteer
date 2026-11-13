"""Works out which countries a deploy, daily-jobs or backup run covers and the names each one uses (slice CS2, docs/MASTER-PLAN.md 6.3)."""
# Usage: python3 scripts/country_matrix.py [--require FIELD] [--github-output]
# Reads the repository variables from the environment (the workflows pass them in) and prints the matrix as JSON. --github-output also writes
# `matrix` and `count` to $GITHUB_OUTPUT. --require FIELD keeps only the legs whose FIELD is not empty (backup.yml asks for backup_bucket).
# The United States leg is today's one service exactly (names, secrets, jobs, variables); the Israeli leg is added only while IL_ENABLED is exactly "1".

import json
import os
import sys

IL_HOST = "il.bettervolunteer.org"
IL_IMAGE_BUCKET = "bv-images-il-4817"
RP_ID = "bettervolunteer.org"  # the passkey relying-party ID of both instances (docs/MASTER-PLAN.md 6.4)


def names(prefix, service):
    """Everything an instance is called, from its prefix: bv is the United States, bv-il is Israel."""
    return {
        "service": service,
        "runtime_sa": "%s-runtime" % prefix,
        "migrate_job": "%s-migrate" % prefix,
        "backup_job": "%s-backup" % prefix,
        "notify_job": "%s-notify-openings" % prefix,
        "remind_job": "%s-remind-days" % prefix,
        "feeds_job": "%s-refresh-feeds" % prefix,
        "django_key": "%s-django-secret-key" % prefix,
        "db_url": "%s-database-url" % prefix,
        "db_url_direct": "%s-database-url-direct" % prefix,
        "resend_secret": "%s-resend-api-key" % prefix,
    }


def build(env):
    """The legs for these variables: the United States always, Israel when IL_ENABLED is 1."""
    get = lambda name: env.get(name, "").strip()  # noqa: E731
    legs = [
        {
            "country": "US",
            **names("bv", "bv-web"),
            "custom_hosts": get("CUSTOM_HOSTS"),
            "email_enabled": get("EMAIL_ENABLED"),
            "claim_bucket": get("CLAIM_BUCKET"),
            "image_bucket": get("IMAGE_BUCKET"),
            "nonprofit_open": get("NONPROFIT_OPEN"),
            "backup_bucket": get("BACKUP_BUCKET"),
            "instance_env": "",
            "smoke_args": "",
            "optional_nps_key": True,
            "check_secrets": False,
            "allow_placeholder": False,
        }
    ]
    if get("IL_ENABLED") == "1":
        project = get("PROJECT_ID")
        legs.append(
            {
                "country": "IL",
                **names("bv-il", "bv-web-il"),
                "custom_hosts": IL_HOST,
                "email_enabled": get("IL_EMAIL_ENABLED"),
                "claim_bucket": "",
                "image_bucket": IL_IMAGE_BUCKET,
                "nonprofit_open": get("IL_NONPROFIT_OPEN"),
                "backup_bucket": "%s-bv-il-backups" % project if project else "",
                "instance_env": "@".join(
                    ["BV_COUNTRY=IL", "BV_SITE_HOST=%s" % IL_HOST, "BV_WEBAUTHN_RP_ID=%s" % RP_ID]
                ),
                "smoke_args": "--host %s --country IL" % IL_HOST,
                "optional_nps_key": False,
                "check_secrets": True,
                "allow_placeholder": True,
            }
        )
    return legs


def render(env, require=None):
    legs = [leg for leg in build(env) if not require or leg.get(require)]
    return {"include": legs}


def main(argv):
    require = argv[argv.index("--require") + 1] if "--require" in argv else None
    matrix = render(os.environ, require)
    text = json.dumps(matrix, separators=(",", ":"))
    print(json.dumps(matrix, indent=2))
    if "--github-output" in argv:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write("matrix=%s\ncount=%d\n" % (text, len(matrix["include"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
