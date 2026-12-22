import os
import sqlite3
import pytest
from generation.timing_instrument import (
    activate_timing,
    is_timing_enabled,
    time_stage,
    get_metrics,
    reset_metrics,
    _ORIGINAL_SQLITE_CONNECT,
    _ORIGINAL_PLACER_OK,
)
import generation.plan_geometry_engine as pge


def test_timing_disabled_by_default_and_unpatched():
    # Ensure timing is deactivated
    activate_timing(False)
    assert not is_timing_enabled()

    # sqlite3.connect must not be a hooked wrapper
    # Specifically, it shouldn't contain hooked_sqlite_connect in its name or repr
    assert "hooked_sqlite_connect" not in getattr(sqlite3.connect, "__name__", "")
    assert "hooked_placer_ok" not in getattr(pge._Placer._ok, "__name__", "")


def test_timing_activation_and_deactivation():
    # Activate
    activate_timing(True, project_id="test_proj")
    assert is_timing_enabled()
    assert getattr(sqlite3.connect, "__name__", "") == "hooked_sqlite_connect"
    assert getattr(pge._Placer._ok, "__name__", "") == "hooked_placer_ok"

    # Deactivate
    activate_timing(False)
    assert not is_timing_enabled()
    assert getattr(sqlite3.connect, "__name__", "") != "hooked_sqlite_connect"
    assert getattr(pge._Placer._ok, "__name__", "") != "hooked_placer_ok"
