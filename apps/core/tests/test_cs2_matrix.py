"""The country matrix of the deploy, daily-jobs and backup workflows (slice CS2): with IL_ENABLED unset it is today's United States deploy name for name, the Israeli leg shares no name, secret, job or bucket with it, and the three workflows take every country-specific name from the matrix."""

import importlib.util
import re

import pytest

from apps.accounts.tests.client_address import ROOT

spec = importlib.util.spec_from_file_location(
    "country_matrix", ROOT / "scripts" / "country_matrix.py"
)
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)

WORKFLOWS = ROOT / ".github" / "workflows"
# What deploy.yml, daily-jobs.yml and backup.yml hard-coded before CS2 (read from main at 59aa476): the United States leg must keep every one.
TODAY = {
    "country": "US",
    "service": "bv-web",
    "runtime_sa": "bv-runtime",
    "migrate_job": "bv-migrate",
    "backup_job": "bv-backup",
    "notify_job": "bv-notify-openings",
    "remind_job": "bv-remind-days",
    "feeds_job": "bv-refresh-feeds",
    "django_key": "bv-django-secret-key",
    "db_url": "bv-database-url",
    "db_url_direct": "bv-database-url-direct",
    "resend_secret": "bv-resend-api-key",
}
US_VARIABLES = {
    "CUSTOM_HOSTS": "bettervolunteer.org",
    "EMAIL_ENABLED": "1",
    "CLAIM_BUCKET": "bv-claim-documents-4817",
    "IMAGE_BUCKET": "bv-images-4817",
    "NONPROFIT_OPEN": "1",
    "BACKUP_BUCKET": "bettervolunteer-prod-4817-bv-backups",
    "PROJECT_ID": "bettervolunteer-prod-4817",
}
IL_VARIABLES = {"IL_ENABLED": "1", "IL_EMAIL_ENABLED": "1", "IL_NONPROFIT_OPEN": "1"}


def test_with_il_enabled_unset_the_matrix_is_the_united_states_alone_as_before():
    legs = matrix.render(US_VARIABLES)["include"]
    assert len(legs) == 1
    leg = legs[0]
    assert {key: leg[key] for key in TODAY} == TODAY
    # The variables pass through untouched, and none of the instance settings the United States did not have before are set.
    assert leg["custom_hosts"] == "bettervolunteer.org" and leg["email_enabled"] == "1"
    assert (
        leg["claim_bucket"] == "bv-claim-documents-4817" and leg["image_bucket"] == "bv-images-4817"
    )
    assert (
        leg["nonprofit_open"] == "1"
        and leg["backup_bucket"] == "bettervolunteer-prod-4817-bv-backups"
    )
    assert leg["instance_env"] == "" and leg["smoke_args"] == ""
    assert (
        leg["optional_nps_key"] is True
        and leg["check_secrets"] is False
        and leg["allow_placeholder"] is False
    )


@pytest.mark.parametrize("value", ["", "0", "true", "yes", "11", "on"])
def test_only_exactly_1_adds_the_israeli_leg(value):
    legs = matrix.render({**US_VARIABLES, "IL_ENABLED": value})["include"]
    assert [leg["country"] for leg in legs] == ["US"]


def test_il_enabled_1_adds_the_israeli_leg_after_the_united_states():
    legs = matrix.render({**US_VARIABLES, **IL_VARIABLES})["include"]
    assert [leg["country"] for leg in legs] == ["US", "IL"]
    il = legs[1]
    assert il["service"] == "bv-web-il" and il["runtime_sa"] == "bv-il-runtime"
    assert (il["migrate_job"], il["backup_job"]) == ("bv-il-migrate", "bv-il-backup")
    assert (il["notify_job"], il["remind_job"], il["feeds_job"]) == (
        "bv-il-notify-openings",
        "bv-il-remind-days",
        "bv-il-refresh-feeds",
    )
    assert (il["django_key"], il["db_url"], il["db_url_direct"], il["resend_secret"]) == (
        "bv-il-django-secret-key",
        "bv-il-database-url",
        "bv-il-database-url-direct",
        "bv-il-resend-api-key",
    )
    assert (
        il["image_bucket"] == "bv-images-il-4817" and il["custom_hosts"] == "il.bettervolunteer.org"
    )
    assert il["backup_bucket"] == "bettervolunteer-prod-4817-bv-il-backups"
    assert il["claim_bucket"] == ""
    assert il["instance_env"].split("@") == [
        "BV_COUNTRY=IL",
        "BV_SITE_HOST=il.bettervolunteer.org",
        "BV_WEBAUTHN_RP_ID=bettervolunteer.org",
    ]
    assert il["smoke_args"] == "--host il.bettervolunteer.org --country IL"
    assert (
        il["check_secrets"] is True
        and il["allow_placeholder"] is True
        and il["optional_nps_key"] is False
    )


