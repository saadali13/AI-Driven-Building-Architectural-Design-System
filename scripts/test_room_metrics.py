import json

# Printed dimensions from drawing:
# Porch: 19'-10" x 14'-3" -> 19.83 x 14.25
# Powder Bath: 4'-0" x 7'-7.5" -> 4.00 x 7.625
# Drawing: 18'-6" x 14'-0" -> 18.50 x 14.00
# Lawn: 15'-9" Wide -> 15.75 depth
# Dining: 15'-0" x 12'-1.5" -> 15.00 x 12.125
# Stair Lobby: 22'-0" x 11'-3" -> 22.00 x 11.25
# Kitchen: 15'-0" x 11'-6" -> 15.00 x 11.50
# S.Kit: 9'-0" x 6'-0" -> 9.00 x 6.00
# Lounge: 22'-0" x 16'-6" -> 22.00 x 16.50
# Bedroom: 17'-0" x 15'-6" -> 17.00 x 15.50
# D/Bath (Bed): 10'-3" x 9'-0" -> 10.25 x 9.00
# Bath: 3'-0" x 7'-0" -> 3.00 x 7.00
# Master Bedroom: 20'-0" x 14'-0" -> 20.00 x 14.00
# D/Bath (M.Bed): 15'-0" x 8'-6" -> 15.00 x 8.50

rooms = [
    {
        "room_id": "room_1",
        "name": "Car Porch",
        "type": "porch",
        "floor": "ground",
        "printed_size": "19'-10\" x 14'-3\"",
        "printed_w": 19.833,
        "printed_d": 14.250,
        # In plot: porch is front-left, from left boundary wall (x=5.3) or plot edge (x=1.2) to drawing/lobby wall
        # Let's verify bounds
        "bounds": {"x": 1.2, "y": 59.2, "width": 24.8, "depth": 16.3},
    },
    {
        "room_id": "room_2",
        "name": "Powder Bath",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "4'-0\" x 7'-7.5\"",
        "printed_w": 4.000,
        "printed_d": 7.625,
        "bounds": {"x": 21.0, "y": 61.6, "width": 4.5, "depth": 11.8},
    },
    {
        "room_id": "room_3",
        "name": "Drawing Room",
        "type": "drawing",
        "floor": "ground",
        "printed_size": "18'-6\" x 14'-0\"",
        "printed_w": 18.500,
        "printed_d": 14.000,
        "bounds": {"x": 25.5, "y": 58.7, "width": 18.9, "depth": 15.0},
    },
    {
        "room_id": "room_4",
        "name": "Front Lawn",
        "type": "outdoor",
        "floor": "ground",
        "printed_size": "15'-9\" WIDE",
        "printed_w": 25.000,
        "printed_d": 15.750,
        "bounds": {"x": 25.0, "y": 74.0, "width": 25.0, "depth": 15.5},
    },
    {
        "room_id": "room_5",
        "name": "Dining",
        "type": "dining",
        "floor": "ground",
        "printed_size": "15'-0\" x 12'-1.5\"",
        "printed_w": 15.000,
        "printed_d": 12.125,
        "bounds": {"x": 28.0, "y": 47.7, "width": 16.4, "depth": 11.0},
    },
    {
        "room_id": "room_6",
        "name": "Stair Lobby",
        "type": "stair",
        "floor": "ground",
        "printed_size": "22'-0\" x 11'-3\"",
        "printed_w": 22.000,
        "printed_d": 11.250,
        "bounds": {"x": 5.3, "y": 47.8, "width": 19.0, "depth": 12.4},
    },
    {
        "room_id": "room_7",
        "name": "Main Kitchen",
        "type": "kitchen",
        "floor": "ground",
        "printed_size": "15'-0\" x 11'-6\"",
        "printed_w": 15.000,
        "printed_d": 11.500,
        "bounds": {"x": 5.7, "y": 35.5, "width": 15.6, "depth": 12.1},
    },
    {
        "room_id": "room_8",
        "name": "Spice Kitchen",
        "type": "kitchen",
        "floor": "ground",
        "printed_size": "9'-0\" x 6'-0\"",
        "printed_w": 9.000,
        "printed_d": 6.000,
        "bounds": {"x": 5.7, "y": 28.9, "width": 9.8, "depth": 6.5},
    },
    {
        "room_id": "room_9",
        "name": "TV Lounge",
        "type": "living",
        "floor": "ground",
        "printed_size": "22'-0\" x 16'-6\"",
        "printed_w": 22.000,
        "printed_d": 16.500,
        "bounds": {"x": 21.5, "y": 29.4, "width": 22.9, "depth": 17.3},
    },
    {
        "room_id": "room_10",
        "name": "Bedroom",
        "type": "bedroom",
        "floor": "ground",
        "printed_size": "17'-0\" x 15'-6\"",
        "printed_w": 17.000,
        "printed_d": 15.500,
        "bounds": {"x": 5.3, "y": 12.7, "width": 18.1, "depth": 16.3},
    },
    {
        "room_id": "room_11",
        "name": "D/Bath (Bed)",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "10'-3\" x 9'-0\"",
        "printed_w": 10.250,
        "printed_d": 9.000,
        "bounds": {"x": 9.3, "y": 5.5, "width": 14.1, "depth": 7.2},
    },
    {
        "room_id": "room_12",
        "name": "Powder / Servant Bath",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "3'-0\" x 7'-0\"",
        "printed_w": 3.000,
        "printed_d": 7.000,
        "bounds": {"x": 5.3, "y": 5.5, "width": 4.0, "depth": 7.2},
    },
    {
        "room_id": "room_13",
        "name": "Master Bedroom",
        "type": "bedroom",
        "floor": "ground",
        "printed_size": "20'-0\" x 14'-0\"",
        "printed_w": 20.000,
        "printed_d": 14.000,
        "bounds": {"x": 23.8, "y": 5.5, "width": 20.8, "depth": 14.7},
    },
    {
        "room_id": "room_14",
        "name": "D/Bath (M.Bed)",
        "type": "bathroom",
        "floor": "ground",
        "printed_size": "15'-0\" x 8'-6\"",
        "printed_w": 15.000,
        "printed_d": 8.500,
        "bounds": {"x": 28.4, "y": 20.2, "width": 16.0, "depth": 9.4},
    }
]

print(f"{'Room Name':22s} | {'Printed (W x D)':18s} | {'Measured (W x D)':18s} | Discrepancy")
for r in rooms:
    pw = r.get('printed_w', 0)
    pd = r.get('printed_d', 0)
    mw = r['bounds']['width']
    md = r['bounds']['depth']
    p_area = pw * pd
    m_area = mw * md
    disc = abs(m_area - p_area) / p_area * 100 if p_area > 0 else 0
    print(f"{r['name']:22s} | {pw:5.2f} x {pd:5.2f} ({p_area:6.1f}) | {mw:5.2f} x {md:5.2f} ({m_area:6.1f}) | {disc:5.1f}%")

