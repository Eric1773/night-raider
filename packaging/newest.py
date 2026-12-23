"""Tells the apps that there is a new version: python3 packaging/newest.py COMMIT "What is new in it." > newest.json
Only once that commit is online. An app that finds the file takes the code of that commit and compares its checksum."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from cocfarm import VERSION, update  # noqa: E402

commit, says = sys.argv[1:]
print(json.dumps({"version": VERSION, "commit": commit, "checksum": update.checksum(HERE / "cocfarm"), "libraries": update.LIBRARIES,
                  "says": says}, indent=2))
