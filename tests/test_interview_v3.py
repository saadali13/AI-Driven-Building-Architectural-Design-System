from generation.brief_interview import (
    QUESTION_BANK,
    conduct_architect_interview,
)


def test_required_questions_come_first_in_order():
    r1 = conduct_architect_interview(prompt="", history=[], llm_call_fn=None)
    assert r1["topic"] == "plot_size"
    assert r1["progress"]["current"] == 1
    assert r1["progress"]["total"] == 6

    r2 = conduct_architect_interview(prompt="", history=r1["history"], message="5 marla 25x45", llm_call_fn=None)
    assert r2["topic"] == "location"

    r3 = conduct_architect_interview(prompt="", history=r2["history"], message="LDA Lahore", llm_call_fn=None)
    assert r3["topic"] == "storeys"

    r4 = conduct_architect_interview(prompt="", history=r3["history"], message="2 storeys", llm_call_fn=None)
    assert r4["topic"] == "rooms"


def test_already_given_items_are_never_asked():
    r = conduct_architect_interview(
        prompt="10 marla DHA Lahore 2 storey 4 bedrooms",
        history=[],
        llm_call_fn=None,
    )
    assert r["topic"] not in ("plot_size", "location", "storeys", "rooms")
    assert r["topic"] == "parking_and_outdoor"


def test_skip_stores_labelled_default():
    r = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore 2 storey 3 bedrooms",
        skipped=["parking_and_outdoor", "style"],
        llm_call_fn=None,
    )
    assert r["interview_complete"] is True
    default_ids = {d["id"] for d in r["assumed_defaults"]}
    assert "parking_and_outdoor" in default_ids
    assert "style" in default_ids
    assert "usual" in r["architect_reply"].lower()


def test_invalid_answer_rejected_once_then_defaulted():
    # Start asking storeys
    r0 = conduct_architect_interview(prompt="5 marla 25x45 LDA Lahore", history=[], llm_call_fn=None)
    assert r0["topic"] == "storeys"

    # First invalid try: polite error, same topic
    r1 = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore",
        history=r0["history"],
        message="100 storeys",
        llm_call_fn=None,
    )
    assert r1["validation_error"] is not None
    assert "1 to 4" in r1["validation_error"]
    assert r1["topic"] == "storeys"
    assert r1["interview_complete"] is False

    # Second invalid try: advances using labelled default
    r2 = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore",
        history=r1["history"],
        message="100 storeys",
        llm_call_fn=None,
    )
    assert r2["topic"] != "storeys"
    assert any(d["id"] == "storeys" for d in r2["assumed_defaults"])


def test_negative_bedrooms_rejected_not_flipped_positive():
    r0 = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore 2 storeys",
        history=[],
        llm_call_fn=None,
    )
    assert r0["topic"] == "rooms"
    r1 = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore 2 storeys",
        history=r0["history"],
        message="-5 bedrooms",
        llm_call_fn=None,
    )
    assert r1["validation_error"] is not None
    assert "negative" in r1["validation_error"].lower()
    assert r1["parsed"]["bedrooms"] == 0


def test_make_me_a_car_does_not_pollute_prompt():
    r = conduct_architect_interview(prompt="", history=[], message="make me a car", llm_call_fn=None)
    assert r["topic"] == "plot_size"
    assert r["validation_error"] is not None
    assert "car porch" not in r["compiled_brief"].lower()
    assert r["ready"] is False


def test_optional_rounds_capped_at_5_per_round_and_2_rounds():
    r1 = conduct_architect_interview(
        prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern",
        round_num=1,
        llm_call_fn=None,
    )
    r2 = conduct_architect_interview(
        prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern",
        round_num=2,
        llm_call_fn=None,
    )
    r3 = conduct_architect_interview(
        prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern",
        round_num=3,
        llm_call_fn=None,
    )
    assert len(r1["optional_questions"]) <= 5
    assert len(r2["optional_questions"]) <= 5
    assert r3["optional_questions"] == []
    ids1 = {q["id"] for q in r1["optional_questions"]}
    ids2 = {q["id"] for q in r2["optional_questions"]}
    assert ids1.isdisjoint(ids2)


