from generation.brief_interview import conduct_architect_interview


def test_interview_roman_urdu_multi_turn_completes_without_loop():
    answers = [
        "mera 10 marla ka plot hai",
        "lahore mein",
        "do manzil",
        "char kamre aur drawing room",
        "1 closed kitchen",
        "5 to 7 members",
        "Yes",
        "ek gari",
        "modern",
        "bas",
    ]
    history = []
    res = conduct_architect_interview(prompt="", history=history, skipped=[], llm_call_fn=None)
    history = res["history"]
    turns = 1
    for ans in answers:
        if res["interview_complete"]:
            break
        res = conduct_architect_interview(
            prompt="",
            history=history,
            message=ans,
            skipped=[],
            llm_call_fn=None,
        )
        history = res["history"]
        turns += 1

    assert turns <= 10
    assert res["interview_complete"] is True
    assert res["parsed"]["floors"] == 2
    assert res["parsed"]["bedrooms"] == 4
    assert "modern" in (res["parsed"]["style"] or "").lower()
    assert "bas" not in res["compiled_brief"].lower()
    assert "mera" not in res["compiled_brief"].lower()
    assert "hai" not in res["compiled_brief"].lower()
    assert "thanks, i have everything i need" in res["architect_reply"].lower()


def test_interview_all_at_once_completes_immediately():
    res = conduct_architect_interview(
        prompt="",
        history=[],
        message="10 marla DHA lahore 2 storey 4 bed drawing room 1 closed kitchen 1 car porch modern style",
        skipped=["family_members", "small_children"],
        llm_call_fn=None,
    )
    assert res["interview_complete"] is True
    assert res["progress"] == {"current": 6, "total": 6}
    assert res["parsed"]["floors"] == 2
    assert res["parsed"]["bedrooms"] == 4
    assert "thanks, i have everything i need" in res["architect_reply"].lower()


def test_interview_skip_run_counts_progress_to_6_of_6():
    skipped_all = ["location_2", "storeys_3", "rooms_4", "kitchen_type", "family_members", "small_children", "parking_and_outdoor_5", "style_6"]
    res1 = conduct_architect_interview(
        prompt="",
        history=[],
        message="5 marla 25x45",
        skipped=skipped_all,
        llm_call_fn=None,
    )
    # Authority is required: skipping once asks location once more and does not assume LDA
    assert res1["topic"] == "location"
    assert res1["interview_complete"] is False
    assert res1["requirements_fields"]["authority"] is None

    res2 = conduct_architect_interview(
        prompt="",
        history=res1["history"],
        message="Skip - use the usual choice.",
        skipped=skipped_all,
        llm_call_fn=None,
    )
    assert res2["topic"] == "location"
    assert res2["interview_complete"] is False
    assert res2["requirements_fields"]["authority"] is None

    res3 = conduct_architect_interview(
        prompt="",
        history=res2["history"],
        message="Skip - use the usual choice.",
        skipped=skipped_all,
        llm_call_fn=None,
    )
    assert res3["interview_complete"] is True
    assert res3["authority_needs_confirm"] is True
    assert res3["requirements_fields"]["authority"] is None
    assert res3["progress"] == {"current": 6, "total": 6}
    assert "thanks, i have everything i need" in res3["architect_reply"].lower()


def test_interview_llm_loop_guard_overrides_after_2_asks():
    def looping_llm(_prompt: str):
        return {
            "architect_reply": "How many storeys do you want?",
            "why": "Needs storey count.",
            "placeholder": "2 storeys",
            "topic": "storeys",
            "compiled_brief": "5 marla 25x45",
            "interview_complete": False,
        }

    history = [
        {"role": "architect", "text": "How many storeys do you want?", "topic": "storeys"},
        {"role": "user", "text": "whatever works"},
        {"role": "architect", "text": "How many storeys do you want?", "topic": "storeys"},
        {"role": "user", "text": "I already told you"},
    ]
    res = conduct_architect_interview(
        prompt="5 marla 25x45 in Lahore",
        history=history,
        llm_call_fn=looping_llm,
    )
    # After 2 asks on storeys, loop guard overrides storeys and moves to rooms
    assert res["topic"] == "rooms"


def test_interview_negation_english_and_roman_urdu():
    # Run A
    hist = []
    res = conduct_architect_interview(prompt="", history=hist, skipped=["family_members", "small_children"], llm_call_fn=None)
    hist = res["history"]
    for ans in ["5 marla islamabad", "teen manzil", "3 bed 2 bath aur ek study", "1 closed kitchen", "koi gari nahi, chhota lawn", "spanish"]:
        if res["interview_complete"]:
            break
        res = conduct_architect_interview(prompt="", history=hist, message=ans, skipped=["family_members", "small_children"], llm_call_fn=None)
        hist = res["history"]
    assert res["interview_complete"] is True
    low = res["compiled_brief"].lower()
    assert "no car porch" in low
    assert "small lawn" in low
    assert "chhota" not in low
    assert "koi gari" not in low
    assert ", car porch" not in low

    # English negations
    res_en = conduct_architect_interview(
        prompt="",
        history=[],
        message="10 marla lahore 2 storey 4 bedrooms no basement no porch without lawn modern",
        skipped=[],
        llm_call_fn=None,
    )
    en_low = res_en["compiled_brief"].lower()
    assert "no car porch" in en_low
    assert "no lawn" in en_low
    assert ", basement" not in en_low


