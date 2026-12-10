"""Check installer labels against both shipped FPGA image headers."""

from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from firmware_bitstream import label_bitstream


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

print("firmware_bitstream_test: OK")
