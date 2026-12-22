import pytest
from unittest.mock import MagicMock, patch
import concurrent.futures
from generation.gemini_cad_engine import _parallel_scripts, _staged_synthesis, prepare_design_context


def test_parallel_scripts_early_exit_on_clean_candidate():
    # Setup mock call_gemini_text
    calls = []

    def mock_call(tx, api_key, temperature, candidate_idx=0, **kwargs):
        calls.append(candidate_idx)
        return (f"LEVEL 0\nROWS 45.0:\n  COLS 25.0: BED | BATH", "mock-model")

    eval_count = 0

    def mock_eval(ans_tuple, idx):
        nonlocal eval_count
        eval_count += 1
        if idx == 0:
            # Candidate 1 passes hard gates (0 errors, 0 unmet, 0 quality)
            return {"errors": 0, "unmet": 0, "quality": 0, "script": ans_tuple[0]}
        else:
            return {"errors": 3, "unmet": 1, "quality": 1, "script": ans_tuple[0]}

    with patch("generation.gemini_cad_engine.call_gemini_text", side_effect=mock_call):
        results = _parallel_scripts(
            ["prompt1", "prompt2", "prompt3"],
            api_key="mock_key",
            temps=[0.5, 0.65, 0.8],
            early_eval_fn=mock_eval,
        )

        assert len(results) == 1
        assert results[0]["errors"] == 0
        assert results[0]["unmet"] == 0
        assert results[0]["quality"] == 0
        # Assert evaluation stopped early
        assert eval_count == 1


def test_staged_synthesis_skips_repair_rounds_when_candidate_passes():
    ctx = prepare_design_context(
        prompt="Design a 5 Marla house 25x45 with 3 bedrooms and 3 bathrooms",
        plot_width=25.0,
        plot_length=45.0,
        floors=2,
        bedrooms=3,
        bathrooms=3,
        style="Modern Contemporary",
        api_key=None,
    )

    clean_script_l0 = (
        "PLOT 25 x 45\n"
        "SETBACKS front 5 rear 5\n"
        "LEVEL 0\n"
        "ROWS 10.0:\n"
        "  COLS 15.0, 10.0: PORCH, LAWN\n"
        "ROWS 15.0:\n"
        "  COLS 15.0, 10.0: LOUNGE, STAIR\n"
        "ROWS 15.0:\n"
        "  COLS 15.0, 10.0: BEDROOM | BATH, KITCHEN\n"
    )

    clean_script_l1 = (
        "PLOT 25 x 45\n"
        "SETBACKS front 5 rear 5\n"
        "LEVEL 1\n"
        "ROWS 10.0:\n"
        "  COLS 15.0, 10.0: BALCONY, TERRACE\n"
        "ROWS 15.0:\n"
        "  COLS 15.0, 10.0: UPPER_LOUNGE, STAIR\n"
        "ROWS 15.0:\n"
        "  COLS 15.0, 10.0: BEDROOM_2 | BATH_2, BEDROOM_3 | BATH_3\n"
    )

    call_count = 0

    def mock_call(tx, api_key, temperature, candidate_idx=0, **kwargs):
        nonlocal call_count
        call_count += 1
        floor = kwargs.get("floor", 0)
        s = clean_script_l0 if floor == 0 else clean_script_l1
        return (s, "mock-model")

    def mock_eval_script(script, ctx, rnd, source, model, **kwargs):
        # Return clean candidate passing hard gates
        return {
            "errors": 0,
            "unmet": 0,
            "quality": 0,
            "warnings": 0,
            "major_notes": [],
            "notes": [],
            "problems": [],
            "requirements": {},
            "script": script,
            "model": model,
            "round": rnd,
            "geo": {
                "floors": [{
                    "level": kwargs.get("req_level", 0),
                    "rooms": [
                        {"id": "stair_1", "name": "STAIR", "category": "stair", "x_ft": 15, "y_ft": 10, "w_ft": 10, "l_ft": 15},
                        {"id": "bed_1", "name": "BEDROOM", "category": "bedroom", "x_ft": 0, "y_ft": 25, "w_ft": 15, "l_ft": 15},
                        {"id": "bath_1", "name": "BATH", "category": "bath", "x_ft": 15, "y_ft": 25, "w_ft": 10, "l_ft": 15},
                    ],
                    "doors": [{"room_id": "bath_1", "from_id": "bed_1"}],
                }],
                "validation": {"errors": [], "warnings": [], "auto_fixes": []},
            },
        }

    with patch("generation.gemini_cad_engine.call_gemini_text", side_effect=mock_call), \
         patch("generation.gemini_cad_engine.propose_concepts", return_value=[{"name": "Concept A"}]), \
         patch("generation.gemini_cad_engine._evaluate_script", side_effect=mock_eval_script):

        final, attempts = _staged_synthesis(ctx, api_key="mock_key", style_label="Modern Contemporary")

        assert final is not None
        # Both floors passed on candidate 1 round 1, so no repair rounds were run
        assert len(attempts) == 2  # exactly 1 attempt for L0, 1 attempt for L1
