"""Old validator for the memory-based rows (moved to synthetic_unverified). Runs the clause validator instead."""
import runpy,pathlib
runpy.run_path(str(pathlib.Path(__file__).with_name("validate_d2_clauses.py")),run_name="__main__")
