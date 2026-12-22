pyver=$(python3 -c 'import sys;print("%d.%d"%sys.version_info[:2])')
P=$(python3 -c 'import sys;print(sys.base_prefix)')
lib="$P/lib/python$pyver"
fw="$app/Contents/Frameworks"
mkdir -p "$fw"
cp "$P/Python" "$fw/libpython$pyver.dylib"
chmod u+w "$fw/libpython$pyver.dylib"
install_name_tool -id @executable_path/../Frameworks/libpython$pyver.dylib "$fw/libpython$pyver.dylib"
codesign --force --sign - "$fw/libpython$pyver.dylib"
for f in "$lib"/lib-dynload/*.so; do
 case "$(basename "$f")" in _decimal.*|_hashlib.*|_lzma.*|_remote_debugging.*|_sqlite3.*|_ssl.*|_zstd.*) continue;; esac
 cp "$f" "$fw/"
done
cp "$lib/LICENSE.txt" "$root/Python-LICENSE.txt"
python3 - "$lib" "$root/stdlib.zip" <<'PY'
from pathlib import Path
import sys,zipfile
base=Path(sys.argv[1])
with zipfile.ZipFile(sys.argv[2],"w") as z:
 for path in base.rglob('*.py'):
  r=path.relative_to(base)
  if r.parts[0] in ('site-packages','test','idlelib','tkinter','turtledemo','ensurepip') or path.is_symlink():continue
  z.write(path,r)
PY
clang -arch arm64 -fobjc-arc -framework Foundation -Wall -Werror -O2 -I"$P/include/python$pyver" bundle.m "$fw/libpython$pyver.dylib" -o "$app/Contents/MacOS/ExtractionHD"
