"""manage.py countrysplit <copy|verify|images|purge|record-backup>: the tooling of the Israeli data split (slice CS3, docs/OPS.md section Country split). Databases and keys come from environment variables NAMED by options (defaults in apps/countrysplit/databases.py and keys.py); nothing prints a connection string, a key, a name or an address, only counts and digests. `copy` never changes the source and never deletes; `purge` refuses without records."""

from django.core.management.base import BaseCommand, CommandError

from apps.countrysplit import (
    config,
    copier,
    databases,
    images,
    plan,
    purge,
    records,
    verify,
)
from apps.countrysplit import (
    keys as keymod,
)

ACTIONS = ("copy", "verify", "images", "purge", "record-backup")


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("action", choices=ACTIONS)
        parser.add_argument(
            "--country", default="", help="the country to move (default: data/countrysplit.json)"
        )
        parser.add_argument(
            "--source-env",
            default=databases.SOURCE_ENV,
            help="NAME of the variable holding the source database address",
        )
        parser.add_argument(
            "--target-env",
            default=databases.TARGET_ENV,
            help="NAME of the variable holding the target database address",
        )
        parser.add_argument(
            "--source-key-env",
            default=keymod.SOURCE_ENV,
            help="NAME of the variable holding the source site's secret key",
        )
        parser.add_argument(
            "--target-key-env",
            default=keymod.TARGET_ENV,
            help="NAME of the variable holding the target site's secret key",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="copy: print per-table counts and write nothing"
        )
        parser.add_argument(
            "--skip-registry",
            action="store_true",
            help="leave the nonprofit register out (load it on the target by its own script)",
        )
        parser.add_argument(
            "--allow-target-extra",
            action="store_true",
            help="verify: the target may hold newer rows (after the cutover)",
        )
        parser.add_argument(
            "--backup-record", default="", help="copy, purge: the backup record file"
        )
        parser.add_argument("--verify-record", default="", help="purge: the verify record file")
        parser.add_argument(
            "--record-out", default="", help="verify, record-backup: where to save the record"
        )
        parser.add_argument(
            "--apply", action="store_true", help="images: copy the objects (the default only lists)"
        )
        parser.add_argument(
            "--check", action="store_true", help="images: compare sizes and checksums only"
        )
        parser.add_argument("--source-bucket", default="")
        parser.add_argument("--target-bucket", default="")
        parser.add_argument(
            "--cutover-date", default="", help="purge: YYYY-MM-DD the redirect switch went on"
        )
        parser.add_argument(
            "--yes-delete-rows",
            action="store_true",
            help="purge: really delete (the default only prints)",
        )
        parser.add_argument(
            "--us", default="", help="record-backup: gs:// address of the United States backup file"
        )
        parser.add_argument(
            "--il", default="", help="record-backup: gs:// address of the Israeli backup file"
        )
        parser.add_argument(
            "--restore-checked",
            action="store_true",
            help="record-backup: restore_check passed on both files",
        )

    def handle(self, *args, **o):
        self.cfg = config.settings()
        self.country = (o["country"] or self.cfg.country).upper()
        getattr(self, "do_" + o["action"].replace("-", "_"))(o)

    def say(self, line=""):
        self.stdout.write(line)

    def prepare(self, o, both=True):
        if both:
            src, tgt = databases.attach_both(o["source_env"], o["target_env"])
        else:
            src, tgt = databases.attach(databases.SOURCE, o["source_env"]), None
            if databases.unapplied(src):
                raise CommandError("the source database has migrations this code has not applied")
        found = plan.specs()
        selection = plan.select(src, self.country, found)
        stuck = [
            k for k in selection.unclassified if found[k].model._base_manager.using(src).exists()
        ]
        if stuck:
            raise CommandError(
                f"no rule places rows of {', '.join(stuck)}: add one in apps/countrysplit/plan.py"
            )
        return (
            src,
            tgt,
            found,
            selection,
            keymod.Keys.read(o["source_key_env"], o["target_key_env"]),
        )

    def do_copy(self, o):
        src, tgt, found, selection, keys = self.prepare(o)
        registry = not o["skip_registry"]
        sealed = copier.sealed_rows(found, selection, src)
        self.say(f"authenticator secrets to re-seal for the new site: {sealed}")
        if sealed and not o["dry_run"]:
            keys.need(o["source_key_env"], o["target_key_env"])
        counts, problems, present = copier.survey(src, tgt, found, selection, keys, registry)
        for line in copier.report(found, selection, counts, src):
            self.say(line)
        if problems:
            raise CommandError("refusing, nothing written:\n" + "\n".join(problems))
        if o["dry_run"]:
            return self.say("dry run: nothing was written to either database")
        if not o["backup_record"]:
            raise CommandError(
                "give --backup-record: a copy starts only after both databases are backed up and checked"
            )
        records.check_backup(o["backup_record"], self.cfg.record_max_age_days)
        written = copier.run(src, tgt, found, selection, keys, present, registry)
        self.say("")
        for label, n in written.items():
            if n:
                self.say(f"written {label} {n}")
        self.say("copy finished: now run verify")

    def do_verify(self, o):
        src, tgt, found, selection, keys = self.prepare(o)
        report = verify.run(
            src, tgt, found, selection, keys, not o["allow_target_extra"], not o["skip_registry"]
        )
        for label, t in report["tables"].items():
            self.say(
                f"{label:34}{t['source']:>9}{t['target']:>9}  {'ok' if t['ok'] else 'DIFFERS'}"
            )
        h = report["hours"]
        self.say(
            f"verified minutes of {h['members']} member(s): source {h['minutes_source']}, target {h['minutes_target']}, members that differ {h['mismatched_members']}"
        )
        self.say(f"members in both countries: {report['dual_members']}")
        for problem in report["problems"]:
            self.say(f"PROBLEM {problem}")
        if o["record_out"]:
            records.write(
                o["record_out"],
                "countrysplit-verify",
                {"report": report, "selection_digest": records.digest_of_report(report)},
            )
            self.say("verify record saved")
        if not report["ok"]:
            raise CommandError("verify failed")
        self.say("verify: all ok")

    def do_images(self, o):
        src, _tgt, found, selection, _keys = self.prepare(o, both=False)
        source = (o["source_bucket"] or self.cfg.source_bucket).rstrip("/")
        target = (o["target_bucket"] or self.cfg.target_bucket).rstrip("/")
        images.refuse_unless_ready(source, target)
        items = images.wanted(src, found, selection)
        missing, todo, there = images.survey(source, target, items)
        self.say(
            f"pictures the moving rows point at: {len(items)}; already in the target bucket: {len(there)}; to copy: {len(todo)}; named by a row but not in the source bucket: {len(missing)}"
        )
        for _pk, name, size in todo:
            self.say(f"copy {name} ({size} bytes)")
        for _pk, name, _size in missing:
            self.say(f"MISSING in source: {name}")
        if o["apply"] and not o["check"]:
            self.say(f"copied {images.copy(source, target, todo)} object(s)")
        if o["apply"] or o["check"]:
            problems = images.check(source, target, [i for i in items if i not in missing])
            for problem in problems:
                self.say(f"PROBLEM {problem}")
            if problems:
                raise CommandError("the pictures do not match")
            self.say("pictures: sizes and checksums match")
        else:
            self.say("list only: add --apply to copy")

    def do_record_backup(self, o):
        if not (o["us"] and o["il"] and o["record_out"]):
            raise CommandError("give --us, --il and --record-out")
        records.make_backup_record(
            o["record_out"],
            {"us": o["us"], "il": o["il"]},
            self.cfg.record_max_age_days,
            o["restore_checked"],
        )
        self.say("backup record saved")

    def do_purge(self, o):
        age = self.cfg.record_max_age_days
        backup = records.check_backup(o["backup_record"], age) if o["backup_record"] else None
        proof = records.check_verify(o["verify_record"], age) if o["verify_record"] else None
        if not (backup and proof):
            raise CommandError(
                "refusing: give --backup-record and --verify-record (fresh, from docs/OPS.md)"
            )
        purge.check_hold(o["cutover_date"], self.cfg.hold_days)
        src, tgt, found, selection, keys = self.prepare(o)
        report = verify.run(src, tgt, found, selection, keys, False, not o["skip_registry"])
        if not report["ok"] or records.digest_of_report(report) != proof["selection_digest"]:
            raise CommandError(
                "refusing: the target no longer matches the verify record: run verify again"
            )
        gone = purge.deletion_set(src, found, selection)
        stuck = purge.blockers(src, found, gone)
        if stuck:
            raise CommandError(
                "refusing: rows that stay point at rows to delete: "
                + ", ".join(f"{k} {n}" for k, n in stuck.items())
            )
        for label, keys_ in gone.items():
            self.say(
                f"{label:34}delete {len(keys_):>8}  keep {selection.count(label) - len(keys_):>8}"
            )
        if not o["yes_delete_rows"]:
            return self.say("nothing deleted: add --yes-delete-rows to delete")
        removed = purge.run(src, found, selection, gone)
        self.say(f"deleted {sum(removed.values())} rows from the source")
