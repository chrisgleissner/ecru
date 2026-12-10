"""Check installer labels against both shipped FPGA image headers."""

from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tempfile
from firmware_bitstream import embedded_labels, label_bitstream, verify


def fields(data):
    pos = 13
    result = []
    for tag in b"abcd":
        assert data[pos] == tag
        size = struct.unpack_from(">H", data, pos + 1)[0]
        pos += 3
        result.append(data[pos:pos + size].split(b"\0", 1)[0])
        pos += size
    return result, pos


root = Path(__file__).resolve().parents[3]
for variant in ("50t", "100t"):
    source = (root / "external" / f"u64e2_{variant}.bit").read_bytes()
    original, payload = fields(source)
    for build_date in ("2026-12-09", "2026-12-10"):
        labeled = label_bitstream(source, build_date)
        metadata, labeled_payload = fields(labeled)
        assert metadata == [b"Ecru;" + original[0].split(b";", 1)[1],
                            original[1], build_date.encode(), b""]
        assert payload == labeled_payload and labeled[payload:] == source[payload:]

# The nightly check of a packed installer: the application name line and every FPGA header.
sources = [(root / "external" / f"u64e2_{v}.bit").read_bytes() for v in ("50t", "100t")]
name = b"Firmware name:      Ecru 2026-12-10\n"
cases = {
    "good": (b"app" + name + b"".join(label_bitstream(s, "2026-12-10") for s in sources), True),
    "unlabelled header": (b"app" + name + label_bitstream(sources[0], "2026-12-10") + sources[1], False),
    "other date": (b"app" + name + b"".join(label_bitstream(s, "2026-12-09") for s in sources), False),
    "no name line": (b"app" + b"".join(label_bitstream(s, "2026-12-10") for s in sources), False),
}
with tempfile.TemporaryDirectory() as tmp:
    for case, (data, ok) in cases.items():
        path = Path(tmp) / "installer"
        path.write_bytes(data)
        try:
            verify(path, "2026-12-10", 2)
            passed = True
        except SystemExit:
            passed = False
        assert passed == ok, case
assert len(embedded_labels(cases["good"][0])) == 2

print("firmware_bitstream_test: OK")
