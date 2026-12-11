"""Package a submission directory as <dir>.zip with agent.yaml at the archive root and check the competition limits.

Usage: .venv-harness/bin/python make_submission_zip.py submissions/<version>
"""
import sys
import zipfile
from pathlib import Path

from swegemma.config import ALLOWED_SUBMISSION_EXTENSIONS, MAX_SUBMISSION_SIZE_BYTES

src = Path(sys.argv[1]).resolve()
out = src.with_suffix(".zip")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(src.rglob("*")):
        if f.is_file():
            zf.write(f, f.relative_to(src).as_posix())

with zipfile.ZipFile(out) as zf:
    infos = [i for i in zf.infolist() if not i.is_dir()]
    names = [i.filename for i in infos]
    assert "agent.yaml" in names, "agent.yaml must be at the root of the archive"
    total = sum(i.file_size for i in infos)
    assert total <= MAX_SUBMISSION_SIZE_BYTES, f"over the size limit: {total}"
    bad = [n for n in names if Path(n).suffix.lower() not in ALLOWED_SUBMISSION_EXTENSIONS]
    assert not bad, f"disallowed extensions: {bad}"
print(f"{out} ok: {len(names)} files, {total} bytes unpacked, {out.stat().st_size} bytes zipped")
