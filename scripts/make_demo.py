#!/usr/bin/env python3
"""Generate a fresh local Roblox place. No Roblox account or upload is used."""
import argparse
import struct
import uuid
import xml.etree.ElementTree as ET
from base64 import b64encode
from itertools import count
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COIN_SCRIPT = """
local Players = game:GetService("Players")
local world = game:GetService("Workspace")
local coin = world:WaitForChild("Coin")
local score = world:WaitForChild("Score")
coin.Touched:Connect(function(hit)
    local character = hit:FindFirstAncestorOfClass("Model")
    if score.Value == 0 and character and Players:GetPlayerFromCharacter(character) then
        score.Value = 1
        coin.CanTouch = false
        coin.Transparency = 1
        print("BIOME_DEMO_COIN=1")
    end
end)
""".strip()


def binary_string(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return struct.pack("<I", len(encoded)) + encoded


def attributes(values: dict[str, str]) -> str:
    fields = b"".join(binary_string(key) + b"\x02" + binary_string(val)
                      for key, val in sorted(values.items()))
    return b64encode(struct.pack("<I", len(values)) + fields).decode("ascii")


def generate(path: Path, marker: str) -> None:
    root = ET.Element("roblox", version="4")
    serial = count(1)

    def set_property(props, tag, name, value):
        ET.SubElement(props, tag, name=name).text = str(value)

    def item(parent, classname, name, tags=None):
        inst = ET.SubElement(parent, "Item", {"class": classname, "referent": f"RBX{next(serial)}"})
        props = ET.SubElement(inst, "Properties")
        set_property(props, "string", "Name", name)
        if tags:
            set_property(props, "BinaryString", "AttributesSerialize", attributes(tags))
        return inst, props

    def vector(props, tag, name, xyz):
        el = ET.SubElement(props, tag, name=name)
        for key, value in zip("XYZ", xyz, strict=True):
            ET.SubElement(el, key).text = str(value)
        return el

    workspace, _ = item(root, "Workspace", "Workspace", {"BiomeProject": marker})

    def part(name, position, size, *, kind="Part", target_id=None, color=None):
        _, props = item(workspace, kind, name, {"BiomeId": target_id} if target_id else None)
        set_property(props, "bool", "Anchored", "true")
        cframe = vector(props, "CoordinateFrame", "CFrame", position)
        for i in range(3):
            for j in range(3):
                ET.SubElement(cframe, f"R{i}{j}").text = str(int(i == j))
        vector(props, "Vector3", "size", size)
        if color is not None:
            set_property(props, "Color3uint8", "Color3uint8", 0xFF000000 | color)
        if name == "Coin":
            set_property(props, "bool", "CanCollide", "false")
            set_property(props, "bool", "CanTouch", "true")
            set_property(props, "token", "Shape", 2)  # Cylinder
            set_property(props, "token", "Material", 288)  # Neon

    part("Baseplate", (0, -0.5, 0), (80, 1, 80), color=0x46556F)
    part("SpawnLocation", (0, 0.25, 10), (6, 0.5, 6), kind="SpawnLocation", color=0xE2E8F0)
    part("Mover", (-5, 2, 0), (3, 4, 3), target_id="target", color=0x49C4FF)
    part("Mover", (5, 2, 0), (3, 4, 3), target_id="control", color=0x9F7AEA)
    part("Coin", (0, 2.5, -8), (0.4, 3, 3), color=0xFFCE55)
    _, score = item(workspace, "IntValue", "Score")
    set_property(score, "int64", "Value", 0)
    scripts, _ = item(root, "ServerScriptService", "ServerScriptService")
    _, coin_script = item(scripts, "Script", "CollectBiomeCoin")
    set_property(coin_script, "ProtectedString", "Source", COIN_SCRIPT)
    ET.indent(root, space="  ")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file:
        ET.ElementTree(root).write(file, encoding="utf-8", xml_declaration=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("place", type=Path, nargs="?", default=ROOT / "test-project" / "BiomeDemo.rbxlx")
    parser.add_argument("--marker", help="Unique Workspace.BiomeProject marker; default is randomly generated")
    args = parser.parse_args()
    marker = args.marker or f"biome-demo-{uuid.uuid4().hex}"
    try:
        generate(args.place, marker)
    except FileExistsError:
        parser.error(f"{args.place} already exists. Choose a new place to preserve it.")
    print(args.place.resolve())
    print(f"BIOME_ROBLOX_PROJECT_MARKER={marker}")


if __name__ == "__main__":
    main()
