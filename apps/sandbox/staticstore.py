"""Static files of the online test website (SB1b): production's hashed and compressed storage, except that a sandbox file missing from the image's manifest (collected under prod.py, without apps.sandbox) is named plainly instead of failing every page."""

from whitenoise.storage import CompressedManifestStaticFilesStorage

PREFIX = "sandbox/"


class SandboxStaticStorage(CompressedManifestStaticFilesStorage):
    def stored_name(self, name):
        if (
            name.startswith(PREFIX)
            and self.hashed_files.get(self.hash_key(self.clean_name(name))) is None
        ):
            return name
        return super().stored_name(name)
