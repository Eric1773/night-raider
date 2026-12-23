import hashlib
import os
import pickle
from pathlib import Path

import pytest

from cocfarm import phone
from cocfarm.screen import Reader

from .fake_service import Service


class CachedReader(Reader):
    """The real OCR, but a picture it has already read is not read again: only the test's speed changes. With
    OCR_CACHE set to a folder, it also remembers them between runs."""

    def __init__(self):
        super().__init__()
        self.seen, self.folder = {}, os.environ.get("OCR_CACHE")

    def words(self, image):
        key = hashlib.sha1(image.tobytes()).hexdigest()
        file = self.folder and Path(self.folder, key)
        if key not in self.seen:
            self.seen[key] = pickle.loads(file.read_bytes()) if file and file.exists() else super().words(image)
            if file:                                    # tests can run side by side: never leave half a file
                half = file.with_suffix(f".{os.getpid()}")
                half.write_bytes(pickle.dumps(self.seen[key]))
                half.replace(file)
        return self.seen[key]


@pytest.fixture(scope="session")
def reader():
    return CachedReader()


@pytest.fixture
def service(monkeypatch):
    """What the player writes on their phone and what the app answers goes through this one, and not to ntfy.sh."""
    made = Service()
    monkeypatch.setattr(phone, "SERVER", made.address)
    yield made
    made.drop()
    made.shutdown()
