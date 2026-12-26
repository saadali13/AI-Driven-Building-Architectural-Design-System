from generation.brief_interview import (
    QUESTION_BANK,
    analyze_intent,
    build_final_prompt,
    conduct_architect_interview,
)
from generation.brief_parser import read_site, parse_brief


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


def test_intent_phrases_trigger_right_followups():
    tags_p, q_p = analyze_intent("house for my elderly parents")
    assert "parents_elderly" in tags_p
    assert "elderly_person" in q_p and "prayer_room" in q_p

    tags_r, q_r = analyze_intent("want to rent the upper portion to a tenant")
    assert "rent_portion" in tags_r
    assert "separate_portions" in q_r

    tags_w, q_w = analyze_intent("I work from home and need a home office")
    assert "work_from_home" in tags_w
    assert "study_room" in q_w

    tags_s, q_s = analyze_intent("need room for driver and maid")
    assert "servant" in tags_s
    assert "servant_quarter" in q_s

    tags_sm, _ = analyze_intent("small plot", marla=3.0)
    assert "small_plot" in tags_sm


def test_already_given_items_are_never_asked():
    r = conduct_architect_interview(
        prompt="10 marla DHA Lahore 2 storey 4 bedrooms",
        history=[],
        llm_call_fn=None,
    )
    assert r["topic"] not in ("plot_size", "location", "storeys", "rooms")
    assert r["topic"] == "kitchen_type"


def test_skip_stores_labelled_default():
    r = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore 2 storey 3 bedrooms",
        skipped=["kitchen_type", "family_members", "small_children", "parking_and_outdoor", "style"],
        llm_call_fn=None,
    )
    assert r["interview_complete"] is True
    default_ids = {d["id"] for d in r["assumed_defaults"]}
    assert "kitchen_type" in default_ids
    assert "parking_and_outdoor" in default_ids
    assert "style" in default_ids
    assert "Kitchens: 1 (default, skipped)." in r["final_prompt"]
    assert "usual" in r["architect_reply"].lower()


def test_invalid_answer_rejected_once_then_defaulted():
    r0 = conduct_architect_interview(prompt="5 marla 25x45 LDA Lahore", history=[], llm_call_fn=None)
    assert r0["topic"] == "storeys"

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

    r2 = conduct_architect_interview(
        prompt="5 marla 25x45 LDA Lahore",
        history=r1["history"],
        message="100 storeys",
        llm_call_fn=None,
    )
    assert r2["topic"] != "storeys"
    assert any(d["id"] == "storeys" for d in r2["assumed_defaults"])


def test_negative_bedrooms_rejected_not_flipped_positive():
    r0 = conduct_architect_interview(prompt="5 marla 25x45 LDA Lahore 2 storeys", history=[], llm_call_fn=None)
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