def test_the_israeli_leg_reads_its_own_variables_and_none_of_the_united_states():
    legs = matrix.render(
        {**US_VARIABLES, **IL_VARIABLES, "IL_EMAIL_ENABLED": "", "IL_NONPROFIT_OPEN": ""}
    )["include"]
    il = legs[1]
    assert il["email_enabled"] == "" and il["nonprofit_open"] == ""  # not the United States' "1"
    assert il["custom_hosts"] != "bettervolunteer.org" and il["image_bucket"] != "bv-images-4817"


def test_no_name_is_shared_between_the_two_countries():
    us, il = matrix.render({**US_VARIABLES, **IL_VARIABLES})["include"]
    for key in (*TODAY, "custom_hosts", "image_bucket", "backup_bucket"):
        if key != "country":
            assert us[key] != il[key], key


def test_require_keeps_only_the_legs_that_have_the_field():
    only_il = matrix.render({"IL_ENABLED": "1", "PROJECT_ID": "p"}, "backup_bucket")["include"]
    assert [leg["country"] for leg in only_il] == [
        "IL"
    ]  # no US bucket variable: the United States leg is not backed up, as before
    assert matrix.render({}, "backup_bucket")["include"] == []
    both = matrix.render({**US_VARIABLES, **IL_VARIABLES}, "backup_bucket")["include"]
    assert [leg["country"] for leg in both] == ["US", "IL"]


def test_without_a_project_the_israeli_backup_bucket_is_empty_not_a_guess():
    assert matrix.render({"IL_ENABLED": "1"})["include"][1]["backup_bucket"] == ""


def read(name):
    return (WORKFLOWS / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["deploy.yml", "daily-jobs.yml", "backup.yml"])
def test_every_workflow_plans_its_countries_with_the_script_and_keeps_the_legs_independent(name):
    text = read(name)
    assert "python3 scripts/country_matrix.py" in text
    assert "matrix: ${{ fromJSON(needs.plan.outputs.matrix) }}" in text
    assert (
        "fail-fast: false" in text
    )  # a failed Israeli leg never stops or rolls back the United States
    assert "IL_ENABLED: ${{ vars.IL_ENABLED }}" in text
    assert "continue-on-error: ${{ matrix" not in text  # a failed leg shows red, never green


HARD_CODED = (
    "bv-runtime",
    "bv-migrate",
    "bv-backup",
    "bv-notify-openings",
    "bv-remind-days",
    "bv-refresh-feeds",
    "bv-database-url",
    "bv-django-secret-key",
    "bv-resend-api-key",
)


@pytest.mark.parametrize("name", ["deploy.yml", "daily-jobs.yml", "backup.yml"])
def test_no_country_specific_name_is_hard_coded_in_a_workflow(name):
    code = "\n".join(line for line in read(name).splitlines() if not line.lstrip().startswith("#"))
    for literal in HARD_CODED:
        assert not re.search(rf"(?<![\w-]){literal}(?![\w-])", code), (name, literal)
    assert "SERVICE: bv-web\n" not in code


def test_the_image_is_built_once_and_every_country_leg_waits_for_it():
    text = read("deploy.yml")
    assert text.count("docker/build-push-action") == 1
    deploy = text.split("\n  deploy:\n", 1)[1]
    assert "needs: [plan, build]" in deploy
    order = [
        deploy.index(step)
        for step in (
            "Find the release that is serving now",
            "Back up the database before migrating",
            "Migrate the database",
            "Deploy the service with no traffic",
            "Smoke test the new revision before it takes traffic",
            "Move all traffic to the new revision",
            "Smoke test the live service",
        )
    ]
    assert order == sorted(
        order
    )  # back up with the serving image, migrate, deploy, smoke, move traffic, smoke


def test_the_backup_workflow_is_skipped_when_no_country_has_a_bucket():
    assert "if: needs.plan.outputs.count != '0'" in read("backup.yml")
