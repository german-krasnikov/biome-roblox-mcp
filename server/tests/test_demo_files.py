"""Check the generated place through the independent saved-XML verifier."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_demo_generation_and_stale_saved_place_rejected(tmp_path):
    place = tmp_path / "Fixture.rbxlx"
    marker = "demo-generation-test"
    make = [sys.executable, str(ROOT / "scripts" / "make_demo.py"),
            str(place), "--marker", marker]
    subprocess.run(make, check=True, capture_output=True)
    check = [sys.executable, str(ROOT / "scripts" / "check_saved_demo.py"), str(place)]
    assert subprocess.run([*check, marker, "-5"], check=False, capture_output=True).returncode == 0
    stale = subprocess.run([*check, marker, "12.375"], check=False, capture_output=True, text=True)
    assert stale.returncode == 1 and "positions differ" in stale.stderr
    wrong = subprocess.run([*check, "other-place", "-5"], check=False, capture_output=True, text=True)
    assert wrong.returncode == 1 and "marker differs" in wrong.stderr
    duplicate = subprocess.run(make, check=False, capture_output=True, text=True)
    assert duplicate.returncode != 0 and "already exists" in duplicate.stderr