def test_optional_rounds_capped_at_5_per_round_and_3_rounds():
    r1 = conduct_architect_interview(prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern", round_num=1, llm_call_fn=None)
    r2 = conduct_architect_interview(prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern", round_num=2, llm_call_fn=None)
    r3 = conduct_architect_interview(prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern", round_num=3, llm_call_fn=None)
    r4 = conduct_architect_interview(prompt="1 kanal CDA Islamabad 2 storey 5 bedrooms 2 car porch modern", round_num=4, llm_call_fn=None)
    assert len(r1["optional_questions"]) <= 5
    assert len(r2["optional_questions"]) <= 5
    assert len(r3["optional_questions"]) <= 5
    assert r4["optional_questions"] == []
    ids1 = {q["id"] for q in r1["optional_questions"]}
    ids2 = {q["id"] for q in r2["optional_questions"]}
    ids3 = {q["id"] for q in r3["optional_questions"]}
    assert ids1.isdisjoint(ids2) and ids2.isdisjoint(ids3) and ids1.isdisjoint(ids3)


def test_finish_now_works_at_every_stage():
    # Stage 1 (only plot size), Stage 1+authority, Stage 2+storeys+bedrooms, Stage 4 complete
    for p in (
        "5 marla 25x45",
        "5 marla 25x45 LDA Lahore",
        "5 marla 25x45 LDA Lahore 2 storeys 3 bedrooms",
        "10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern",
    ):
        r = conduct_architect_interview(prompt=p, finish_now=True, llm_call_fn=None)
        assert r["interview_complete"] is True
        assert r["final_prompt"]


def test_final_prompt_real_sentences_no_key_value_fragments():
    r = conduct_architect_interview(
        prompt="10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern",
        answers={"kitchen_type": "closed kitchen", "finishing_tier": "Premium (A-grade)"},
        llm_call_fn=None,
    )
    fp = r["final_prompt"]
    assert "Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in DHA Lahore." in fp
    assert "Include 4 bedrooms in total." in fp
    assert "Ground floor:" not in fp  # Never split bedrooms unless user gave per-floor numbers
    assert "First floor:" not in fp
    assert "Kitchens: closed kitchen." in fp
    assert "parking:" not in fp
    assert "style:" not in fp
    assert ".0" not in fp
    assert "Follow DHA Lahore byelaws for setbacks and coverage." in fp


def test_ai_path_makes_at_most_one_call_per_turn():
    calls = []

    def counting_llm(prompt_text: str):
        calls.append(prompt_text)
        return {
            "architect_reply": "Which city or authority is this plot in?",
            "why": "Setbacks depend on the local authority.",
            "placeholder": "e.g. LDA Lahore",
            "options": ["LDA Lahore", "CDA Islamabad", "DHA Lahore"],
            "topic": "location",
            "compiled_brief": "5 marla (25x45 ft)",
            "interview_complete": False,
        }

    conduct_architect_interview(prompt="5 marla 25x45", llm_call_fn=counting_llm)
    assert len(calls) <= 1


def test_all_02_architect_notes_present_in_bank():
    by_id = {q["id"]: q["effect"] for q in QUESTION_BANK}
    for note_id in ("facing", "guest_room", "basement", "budget_range", "double_height_lounge", "authority_phase_block", "family_members", "elderly_person", "dressing_room", "attached_bath", "separate_portions", "roof_use"):
        assert by_id.get(note_id) == "architect_note", f"{note_id} expected architect_note, got {by_id.get(note_id)}"


def test_notes_for_architect_never_reach_requirements_fields():
    r = conduct_architect_interview(
        prompt="10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms",
        answers={"solar_panels": "Yes, reserve roof space", "pets": "Yes, indoor/outdoor", "facing": "North"},
        llm_call_fn=None,
    )
    assert "solar_panels" not in r["requirements_fields"]
    assert "pets" not in r["requirements_fields"]
    assert "facing" not in r["requirements_fields"]
    assert r["notes_for_architect"]["solar_panels"] == "Yes, reserve roof space"
    assert "Notes for the architect (not used by the generator):" in r["final_prompt"]
    assert "solar panels: Yes, reserve roof space" in r["final_prompt"]


def test_final_prompt_parses_back_to_same_core_values():
    r = conduct_architect_interview(
        prompt="10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern",
        answers={"solar_panels": "Yes, reserve roof space"},
        llm_call_fn=None,
    )
    design_part = r["final_prompt"].split("\n\nNotes for the architect")[0]
    s = read_site(design_part)
    p = parse_brief(design_part, s["width_ft"], s["length_ft"], s["storeys"], 0, 0)
    assert s["width_ft"] == 35.0
    assert s["length_ft"] == 65.0
    assert s["storeys"] == 2
    assert p["bedrooms"] == 4
    assert "DHA" in str(s.get("authority") or design_part).upper()
    assert "Follow" in design_part and "byelaws" in design_part


def test_deterministic_same_answers_twice():
    kwargs = dict(
        prompt="7 marla 30x55 LDA Lahore",
        message="2 storeys",
        answers={"rooms": "4 bedrooms", "solar_panels": "Yes, reserve roof space"},
        skipped=["style"],
        llm_call_fn=None,
    )
    a = conduct_architect_interview(**kwargs)
    b = conduct_architect_interview(**kwargs)
    assert a["final_prompt"] == b["final_prompt"]
    assert a["topic"] == b["topic"]
    assert a["requirements_fields"] == b["requirements_fields"]
    assert [q["id"] for q in a["optional_questions"]] == [q["id"] for q in b["optional_questions"]]


def test_authority_skip_never_assumes_lda_and_asks_once_more():
    r1 = conduct_architect_interview(prompt="5 marla 25x45", history=[], llm_call_fn=None)
    assert r1["topic"] == "location"
    r2 = conduct_architect_interview(
        prompt="5 marla 25x45",
        history=r1["history"],
        skipped=["location"],
        message="Skip - use the usual choice.",
        llm_call_fn=None,
    )
    assert r2["topic"] == "location"
    assert r2["requirements_fields"]["authority"] is None
    r3 = conduct_architect_interview(
        prompt="5 marla 25x45",
        history=r2["history"],
        skipped=["location"],
        message="Skip - use the usual choice.",
        llm_call_fn=None,
    )
    assert r3["topic"] != "location"
    assert r3["authority_needs_confirm"] is True
    assert r3["requirements_fields"]["authority"] is None


def test_llm_exception_and_invalid_json_fall_back_gracefully():
    def boom(_prompt: str):
        raise RuntimeError("simulated API failure")

    def bad_json(_prompt: str):
        return "{not valid json at all"

    for fn in (boom, bad_json):
        r = conduct_architect_interview(prompt="5 marla 25x45", llm_call_fn=fn)
        assert r["topic"] == "location"
        assert "runtimeerror" not in r["architect_reply"].lower()
        assert len(r["questions"][0]["options"]) >= 2


def test_llm_extra_questions_capped_at_2_per_session():
    def extra_llm(_prompt: str):
        return {
            "architect_reply": "Do you want a skylight above the stair?",
            "why": "Daylight improves circulation.",
            "placeholder": "Yes / No",
            "options": ["Yes, skylight", "No skylight"],
            "topic": "ai_extra_skylight",
            "compiled_brief": "5 marla (25x45 ft)",
            "interview_complete": False,
        }

    hist = [
        {"role": "architect", "text": "Extra q 1?", "topic": "ai_extra_1"},
        {"role": "user", "text": "yes"},
        {"role": "architect", "text": "Extra q 2?", "topic": "ai_extra_2"},
        {"role": "user", "text": "no"},
    ]
    r = conduct_architect_interview(prompt="5 marla 25x45", history=hist, llm_call_fn=extra_llm)
    assert not r["topic"].startswith("ai_extra")
    assert r["topic"] == "location"


def test_progress_never_zero_and_user_text_says_prompt_not_brief():
    r = conduct_architect_interview(prompt="", history=[], llm_call_fn=None)
    assert r["progress"]["current"] >= 1
    assert "brief" not in r["architect_reply"].lower()
    assert "brief" not in r["questions"][0]["why"].lower()


def test_bahria_rawalpindi_authority_never_falls_back_to_lda():
    from generation.gemini_cad_engine import read_brief

    p = (
        "Design a residential house on a 10 Marla plot in Bahria Town Rawalpindi. "
        "Include 2 bedrooms in total. Use a Modern Contemporary elevation. "
        "Follow Bahria Town Rawalpindi byelaws for setbacks and coverage."
    )
    rb = read_brief(p)
    assert rb["authority"] == "BAHRIA_RWP_ISB"
    assert "Bahria" in (rb["authority_name"] or "")
    assert rb["authority_assumed"] is False

    # Bahria Town Lahore has no separate rule set in SQLite -> must NOT assume LDA
    rb_lhr = read_brief("10 Marla house in Bahria Town Lahore")
    assert rb_lhr["authority"] is None
    assert rb_lhr["authority_assumed"] is True

    # Unknown authority -> must NOT assume LDA
    rb_unk = read_brief("10 Marla house in MDA Multan")
    assert rb_unk["authority"] is None
    assert rb_unk["authority_assumed"] is True


def test_bahria_rawalpindi_not_shortened_and_roundtrips():
    from generation.gemini_cad_engine import read_brief

    r = conduct_architect_interview(
        prompt="10 marla 35x65 in Bahria Town Rawalpindi, 2 storeys, 2 bedrooms, modern",
        skipped=["kitchen_type"],
        finish_now=True,
        llm_call_fn=None,
    )
    assert "Bahria Town Rawalpindi" in r["final_prompt"]
    assert "Kitchens: 1 (default, skipped)." in r["final_prompt"]
    rb = read_brief(r["final_prompt"])
    assert rb["authority"] == "BAHRIA_RWP_ISB"
    assert rb["authority_assumed"] is False

    # Verify zero developer wording leaks into user-visible hints
    for q in QUESTION_BANK:
        hl = q["hint"].lower()
        for bad in ("recorded as an architect note", "raw text side effect", "2d solver", "2d generator"):
            assert bad not in hl, f"Developer wording in {q['id']}: {q['hint']}"

    # Plain "Bahria Town" without city must ask location and NOT auto-resolve
    r_plain = conduct_architect_interview(
        prompt="10 marla 35x65 in Bahria Town, 2 storeys, 3 bedrooms",
        llm_call_fn=None,
    )
    assert r_plain["topic"] == "location"
    assert r_plain["requirements_fields"]["authority"] is None


def test_http_and_direct_interview_share_same_question_ids():
    from generation.gemini_cad_engine import interview_brief

    cases = [
        "10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern",
        # (b) 10 marla joint family with elderly parents
        "10 marla 35x65 Bahria Town Rawalpindi 2 storeys 4 bedrooms joint family with elderly parents",
        # (c) 1 kanal with servant quarter and rental portion
        "1 kanal 50x90 DHA Lahore 2 storeys 5 bedrooms with servant quarter and rentable upper portion",
    ]
    for prompt_text in cases:
        hist_d, hist_w = [], []
        ans_d, ans_w = {}, {}
        seq_d, seq_w = [], []
        for _ in range(12):
            rd = conduct_architect_interview(prompt=prompt_text, history=hist_d, answers=ans_d, llm_call_fn=None)
            rw = interview_brief(prompt=prompt_text, history=hist_w, answers=ans_w)
            seq_d.append(rd["topic"])
            seq_w.append(rw["topic"])
            assert [q["id"] for q in rd["optional_questions"]] == [q["id"] for q in rw["optional_questions"]]
            if rd["interview_complete"] or rw["interview_complete"]:
                assert rd["interview_complete"] == rw["interview_complete"]
                break
            q_opts = (rd.get("questions") or [{}])[0].get("options") or ["Yes"]
            pick = q_opts[0]
            ans_d[rd["topic"]] = pick
            ans_w[rw["topic"]] = pick
            hist_d = rd["history"] + [{"role": "user", "text": pick}]
            hist_w = rw["history"] + [{"role": "user", "text": pick}]
        assert seq_d == seq_w

    # Verify merged IDs are no longer in QUESTION_BANK
    bank_ids = {q["id"] for q in QUESTION_BANK}
    assert "separate_entrance" not in bank_ids
    assert "wfh" not in bank_ids
    assert "roof_tank" not in bank_ids
    assert "separate_portions" in bank_ids
    assert "study_room" in bank_ids
    assert "underground_tank" in bank_ids


def test_final_prompt_contains_all_design_answers_and_roundtrips():
    scenarios = [
        # 1. 5 marla small family
        (
            "5 marla 25x45 LDA Lahore 2 storeys 3 bedrooms",
            {"kitchen_type": "1 closed kitchen", "parking_and_outdoor": "1-car porch, small lawn", "style": "Minimalist"},
            [],
            {"bedrooms": 3, "floors": 2, "cars": 1, "must_have": ["1 closed kitchen", "1-car porch", "Minimalist"]},
        ),
        # 2. 10 marla joint family (no kitchen contradiction!)
        (
            "10 marla 35x65 Bahria Town Rawalpindi 2 storeys 4 bedrooms joint family with elderly parents",
            {
                "kitchen_type": "Closed + dirty kitchen",
                "separate_portions": "Joint family (two kitchens)",
                "parking_and_outdoor": "2-car porch, lawn & rooftop terrace",
                "style": "Modern Contemporary",
            },
            [],
            {"bedrooms": 4, "floors": 2, "cars": 2, "second_kitchen": True, "must_have": ["2 kitchens (ground floor closed + dirty kitchen)", "2-car porch", "Bahria Town Rawalpindi"]},
        ),
        # 3. 1 kanal with servant quarter and rental portion (engine items in design paragraph, NOT notes)
        (
            "1 kanal 50x90 DHA Lahore 2 storeys 5 bedrooms with servant quarter and rentable upper portion",
            {
                "kitchen_type": "2 kitchens (one per floor)",
                "parking_and_outdoor": "2-car porch, lawn & rooftop terrace",
                "style": "Modern Contemporary",
            },
            [],
            {"bedrooms": 5, "floors": 2, "cars": 2, "second_kitchen": True, "servant": True, "entrance": True, "must_have": ["1 servant quarter", "a separate entrance to the upper floor", "2-car porch", "2 kitchens"]},
        ),
        # 4. Long first message with many spaces
        (
            "10 marla 35x65 CDA Islamabad 2 storeys 4 bedrooms drawing room study room prayer room laundry closed kitchen 2-car porch modern",
            {},
            [],
            {"bedrooms": 4, "floors": 2, "cars": 2, "must_have": ["drawing room", "study room", "prayer room", "laundry", "2-car porch"]},
        ),
        # 5. User who skipped most questions
        (
            "5 marla 25x45 LDA Lahore",
            {},
            ["storeys", "rooms", "kitchen_type", "family_members", "small_children", "parking_and_outdoor", "style"],
            {"bedrooms": 3, "floors": 2, "must_have": ["Kitchens: 1 (default, skipped)."]},
        ),
    ]
    for prompt_text, ans, skipped, expect in scenarios:
        res = conduct_architect_interview(
            prompt=prompt_text,
            answers=ans,
            skipped=skipped,
            finish_now=True,
            llm_call_fn=None,
        )
        fp = res["final_prompt"]
        design_part = fp.split("\n\nNotes for the architect")[0]
        notes_part = fp.split("\n\nNotes for the architect")[1] if "\n\nNotes for the architect" in fp else ""
        for phrase in expect["must_have"]:
            assert phrase.lower() in design_part.lower(), f"Missing {phrase!r} in design paragraph:\n{design_part}"
        if expect.get("servant"):
            assert "servant" not in notes_part.lower(), f"servant leaked to notes:\n{notes_part}"
        if expect.get("entrance"):
            assert "household rental" not in notes_part.lower(), f"household rental leaked to notes:\n{notes_part}"
        site = read_site(design_part)
        parsed = parse_brief(
            design_part,
            site.get("width_ft") or 0,
            site.get("length_ft") or 0,
            int(site.get("storeys") or 0),
            0,
            0,
        )
        assert parsed.get("bedrooms") == expect["bedrooms"], f"{design_part} -> {parsed.get('bedrooms')}"
        assert site.get("storeys") == expect["floors"], f"{design_part} -> {site.get('storeys')}"
        if "cars" in expect:
            assert parsed.get("cars") == expect["cars"], f"{design_part} -> {parsed.get('cars')}"
        if expect.get("second_kitchen"):
            assert parsed.get("second_kitchen") is True, f"{design_part} -> second_kitchen={parsed.get('second_kitchen')}"
        if expect.get("servant"):
            assert "servant" in (parsed.get("extra_rooms") or []), f"{design_part} -> extra_rooms={parsed.get('extra_rooms')}"
        if expect.get("entrance"):
            assert parsed.get("stair_location") == "porch", f"{design_part} -> stair_location={parsed.get('stair_location')}"


def test_interview_brief_respects_archai_llm_off(monkeypatch):
    import generation.gemini_cad_engine as gce

    called = {"n": 0}

    def _boom(*_a, **_kw):
        called["n"] += 1
        raise AssertionError("_call_interview_llm_json must NOT be called when ARCHAI_LLM_OFF=1")

    monkeypatch.setenv("ARCHAI_LLM_OFF", "1")
    monkeypatch.setattr(gce, "_call_interview_llm_json", _boom)
    res = gce.interview_brief("5 marla 25x45 LDA Lahore 2 storeys 3 bedrooms")
    assert res["success"] is True
    assert called["n"] == 0
