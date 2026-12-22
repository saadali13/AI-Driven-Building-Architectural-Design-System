# Car models for the 3D viewer

## sedan.glb  (use this one)
- Source: `43-202009122216-2.zip` (Blender file supplied by Saad). Converted by Claude with Blender 5.3:
  ground planes and a stray oversized body shell removed, subdivision reduced, wheels decimated,
  materials renamed and set to PBR.
- Size: 1.7 MB, about 25,000 triangles.
- Units: metres. Length 4.92 m, width 2.28 m with mirrors, height 1.64 m.
  In the viewer (feet): scale 3.2808.
- Orientation (three.js, after GLTFLoader): the FRONT of the car points to +X, up is +Y,
  the origin is the bottom centre of the car (wheels touch y = 0).
- Materials (by name, so the viewer can change them):
  `paint` (body colour, clearcoat: recolour this one), `glass`, `trim`, `chrome`, `tyre`, `rim`,
  `taillight`, `headlight`.
- Licence: check the download page of this model (free3d / cgtrader) and note the licence here
  before any public or commercial use. For the FYP demo it is used as a free model.

## suv.glb
- Source: `68-transportation-001.zip` (OBJ). Converted by Claude: windows found from the body shape (the
  original file has no separate glass material), wheels split into tyre and rim, tail and head lights marked,
  decimated. 1.1 MB, about 23,000 triangles. Size 4.79 x 1.97 x 1.82 m.
- The grille still carries the maker's lettering as geometry (tiny); fine for the FYP demo.

## supercar.glb
- Source: `82-koenigsegg-agera.zip` (Blender). Converted by Claude: 39 stray vertices removed, wheels split
  into tyre and rim. 1.4 MB, about 22,000 triangles. Size 4.29 x 2.10 x 1.13 m.
- Use it only when the brief asks for a sports/super car; a normal Pakistani porch gets the sedan or SUV.

All three files: units metres, FRONT = +X, up = +Y, origin = bottom centre, same material names
(`paint` is the one to recolour). Check each download page's licence before public use.
