"""Writes parts.json for the small installer: where on the Python package server each library file of the app is.

    python3 parts.py WORK_DIR OUTPUT.json        after build.sh has filled WORK_DIR

A package is a zip file. For each file that build.sh kept, this notes the place of its bytes in the package and its
SHA-256, so that fetch.py needs to download only these bytes and can check them."""
import hashlib
import json
import pathlib
import sys
import urllib.request
import zipfile

work, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
app = work / 'dist' / 'app'
needed = {str(f.relative_to(app)) for f in app.rglob('*') if f.is_file()}
needed = {name for name in needed if not name.startswith('cocfarm/')}         # the bot itself is in the installer
packages = []
for wheel in sorted((work / 'wheels').glob('*.whl'), key=lambda f: f.stat().st_size):
    data = wheel.read_bytes()
    name, version = wheel.name.split('-')[:2]
    with urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{version}/json', timeout=60) as reply:
        [there] = [u for u in json.load(reply)['urls'] if u['filename'] == wheel.name]
    assert there['digests']['sha256'] == hashlib.sha256(data).hexdigest(), wheel.name
    files = []
    for info in zipfile.ZipFile(wheel).infolist():
        if info.filename not in needed:
            continue
        kept = (app / info.filename).read_bytes()
        at = info.header_offset
        start = at + 30 + int.from_bytes(data[at + 26:at + 28], 'little') + int.from_bytes(data[at + 28:at + 30], 'little')
        assert info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
        assert zipfile.ZipFile(wheel).read(info) == kept, info.filename
        files.append([info.filename, start, info.compress_size, info.compress_type, len(kept), hashlib.sha256(kept).hexdigest()])
        needed.remove(info.filename)
    packages.append({'name': f'{name} {version}', 'url': there['url'], 'files': sorted(files, key=lambda f: f[1])})
assert not needed, f'in no package: {sorted(needed)[:5]}'
out.write_text(json.dumps({'packages': packages}, separators=(',', ':')))
print(sum(len(p['files']) for p in packages), 'files,', sum(f[2] for p in packages for f in p['files']) // 1_000_000, 'MB')
