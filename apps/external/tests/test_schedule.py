"""Scheduling the calendar feed refresh as a daily Cloud Run job (R1b; docs/OPS.md, Daily jobs)."""


def test_the_command_exits_cleanly_and_says_it_is_off_twice(serve, owner, org, capsys):
    from django.core.management import call_command

    for _ in range(2):
        call_command("refresh_external_feeds")
    assert capsys.readouterr().out.count("external feeds are off") == 2
    assert serve["asked"] == []


def test_a_second_run_the_same_day_asks_no_host_again(on, serve, owner, org, capsys):
    from django.core.management import call_command

    from apps.external import services

    services.save(owner, org, "https://calendar.example.org/feed.ics")
    asked = len(serve["asked"])
    call_command("refresh_external_feeds")
    call_command("refresh_external_feeds")
    assert len(serve["asked"]) == asked


def test_the_third_daily_job_is_created_and_run_by_the_workflows():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3] / ".github" / "workflows"
    deploy = (root / "deploy.yml").read_text()
    daily = (root / "daily-jobs.yml").read_text()
    # Since CS2 the job's name comes from the country matrix (scripts/country_matrix.py): bv-refresh-feeds for the United States, bv-il-refresh-feeds for Israel.
    assert '"${FEEDS_JOB}:refresh_external_feeds"' in deploy
    assert 'gcloud run jobs update "$FEEDS_JOB"' in daily
    assert 'gcloud run jobs execute "$FEEDS_JOB"' in daily
    assert (
        "feeds_job: ${{ matrix.feeds_job }}" not in daily
        and "FEEDS_JOB: ${{ matrix.feeds_job }}" in daily
    )
    matrix = (root.parent.parent / "scripts" / "country_matrix.py").read_text()
    assert '"%s-refresh-feeds" % prefix' in matrix
