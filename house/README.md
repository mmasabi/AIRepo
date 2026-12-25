# House model from the floor plan

![Cutaway](renders/cutaway.png)

- `house.blend`: the model (Blender 5.x, metres, x = east, y = up the sheet)
- `build_house.py`: generates it: `pip install bpy && python build_house.py`, or `blender -b -P build_house.py`
- `render.py`: renders the views in `renders/`: `python render.py [Front Rear Hall Family Salon Cutaway Plan] [--draft]`
- `floor_plan.jpg`: the source sketch

To look inside in Blender, hide the `Upper_Floor_INFERRED` and `Roof_INFERRED` collections.

## From the drawing
Walls, openings, door swings, windows, blind windows on the front, stair (8 + 10 risers), fireplace,
kitchen, pantry and bathroom fittings, beds, porch slab.

## Assumed (collections ending `_INFERRED`, plus heights and finishes)
The sheet shows only the ground floor. The upper storey, roof, hall rooflight, loose furniture, garden, all
heights (3.2 m ceilings, 3.5 m floor to floor) and materials are assumptions.

## Conflicts on the sheet
- Salon is written 6.5 x 5.0 but drawn about 6.0 m wide. The overall 21.7 m only works with the wider
  room, so the model has 6.3 x 6.5.
- 13.6 fits the inside depth (family + hall + lobby + walls). Outside, the main body is 14.3 m deep.
