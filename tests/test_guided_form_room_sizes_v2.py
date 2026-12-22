from generation.brief_parser import read_room_sizes, parse_brief


def test_guided_form_custom_room_sizes_are_parsed_by_generator():
    # Exact format produced by GuidedFormMethod.buildPromptString()
    prompt = (
        "10 marla house 35x65, 2 storey, Modern Contemporary style, in CDA Islamabad, "
        "North facing, 4 bedrooms, 4 attached bathrooms, drawing room, TV lounge, kitchen, "
        "2-car porch, rooftop terrace with mumty, separate guest entrance, natural cross ventilation, "
        "master bedroom 14x16 ft, all other bedrooms 11x12 ft, kitchen 8x11 ft, "
        "each bathroom 6x8 ft, drawing room 12x14 ft, lounge 14x15 ft, car porch 10x16 ft"
    )
    sizes = read_room_sizes(prompt)
    by_label = {s["label"]: s for s in sizes}
    assert (by_label["Master bedroom"]["w_ft"], by_label["Master bedroom"]["l_ft"]) == (14.0, 16.0)
    assert (by_label["Bedroom"]["w_ft"], by_label["Bedroom"]["l_ft"]) == (11.0, 12.0)
    assert by_label["Bedroom"]["every"] is True
    assert (by_label["Kitchen"]["w_ft"], by_label["Kitchen"]["l_ft"]) == (8.0, 11.0)
    assert (by_label["Bathroom"]["w_ft"], by_label["Bathroom"]["l_ft"]) == (6.0, 8.0)
    assert by_label["Bathroom"]["every"] is True
    assert (by_label["Drawing room"]["w_ft"], by_label["Drawing room"]["l_ft"]) == (12.0, 14.0)
    assert (by_label["Lounge"]["w_ft"], by_label["Lounge"]["l_ft"]) == (14.0, 15.0)
    assert (by_label["Car porch"]["w_ft"], by_label["Car porch"]["l_ft"]) == (10.0, 16.0)

    parsed = parse_brief(prompt)
    req_by_label = {s["label"]: s for s in parsed["room_sizes"]}
    assert req_by_label["Bedroom"]["every"] is True
    assert req_by_label["Bathroom"]["every"] is True
    assert (req_by_label["Bedroom"]["w_ft"], req_by_label["Bedroom"]["l_ft"]) == (11.0, 12.0)
    assert (req_by_label["Bathroom"]["w_ft"], req_by_label["Bathroom"]["l_ft"]) == (6.0, 8.0)
