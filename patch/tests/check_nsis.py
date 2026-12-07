#!/usr/bin/env python3
"""Verify a compiled fixture.nsi with a full 7z/7zz binary; never run the EXE."""

import argparse
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("installer", type=Path)
    args = parser.parse_args()
    binary = str(args.binary.resolve())
    installer = str(args.installer.resolve())
    listing = subprocess.check_output([binary, "l", "-slt", installer], text=True)
    assert "Type = Nsis" in listing, "Fixture was not recognized as NSIS"
    assert "Path = [NSIS].nsi" in listing, "NSIS decompilation is not enabled"
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run([binary, "e", "-y", "-spd", "-o" + temp, installer,
                        "[NSIS].nsi", "payload.txt"], check=True)
        script = (Path(temp) / "[NSIS].nsi").read_bytes()
        # Decompilation is not the original source, but must contain script commands.
        assert b"Section" in script and b"SetOutPath" in script, "Invalid decompiled script"
        assert (Path(temp) / "payload.txt").read_bytes() == (
            Path(__file__).parent / "payload.txt").read_bytes(), "Payload mismatch"
    print("PASS: [NSIS].nsi and payload extracted from " + installer)


if __name__ == "__main__":
    main()
