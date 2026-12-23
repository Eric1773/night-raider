#!/bin/bash
# Builds the Windows installer on Linux. Needs: nsis, gcc-mingw-w64-x86-64, curl, unzip, pip.
# Usage: packaging/build.sh WORK_DIR OUTPUT.exe [SMALL_OUTPUT.exe]
# The small installer has about 5 MB and downloads the libraries, about 115 MB, while it installs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); work=$(realpath -m "$1"); out=$(realpath -m "$2"); small=${3:+$(realpath -m "$3")}; py=3.13.17
version=$(sed -n 's/^VERSION = "\([0-9.]*\)".*/\1/p' "$here/../cocfarm/__init__.py")
name=$(sed -n 's/^NAME = "\([^"]*\)".*/\1/p' "$here/../cocfarm/__init__.py")
nsis() { makensis -V2 -DVERSION="$version" -DNAME="$name" -DFILE="${name// /}" -DSRC="$dist" "$@" "$here/installer.nsi"; }
mkdir -p "$work/wheels"
[ -f "$work/python.nupkg" ] || curl -fsS -o "$work/python.nupkg" https://api.nuget.org/v3-flatcontainer/python/$py/python.$py.nupkg
[ -n "$(ls "$work/wheels")" ] || python3 -m pip download -q --only-binary=:all: --platform win_amd64 --python-version 3.13 \
  --implementation cp --abi cp313 --abi abi3 --abi none -d "$work/wheels" -r "$here/../requirements.txt"
dist="$work/dist"; rm -rf "$dist" "$work/py"; mkdir -p "$dist/app" "$work/py"
unzip -q "$work/python.nupkg" 'tools/*' -d "$work/py"
cp -r "$work/py/tools/Lib" "$work/py/tools/DLLs" "$dist/"
cp "$work"/py/tools/{python313,python3,vcruntime140,vcruntime140_1}.dll "$dist/"
for wheel in "$work"/wheels/*.whl; do unzip -qo "$wheel" -d "$dist/app"; done
cp "$work/py/tools/python.exe" "$dist/"
cp "$work/py/tools/LICENSE.txt" "$dist/LICENSE-Python.txt"; cp "$here/../LICENSE" "$dist/LICENSE.txt"
cp "$dist"/app/PySide6/msvcp140*.dll "$dist/"
rm -rf "$dist"/Lib/{test,idlelib,tkinter,turtledemo,ensurepip,lib2to3,venv,site-packages,pydoc_data}
rm -f "$dist"/DLLs/{tcl*,tk*,_tkinter*,_test*} "$dist"/app/cv2/opencv_videoio_ffmpeg*
# The app has no database. Its reports are sent by Windows, which also downloads for the small installer
rm -rf "$dist"/Lib/sqlite3
rm -f "$dist"/DLLs/{sqlite3,_sqlite3,libcrypto,libssl,_ssl,_hashlib}* "$dist"/DLLs/python.cat
rm -rf "$dist"/app/bin "$dist"/app/*.data
# Of Qt only the parts a widgets window uses
(cd "$dist/app/PySide6" && find . -type f ! -name '__init__.py' ! -name '_config.py' ! -name '_git_pyside_version.py' \
  ! -name 'QtCore.pyd' ! -name 'QtGui.pyd' ! -name 'QtWidgets.pyd' ! -name 'QtSvg.pyd' ! -name 'Qt6Core.dll' ! -name 'Qt6Gui.dll' \
  ! -name 'Qt6Widgets.dll' ! -name 'Qt6Svg.dll' ! -name 'pyside6*.dll' ! -name 'msvcp140*.dll' ! -name 'vcruntime140*.dll' \
  ! -name 'qwindows.dll' ! -name 'qsvg.dll' ! -name 'qico.dll' ! -path './support/*' -delete
 rm -f pyside6qml*.dll; find . -type d -empty -delete)
cp -r "$here/../cocfarm" "$dist/app/"
find "$dist" -name __pycache__ -prune -exec rm -rf {} +
printf 'Lib\r\nDLLs\r\napp\r\n' > "$dist/python313._pth"
printf '#ifdef RC_INVOKED\n#define NAME "%s"\n#else\n#define NAME L"%s"\n#endif\n#define FOLDER L"%s"\n#define VERSION "%s"\n#define NUMBERS %s,0\n' \
  "$name" "$name" "${name// /}" "$version" "${version//./,}" > "$work/name.h"
x86_64-w64-mingw32-windres -I "$here/../cocfarm" -I "$work" "$here/launcher.rc" -o "$work/launcher.o"
x86_64-w64-mingw32-gcc -O2 -municode -mwindows -static -I "$work" "$here/launcher.c" "$work/launcher.o" -o "$dist/$name.exe"
nsis -DOUT="$out"
if [ -n "$small" ]; then
  rm -rf "$work/parts"; mkdir "$work/parts"
  python3 "$here/parts.py" "$work" "$work/parts/parts.json"
  cp "$here/fetch.py" "$work/parts/"
  nsis -DPARTS="$work/parts" -DOUT="$small"
  [ "$(stat -c %s "$small")" -le 5242880 ] || echo "The small installer has more than 5 MiB: Cloudflare Drop does not take it."
fi
