"""Pack made-up installers as MultiCore core files, and refuse incomplete ones."""

import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

script = Path(__file__).resolve().parents[1] / "ci" / "multicore_cor.py"
sys.path.insert(0, str(script.parent))
from multicore_cor import BIT_MAGIC, CFW_HEADER, core_files, release_version


def bitstream(idcode):
    """A .bit file that only writes its IDCODE and ends the configuration."""
    words = (0xAA995566, 0x30018001, idcode, 0x30008001, 0x0D, 0x20000000)
    payload = b"".join(struct.pack(">I", word) for word in words)
    fields = b"".join(bytes([tag]) + struct.pack(">H", 2) + b"x\0" for tag in b"abcd")
    return BIT_MAGIC + fields + b"e" + struct.pack(">I", len(payload)) + payload


def installer(*bitstreams, app=b"made-up application " * 4096, address=0x30000):
    data = CFW_HEADER.ljust(64, b"\0") + b"".join(bitstreams)
    data = data.ljust((len(data) + 3) & ~3, b"\0")
    return data + struct.pack("<III", address, len(app), address) + app


def records(data):
    assert data[:8] == b"TRXCOR01"
    assert struct.unpack_from("<I", data, 8)[0] == len(data) - 12
    result = {}
    pos = 12
    while pos < len(data):
        kind, size = struct.unpack_from("<II", data, pos)
        result[kind] = data[pos + 8:pos + 8 + size]
        pos += 8 + size
    return result


def rank(version):
    """The order MultiCore gives versions: three numbers, then the build as text."""
    numbers, build = version.split("-")
    return tuple(int(part) for part in numbers.split(".")), build


# Versions rise with every release, including a second build of one day.
tags = ("ecru-20270101", "ecru-20270101-2", "ecru-20270101-9", "ecru-20270102", "ecru-20270110",
        "ecru-20270201", "ecru-20270930", "ecru-20271001", "ecru-20280101")
versions = [release_version(tag) for tag in tags]
assert versions[:2] == ["2027.1.1-1", "2027.1.1-2"]
assert release_version("ecru-20271231") == "2027.12.31-1"
ranks = [rank(version) for version in versions]
assert ranks == sorted(set(ranks))
# The last release in the old format, 2026.1231.1, is older than all of them.
assert ranks[0][0] > (2026, 1231, 1)
for tag in ("vanilla-20261229", "ecru-20261301", "ecru-20261229-1", "ecru-2026122", "ecru-20261229-2x",
            "ecru-20270101-10"):
    try:
        release_version(tag)
    except ValueError:
        continue
    raise AssertionError(tag)

small, large = bitstream(0x0362C093), bitstream(0x13631093)
app = b"made-up application " * 4096
files = core_files("ecru-20261229", installer(small, large, app=app))
assert sorted(files) == ["ecru.cor", "ecru_100T.cor"]
for name, fpga, idcode, bit in (("ecru.cor", "xc7a50t", "0362c093", small),
                                ("ecru_100T.cor", "xc7a100t", "13631093", large)):
    content = records(files[name])
    assert sorted(content) == [1, 3, 5]
    assert content[3] == app and content[5] == bit
    manifest = json.loads(content[1])
    assert (manifest["id"], manifest["version"]) == ("ecru", "2026.12.29-1")
    assert (manifest["fpga"], manifest["idcode"]) == (fpga, idcode)
    assert manifest["app_sha256"] == hashlib.sha256(app).hexdigest()
    assert manifest["bit_sha256"] == hashlib.sha256(bit).hexdigest()

# The command writes both files, or fails and writes nothing.
good = installer(small, large)
cases = {
    "good": (good, True),
    "not an installer": (good[1:], False),
    "no 50T bitstream": (installer(large), False),
    "no 100T bitstream": (installer(small), False),
    "two 50T bitstreams": (installer(small, small, large), False),
    "cut off in a bitstream": (good[:64 + len(small) + 60], False),
    "no application": (installer(small, large, address=0x40000), False),
    "cut off in the application": (good[:-1], False),
}
with tempfile.TemporaryDirectory() as tmp:
    for number, (case, (data, ok)) in enumerate(cases.items()):
        source = Path(tmp) / f"{number}.cfw"
        out = Path(tmp) / str(number)
        source.write_bytes(data)
        out.mkdir()
        run = subprocess.run([sys.executable, "-I", str(script), "ecru-20261229", str(source), str(out)],
                             capture_output=True, text=True)
        assert (run.returncode == 0) == ok, (case, run.stderr)
        assert ok or run.stderr.startswith("multicore_cor: "), (case, run.stderr)
        assert sorted(path.name for path in out.iterdir()) == (["ecru.cor", "ecru_100T.cor"] if ok else []), case

print("multicore_cor_test: OK")
