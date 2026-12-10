"""Set the display name in a copy of a Xilinx .bit header."""

import argparse
from datetime import date
from pathlib import Path
import struct


BIT_MAGIC = bytes.fromhex("00090ff00ff00ff00ff0000001")


def label_bitstream(data: bytes, build_date: str) -> bytes:
    if date.fromisoformat(build_date).isoformat() != build_date:
        raise ValueError("expected a build date in yyyy-MM-dd format")
    if not data.startswith(BIT_MAGIC):
        raise ValueError("missing Xilinx .bit header")

    image = bytearray(data)
    pos = len(BIT_MAGIC)
    for tag, label in ((b"a", b"Ecru"), (b"b", None),
                       (b"c", build_date.encode("ascii")), (b"d", b"")):
        if data[pos:pos + 1] != tag or pos + 3 > len(data):
            raise ValueError(f"missing .bit field {tag!r}")
        size = struct.unpack_from(">H", data, pos + 1)[0]
        pos += 3
        end = pos + size
        if not size or end > len(data) or data[end - 1] != 0:
            raise ValueError(f"invalid .bit field {tag!r}")
        if label is not None:
            if tag == b"a":
                suffix = data[pos:end - 1].partition(b";")[2]
                if suffix:
                    label += b";" + suffix
            if len(label) >= size:
                raise ValueError(f"label does not fit .bit field {tag!r}")
            image[pos:end] = label.ljust(size, b"\0")
        pos = end
    if data[pos:pos + 1] != b"e" or pos + 5 > len(data):
        raise ValueError("missing FPGA configuration payload")
    payload_size = struct.unpack_from(">I", data, pos + 1)[0]
    if not payload_size or pos + 5 + payload_size != len(data):
        raise ValueError("invalid FPGA configuration length")
    return bytes(image)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("build_date")
    args = parser.parse_args()
    try:
        image = label_bitstream(args.source.read_bytes(), args.build_date)
    except ValueError as error:
        parser.error(str(error))
    if not args.destination.exists() or args.destination.read_bytes() != image:
        args.destination.write_bytes(image)


if __name__ == "__main__":
    main()
