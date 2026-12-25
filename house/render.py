"""Render the saved views:  python render.py [view ...] [--draft]"""
import sys, os, bpy, bmesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_house as H
draft = '--draft' in sys.argv
views = [a for a in sys.argv[1:] if a[0] != '-'] or ['Front', 'Rear', 'Hall', 'Family', 'Salon', 'Cutaway', 'Plan']
views.sort(key=lambda v: v in ('Cutaway', 'Plan'))           # sliced views last
sc = H.scene; sliced = False
EXPO = {'Front': .7, 'Rear': 1.0, 'Hall': .9, 'Family': .8, 'Salon': .8, 'Cutaway': .7, 'Plan': .7}
def slice_ground():
    for k in ('Upper_Floor_INFERRED', 'Roof_INFERRED'): H.C[k].hide_render = True
    for o in H.C['Lights'].objects: o.hide_render = o.data.type != 'SUN'
    bpy.data.objects.remove(H.walls); H.make_cut_walls()
    for k in ('Ground_Openings', 'Fixtures', 'Furniture_INFERRED'):
        for o in H.C[k].objects:
            bm = bmesh.new(); bm.from_mesh(o.data)
            cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=(0, 0, H.CUT_Z), plane_no=(0, 0, 1), clear_outer=True)['geom_cut']
            bmesh.ops.holes_fill(bm, edges=[e for e in cut if isinstance(e, bmesh.types.BMEdge)], sides=0)
            bm.to_mesh(o.data); bm.free()
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03
for o in H.C['Room_Labels'].objects: o.visible_shadow = False
for v in views:
    if v in ('Cutaway', 'Plan') and not sliced: slice_ground(); sliced = True
    H.C['Room_Labels'].hide_render = v != 'Plan'
    H.C['Furniture_INFERRED'].hide_render = v == 'Plan'
    H.C['Site_INFERRED'].hide_render = v == 'Plan'
    if v == 'Plan':
        sun = bpy.data.objects['Sun']; sun.rotation_euler = (-.45, -.4, 0); sun.data.angle = .3
    sc.camera = bpy.data.objects['Cam_' + v]
    sc.view_settings.exposure = EXPO.get(v, 0)
    sc.render.resolution_x, sc.render.resolution_y = (1600, 1360) if v == 'Plan' else (1440, 960)
    sc.render.resolution_percentage = 45 if draft else 100
    sc.cycles.samples = 24 if draft else 48
    sc.render.filepath = os.path.join(H.HERE, 'renders', v.lower() + '.png')
    bpy.ops.render.render(write_still=True)