def test_interview_ek_kanal_das_marla_aadha_kanal_and_no_false_completion():
    # Run B: ek kanal
    hist = []
    res = conduct_architect_interview(prompt="", history=hist, skipped=["family_members", "small_children"], llm_call_fn=None)
    hist = res["history"]
    for ans in ["ek kanal", "bahria town rawalpindi", "double story", "5 bedroom, servant quarter, basement", "1 closed kitchen", "2 gari, lawn", "traditional"]:
        if res["interview_complete"]:
            break
        res = conduct_architect_interview(prompt="", history=hist, message=ans, skipped=["family_members", "small_children"], llm_call_fn=None)
        hist = res["history"]
    assert res["interview_complete"] is True
    assert res["parsed"]["area_marla"] == 20.0
    assert "1 kanal" in res["compiled_brief"].lower()

    # das marla and aadha kanal
    r_das = conduct_architect_interview(prompt="", history=[], message="das marla lahore", llm_call_fn=None)
    assert r_das["parsed"]["area_marla"] == 10.0
    r_aadha = conduct_architect_interview(prompt="", history=[], message="aadha kanal lahore", llm_call_fn=None)
    assert r_aadha["parsed"]["area_marla"] == 10.0

    # No false completion when plot size is missing even after 2+ asks
    h_no_plot = [
        {"role": "architect", "text": "What is the size of your plot?", "topic": "plot_size"},
        {"role": "user", "text": "asdf"},
        {"role": "architect", "text": "What is the size of your plot?", "topic": "plot_size"},
        {"role": "user", "text": "qwerty"},
    ]
    r_np = conduct_architect_interview(prompt="", history=h_no_plot, llm_call_fn=None)
    assert r_np["interview_complete"] is False
    assert r_np["ready"] is False
    assert "still need your plot size" in r_np["architect_reply"].lower()
    assert "thanks, i have everything i need" not in r_np["architect_reply"].lower()


def test_interview_correction_cleanup_and_gibberish_skipped():
    # Run C: correction from 10 marla to 1 kanal
    hist = []
    res = conduct_architect_interview(prompt="", history=hist, skipped=["family_members", "small_children"], llm_call_fn=None)
    hist = res["history"]
    for ans in ["10 marla lahore", "2 storey", "actually make it 1 kanal", "5 bedrooms", "1 closed kitchen", "2 car porch", "modern"]:
        if res["interview_complete"]:
            break
        res = conduct_architect_interview(prompt="", history=hist, message=ans, skipped=["family_members", "small_children"], llm_call_fn=None)
        hist = res["history"]
    assert res["interview_complete"] is True
    low = res["compiled_brief"].lower()
    assert "1 kanal" in low
    assert "10 marla" not in low
    assert "actually" not in low
    assert "make it" not in low

    # Gibberish is never copied into the brief
    res_gib = conduct_architect_interview(
        prompt="",
        history=[],
        message="asdf",
        llm_call_fn=None,
    )
    for g in ("qwerty", "zzz", "hello"):
        res_gib = conduct_architect_interview(prompt="", history=res_gib["history"], message=g, llm_call_fn=None)
        assert g not in res_gib["compiled_brief"].lower()
    assert "asdf" not in res_gib["compiled_brief"].lower()


def test_interview_negation_property_matrix_and_adjectives():
    import re

    features = [
        ("car porch", "car porch"),
        ("gari", "car porch"),
        ("lawn", "lawn"),
        ("basement", "basement"),
        ("study", "study"),
        ("servant quarter", "servant quarter"),
        ("dining room", "dining room"),
        ("drawing room", "drawing room"),
        ("roof terrace", "roof terrace"),
    ]
    templates = [
        "no {f}",
        "without {f}",
        "don't need {f}",
        "{f} not needed",
        "{f} nahi",
        "{f} nahi chahiye",
        "koi {f} nahi",
        "{f} bhi nahi",
    ]
    bad_filler = (
        "without", "but", "please", "dont", "don't", "not needed",
        "nahi", "nahin", "chahiye", "bhi", "koi", "bas", "actually",
    )
    count = 0
    for raw_f, canon in features:
        for tpl in templates:
            ans = tpl.format(f=raw_f)
            r = conduct_architect_interview(
                prompt="",
                history=[],
                message=f"5 marla lahore 2 storey 3 bedrooms {ans} modern",
                llm_call_fn=None,
            )
            brief_low = r["compiled_brief"].lower()
            for fw in bad_filler:
                assert not re.search(rf"\b{re.escape(fw)}\b", brief_low), f"Stopword {fw!r} leaked in {ans!r}: {brief_low}"
            if canon in ("car porch", "lawn"):
                assert f"no {canon}" in brief_low, f"Expected 'no {canon}' for {ans!r}: {brief_low}"
                # Must never appear positively (without preceding "no ")
                assert not re.search(rf"(?<!no )\b{re.escape(canon)}\b", brief_low), f"Positive {canon!r} in {ans!r}: {brief_low}"
            else:
                assert not re.search(rf"(?<!no )\b{re.escape(canon)}\b", brief_low), f"Positive {canon!r} leaked in {ans!r}: {brief_low}"
            count += 1
    assert count == len(features) * len(templates)

    # Adjective preservation + mixed negation/positive clauses
    r_adj = conduct_architect_interview(
        prompt="",
        history=[],
        message="5 marla lahore 2 storey 3 bedrooms no car, but a big lawn please",
        llm_call_fn=None,
    )
    low_adj = r_adj["compiled_brief"].lower()
    assert "no car porch" in low_adj
    assert "large lawn" in low_adj
    for fw in ("without", "but", "please"):
        assert fw not in low_adj
