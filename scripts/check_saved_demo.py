"""Independently verify the identity and coordinates in a saved local Roblox demo."""
from __future__ import annotations

import argparse
import struct
import xml.etree.ElementTree as ET
from base64 import b64decode
from pathlib import Path


def attrs(node: ET.Element) -> dict[str, str]:
    field = node.findtext("./Properties/BinaryString[@name='AttributesSerialize']")
    if not field:
        return {}
    data = b64decode(field)
    offset = 0

    def length():
        nonlocal offset
        size, = struct.unpack_from("<I", data, offset)
        offset += 4
        return size

    def string():
        nonlocal offset
        size = length()
        text = data[offset:offset + size].decode("utf-8")
        offset += size
        return text

    values = {}
    for _ in range(length()):
        key = string()
        if data[offset] != 2:
            raise ValueError(f"Unexpected attribute type for {key}")
        offset += 1
        if key in values:
            raise ValueError(f"Duplicate attribute key {key}")
        values[key] = string()
    if offset != len(data):
        raise ValueError("Unexpected trailing attribute bytes")
    return values


def verify(place: Path, marker: str, expected_x: float) -> None:
    world = ET.parse(place).getroot().find("./Item[@class='Workspace']")
    if world is None or attrs(world).get("BiomeProject") != marker:
        raise ValueError("Wrong saved place: Workspace.BiomeProject marker differs")
    positions = {}
    for part in world.findall(".//Item[@class='Part']"):
        identity = attrs(part).get("BiomeId")
        if identity:
            if identity in positions:
                raise ValueError(f"Duplicate BiomeId {identity}")
            location = part.find("./Properties/CoordinateFrame[@name='CFrame']")
            if location is None:
                raise ValueError(f"Missing CFrame for {identity}")
            positions[identity] = [float(location.findtext(axis)) for axis in "XYZ"]
    if positions != {"target": [expected_x, 2, 0], "control": [5, 2, 0]}:
        raise ValueError(f"Saved positions differ from the expected target/control values: {positions}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("place", type=Path)
    parser.add_argument("marker")
    parser.add_argument("expected_x", type=float)
    options = parser.parse_args()
    try:
        verify(options.place, options.marker, options.expected_x)
    except (OSError, ValueError, ET.ParseError, struct.error) as error:
        parser.exit(1, f"{error}\n")
    print("BIOME_DEMO_FILE_OK")


if __name__ == "__main__":
    main()
