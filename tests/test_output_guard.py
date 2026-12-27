"""Test to ensure that tests and test runners NEVER write or delete files under output/.

All test outputs must be written strictly to pytest tmp_path or tempfile.
Existing saved projects in output/ must remain immutable and protected.
"""
import os
import re

import pytest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_no_destructive_output_calls_in_tests():
    """Verify that test files do not contain rmtree, remove, unlink, or write calls targeting output/."""
    tests_dir = PROJECT_ROOT / "tests"
    destructive_patterns = [
        re.compile(r"shutil\.rmtree\s*\(\s*.*output"),
        re.compile(r"os\.remove\s*\(\s*.*output"),
        re.compile(r"os\.unlink\s*\(\s*.*output"),
        re.compile(r"\.unlink\s*\(\s*\)"),
    ]

    violations = []
    for test_file in tests_dir.glob("*.py"):
        if test_file.name == "test_output_guard.py":
            continue
        content = test_file.read_text(encoding="utf-8")
        for line_no, line in enumerate(content.splitlines(), start=1):
            line_str = line.strip()
            if line_str.startswith("#"):
                continue
            # Check for rmtree/remove targeting output
            if any(p.search(line) for p in destructive_patterns):
                if "output" in line or "PROJECT_ROOT" in line:
                    violations.append(f"{test_file.name}:{line_no}: {line_str}")

            # Also check for writing directly to output/
            if re.search(r'open\s*\(\s*["\']output/', line) and any(m in line for m in ['"w"', "'w'", '"a"', "'a'"]):
                violations.append(f"{test_file.name}:{line_no}: {line_str}")

    assert not violations, f"Found destructive or write calls targeting output/ in test suite: {violations}"


def test_output_directory_structure_and_safety():
    """Verify output directory exists and critical project assets are intact."""
    output_dir = PROJECT_ROOT / "output"
    assert output_dir.exists(), "output/ directory must exist"
    
    saved_projects = output_dir / "saved_projects.json"
    if not saved_projects.exists():
        pytest.skip("a fresh copy of the repository has no saved designs")
    assert saved_projects.exists(), "output/saved_projects.json must exist"
    assert saved_projects.stat().st_size > 0, "output/saved_projects.json must not be empty"

    web_generated = output_dir / "web_generated"
    assert web_generated.exists(), "output/web_generated/ directory must exist"
