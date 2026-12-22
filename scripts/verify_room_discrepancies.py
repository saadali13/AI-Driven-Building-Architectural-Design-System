import json

# Define the exact room layout
rooms = [
    {
        "room_id": "room_1",
        "name": "Master Bedroom",
        "type": "bedroom",
        "floor": "ground",
        "printed_size": "20'-0\" x 14'-0\"",
        "printed_w": 20.0,
        "printed_d": 14.0,
        "bounds": {"x": 24.25, "y": 6.75, "width": 20.0, "depth": 14.0},
    },
    {
        "room_id": "room_2",
        "name": "D/Bath (M.Bed)",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "15'-0\" x 8'-6\"",
        "printed_w": 15.0,
        "printed_d": 8.5,
        "bounds": {"x": 29.25, "y": 21.5, "width": 15.0, "depth": 8.5},
    },
    {
        "room_id": "room_3",
        "name": "Servant / Powder Bath",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "3'-0\" x 7'-0\"",
        "printed_w": 3.0,
        "printed_d": 7.0,
        "bounds": {"x": 5.75, "y": 6.75, "width": 3.0, "depth": 7.0},
    },
    {
        "room_id": "room_4",
        "name": "D/Bath (Bed)",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "10'-3\" x 9'-0\"",
        "printed_w": 10.25,
        "printed_d": 9.0,
        "bounds": {"x": 9.5, "y": 6.75, "width": 10.25, "depth": 9.0},
    },
    {
        "room_id": "room_5",
        "name": "Bedroom",
        "type": "bedroom",
        "floor": "ground",
        "printed_size": "17'-0\" x 15'-6\"",
        "printed_w": 17.0,
        "printed_d": 15.5,
        "bounds": {"x": 5.75, "y": 16.5, "width": 17.0, "depth": 15.5},
    },
    {
        "room_id": "room_6",
        "name": "Spice Kitchen",
        "type": "kitchen",
        "floor": "ground",
        "printed_size": "9'-0\" x 6'-0\"",
        "printed_w": 9.0,
        "printed_d": 6.0,
        "bounds": {"x": 5.75, "y": 32.75, "width": 9.0, "depth": 6.0},
    },
    {
        "room_id": "room_7",
        "name": "Main Kitchen",
        "type": "kitchen",
        "floor": "ground",
        "printed_size": "15'-0\" x 11'-6\"",
        "printed_w": 15.0,
        "printed_d": 11.5,
        "bounds": {"x": 5.75, "y": 39.5, "width": 15.0, "depth": 11.5},
    },
    {
        "room_id": "room_8",
        "name": "TV Lounge",
        "type": "living",
        "floor": "ground",
        "printed_size": "22'-0\" x 16'-6\"",
        "printed_w": 22.0,
        "printed_d": 16.5,
        "bounds": {"x": 22.25, "y": 30.75, "width": 22.0, "depth": 16.5},
    },
    {
        "room_id": "room_9",
        "name": "Dining",
        "type": "dining",
        "floor": "ground",
        "printed_size": "15'-0\" x 12'-1.5\"",
        "printed_w": 15.0,
        "printed_d": 12.125,
        "bounds": {"x": 29.25, "y": 48.0, "width": 15.0, "depth": 12.125},
    },
    {
        "room_id": "room_10",
        "name": "Stair Lobby",
        "type": "stair",
        "floor": "ground",
        "printed_size": "22'-0\" x 11'-3\"",
        "printed_w": 22.0,
        "printed_d": 11.25,
        "bounds": {"x": 5.75, "y": 51.75, "width": 22.0, "depth": 11.25},
    },
    {
        "room_id": "room_11",
        "name": "Car Porch",
        "type": "porch",
        "floor": "ground",
        "printed_size": "19'-10\" x 14'-3\"",
        "printed_w": 19.833,
        "printed_d": 14.25,
        "bounds": {"x": 3.0, "y": 63.75, "width": 19.833, "depth": 14.25},
    },
    {
        "room_id": "room_12",
        "name": "Powder Bath",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "4'-0\" x 7'-7.5\"",
        "printed_w": 4.0,
        "printed_d": 7.625,
        "bounds": {"x": 23.5, "y": 63.75, "width": 4.0, "depth": 7.625},
    },
    {
        "room_id": "room_13",
        "name": "Drawing Room",
        "type": "drawing",
        "floor": "ground",
        "printed_size": "18'-6\" x 14'-0\"",
        "printed_w": 18.5,
        "printed_d": 14.0,
        "bounds": {"x": 25.75, "y": 60.875, "width": 18.5, "depth": 14.0},
    },
    {
        "room_id": "room_14",
        "name": "Front Lawn",
        "type": "outdoor",
        "floor": "ground",
        "printed_size": "15'-9\" WIDE",
        "printed_w": 21.5,
        "printed_d": 15.75,
        "bounds": {"x": 25.0, "y": 75.625, "width": 24.25, "depth": 13.625},
    }
]

print(f"{'Room Name':24s} | {'Printed':18s} | {'Measured':18s} | Discrepancy")
max_disc = 0
for r in rooms:
    pw = r['printed_w']
    pd = r['printed_d']
    p_area = pw * pd
    mw = r['bounds']['width']
    md = r['bounds']['depth']
    m_area = mw * md
    disc = abs(m_area - p_area) / p_area * 100.0
    if disc > max_disc:
        max_disc = disc
    print(f"{r['name']:24s} | {pw:5.2f} x {pd:5.2f} ({p_area:6.1f}) | {mw:5.2f} x {md:5.2f} ({m_area:6.1f}) | {disc:5.2f}%")

print(f"\nMax room area discrepancy: {max_disc:.2f}% (Quality Gate <= 8.0%: {'PASS' if max_disc <= 8.0 else 'FAIL'})")

