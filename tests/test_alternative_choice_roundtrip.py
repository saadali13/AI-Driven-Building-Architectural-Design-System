"""Picking a checked alternative must design it (the programme comes back from pending_choice.json as JSON)."""
import dataclasses, json
from generation import program_solver as S

T1 = ("Plot 25x45 ft, 5 Marla, LDA Lahore, west facing. Double storey house, modern style. Ground floor: 1 bedroom with "
      "attached bath, drawing room, TV lounge, open kitchen, guest washroom and a car porch for 1 car. First floor: "
      "2 bedrooms with attached baths and a small lounge. Stairs inside the house. Front setback 5 ft.")


def test_programme_keys_normalised():
    fields = {f.name for f in dataclasses.fields(S.Programme)}
    p0 = S.build_programme(T1, 25, 45, 2)
    po = json.loads(json.dumps(p0.__dict__))
    assert S.Programme(**{k: v for k, v in po.items() if k in fields}).beds_per_level == {0: 1, 1: 2}


def test_chosen_alternative_designs():
    r = S.solve(T1, 25, 45, storeys=2, max_evals=40)
    alts = r.get("feasible_alternatives") or []
    if r.get("success"):
        return                                  # brief fits as written: nothing to choose
    assert alts, r.get("problems")
    fields = {f.name for f in dataclasses.fields(S.Programme)}
    po = json.loads(json.dumps(alts[0]["program"]))
    r2 = S.solve(T1, 25, 45, storeys=2, prog_override=S.Programme(**{k: v for k, v in po.items() if k in fields}),
                 max_evals=40)
    assert r2.get("success"), r2.get("problems")
    beds = [rm for f in r2["floors"] for rm in f["rooms"] if rm["name"].startswith("BEDROOM")]
    assert len(beds) == 3
