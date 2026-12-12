#!/usr/bin/env python3
"""Re-align resources.arsc in an APK so targetSdk 30+ can install it.

Android requires resources.arsc to be stored uncompressed and to start on a
4-byte boundary. apktool stores it uncompressed but does not pad the local file
header, so installs of targetSdk 30+ APKs fail with:

    Targeting R+ (version 30 and above) requires the resources.arsc of
    installed APKs to be stored uncompressed and aligned on a 4-byte boundary

This helper rewrites the ZIP, drops META-INF signatures (it is meant to run
before signing), stores resources.arsc, and inserts an alignment extra field.
Sign the result afterwards with apksigner or uber-apk-signer.

Usage:
    python3 tools/align_apk.py input.apk output.apk
"""

import struct
import sys
import zipfile

ARSC = "resources.arsc"
ALIGNMENT = 4
EXTRA_ID = 0xD935


def align(src: str, dst: str) -> None:
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(
        dst, "w", allowZip64=False
    ) as zout:
        for info in zin.infolist():
            # Signatures cover the old byte layout; they are added back later.
            if info.filename.startswith("META-INF/"):
                continue

            data = zin.read(info.filename)
            name = info.filename.encode("utf-8")

            if info.filename == ARSC:
                info.compress_type = zipfile.ZIP_STORED
                # Local header: 30 bytes, then the file name, then the extra
                # field. Padding is a 4-byte header plus `pad` zero bytes.
                base = zout.fp.tell() + 30 + len(name)
                for pad in range(ALIGNMENT):
                    total = 4 + pad
                    if (base + total) % ALIGNMENT == 0:
                        info.extra = struct.pack("<HH", EXTRA_ID, pad) + b"\x00" * pad
                        break
            else:
                info.extra = b""

            zout.writestr(info, data)

    # Report the result.
    with zipfile.ZipFile(dst) as z:
        info = z.getinfo(ARSC)
        with open(dst, "rb") as f:
            f.seek(info.header_offset)
            header = f.read(30)
            name_len, extra_len = struct.unpack("<HH", header[26:30])
            data_offset = info.header_offset + 30 + name_len + extra_len

        print(
            "resources.arsc: stored=%s data_offset=%d aligned=%s"
            % (info.compress_type == zipfile.ZIP_STORED, data_offset, data_offset % ALIGNMENT == 0)
        )
        print("entries:", len(z.infolist()))


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    align(sys.argv[1], sys.argv[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