def test_deterministic_same_answers_twice():
    kwargs = dict(
        prompt="7 marla 30x55 LDA Lahore",
        message="2 storeys",
        answers={"rooms": "4 bedrooms"},
        skipped=["style"],
        llm_call_fn=None,
    )
    a = conduct_architect_interview(**kwargs)
    b = conduct_architect_interview(**kwargs)
    assert a["compiled_brief"] == b["compiled_brief"]
    assert a["topic"] == b["topic"]
    assert a["requirements_fields"] == b["requirements_fields"]
    assert [q["id"] for q in a["optional_questions"]] == [q["id"] for q in b["optional_questions"]]


def test_every_question_field_reaches_requirements_fields():
    all_fields = {q["field"] for q in QUESTION_BANK}
    r = conduct_architect_interview(
        prompt="10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern",
        answers={q["id"]: "yes" for q in QUESTION_BANK if q["id"] not in ("plot_size", "location", "storeys", "rooms")},
        llm_call_fn=None,
    )
    for fid in all_fields:
        assert fid in r["requirements_fields"], f"Missing field {fid!r} in requirements_fields"


def test_plot_sizes_get_sensible_optional_lists():
    r3 = conduct_architect_interview(prompt="3 marla 20x34 LDA Lahore 1 storey 2 bedrooms", round_num=1, llm_call_fn=None)
    r3_all = r3["optional_questions"] + conduct_architect_interview(
        prompt="3 marla 20x34 LDA Lahore 1 storey 2 bedrooms", round_num=2, llm_call_fn=None
    )["optional_questions"]
    ids3 = {q["id"] for q in r3_all}
    assert "servant_quarter" not in ids3
    assert "basement" not in ids3
    assert "separate_portions" not in ids3  # 1 storey

    r5 = conduct_architect_interview(prompt="5 marla 25x45 CDA Islamabad 2 storey 3 bedrooms", round_num=1, llm_call_fn=None)
    r10 = conduct_architect_interview(prompt="10 marla 35x65 DHA Lahore 2 storey 4 bedrooms", round_num=1, llm_call_fn=None)
    r1k = conduct_architect_interview(prompt="1 kanal 50x90 CDA Islamabad 2 storey 5 bedrooms", round_num=1, llm_call_fn=None)
    assert len(r5["optional_questions"]) > 0
    assert len(r10["optional_questions"]) > 0
    assert len(r1k["optional_questions"]) > 0


def test_llm_exception_falls_back_gracefully():
    def boom(_prompt: str):
        raise RuntimeError("simulated API failure")

    r = conduct_architect_interview(prompt="5 marla 25x45", llm_call_fn=boom)
    assert r["topic"] == "location"
    assert "error" not in r["architect_reply"].lower()
    assert "runtimeerror" not in r["architect_reply"].lower()
    assert len(r["questions"][0]["options"]) >= 2


def test_llm_options_validated_and_fallback_used_when_missing():
    def no_opts_llm(_prompt: str):
        return {
            "architect_reply": "Which city or authority is this plot in?",
            "why": "Setbacks depend on authority.",
            "placeholder": "e.g. LDA Lahore",
            "topic": "location",
            "compiled_brief": "5 marla (25x45 ft)",
            "interview_complete": False,
        }

    r_no = conduct_architect_interview(prompt="5 marla 25x45", llm_call_fn=no_opts_llm)
    assert len(r_no["questions"][0]["options"]) >= 2

    def with_opts_llm(_prompt: str):
        return {
            "architect_reply": "Which city or authority is this plot in?",
            "why": "Setbacks depend on authority.",
            "placeholder": "e.g. LDA Lahore",
            "options": ["LDA Lahore", "CDA Islamabad", "DHA Lahore"],
            "topic": "location",
            "compiled_brief": "5 marla (25x45 ft)",
            "interview_complete": False,
        }

    r_yes = conduct_architect_interview(prompt="5 marla 25x45", llm_call_fn=with_opts_llm)
    assert r_yes["questions"][0]["options"] == ["LDA Lahore", "CDA Islamabad", "DHA Lahore"]


def test_progress_never_zero_and_user_text_says_prompt_not_brief():
    r = conduct_architect_interview(prompt="", history=[], llm_call_fn=None)
    assert r["progress"]["current"] >= 1
    assert "brief" not in r["architect_reply"].lower()
    assert "brief" not in r["questions"][0]["why"].lower()
