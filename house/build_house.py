"""Rebuild the house from floor_plan.jpg as a Blender scene.

    python build_house.py                    (pip install bpy)   or
    blender -b -P build_house.py

Writes house.blend. Units are metres; x = east, y = north (up the sheet), z = up.
Plan positions are given in sketch pixels (straightened for the ~0.8 deg tilt of the
scan) and mapped to metres by X() / Y(), whose knots pin the written room sizes.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ dimensions
XK = [(43, 0), (57, .35), (278, 4.85), (290, 5.15), (349, 6.15), (358, 6.35), (497, 9.15),
      (508, 9.35), (630, 11.95), (640, 12.15), (775, 14.85), (784, 15.05), (846, 16.45),
      (857, 16.75), (1083, 21.35), (1096, 21.70), (1119, 22.16)]
YK = [(81, 18.65), (94, 18.30), (297, 14.30), (310, 13.95), (578, 8.55), (589, 8.35),
      (849, 3.15), (859, 2.95), (984, .35), (996, 0)]
def X(p): return float(np.interp(p, *zip(*XK)))
def Y(p): return float(np.interp(p, *zip(*YK)))

W, D, DW = 21.70, 14.30, 18.65      # width, main-body depth, depth including wings
GROUND = -.30                       # outside ground level (floor = 0)
CEIL, FL2 = 3.20, 3.50              # ground-floor ceiling, first floor level
CEIL2, EAVE = 6.50, 6.75
DOOR, WINH = 2.25, 2.65             # heads
T = .35                             # external wall
HALL = (6.35, 3.15, 14.85, 8.35)    # double-height void
CX = 10.70                          # entrance axis

# ------------------------------------------------------------------ scene basics
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
def coll(name):
    c = bpy.data.collections.new(name); scene.collection.children.link(c); return c
C = {k: coll(k) for k in ['Ground_Walls', 'Ground_Openings', 'Floors', 'Stairs', 'Fixtures',
     'Upper_Floor_INFERRED', 'Roof_INFERRED', 'Furniture_INFERRED', 'Site_INFERRED',
     'Room_Labels', 'Lights', 'Cameras']}

# ------------------------------------------------------------------ materials
def mat(name, col, rough=.6, metal=0, tex=None, scale=1, col2=None, bump=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.diffuse_color = (*col, 1)
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if tex:
        tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping')
        L.new(tc.outputs['UV' if tex == 'slate' else 'Object'], mp.inputs['Vector'])
        c2 = (*(col2 or [c * .8 for c in col]), 1)
        if tex == 'noise':
            t = N.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = scale
            t.inputs['Detail'].default_value = 6
            r = N.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .35
            r.color_ramp.elements[1].position = .65
            r.color_ramp.elements[0].color = c2; r.color_ramp.elements[1].color = (*col, 1)
            L.new(t.outputs[0], r.inputs[0]); out = r.outputs[0]; h = t.outputs[0]
        elif tex == 'checker':
            t = N.new('ShaderNodeTexChecker'); t.inputs['Scale'].default_value = scale
            mp.inputs['Location'].default_value = (0, 0, .137)
            t.inputs['Color1'].default_value = (*col, 1); t.inputs['Color2'].default_value = c2
            out = t.outputs[0]; h = None
        else:                                    # tile / wood / slate use the brick node
            t = N.new('ShaderNodeTexBrick'); t.inputs['Scale'].default_value = 1
            bw, bh, off, ms = {'tile': (scale, scale, 0, .004), 'wood': (1.8, .16, .37, .0015),
                               'slate': (.35, .22, .5, .008)}[tex]
            t.offset = off
            t.inputs['Brick Width'].default_value = bw; t.inputs['Row Height'].default_value = bh
            t.inputs['Mortar Size'].default_value = ms
            t.inputs['Color1'].default_value = (*col, 1); t.inputs['Color2'].default_value = c2
            t.inputs['Mortar'].default_value = (*[c * .45 for c in col], 1)
            out = t.outputs[0]; h = None
        L.new(mp.outputs[0], t.inputs['Vector']); L.new(out, b.inputs['Base Color'])
        if bump and h:
            bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
            bp.inputs['Distance'].default_value = .02
            L.new(h, bp.inputs['Height']); L.new(bp.outputs[0], b.inputs['Normal'])
    return m

M = dict(
    stucco=mat('Ext_Render', (.74, .66, .53), .9, tex='noise', scale=3, col2=(.69, .61, .48)),
    stone=mat('Limestone', (.80, .76, .68), .75, tex='noise', scale=6, col2=(.73, .69, .60)),
    wall=mat('Int_Plaster', (.86, .84, .79), .9),
    cut=mat('Wall_Cut', (.10, .10, .11), .9),
    white=mat('Painted_Joinery', (.86, .85, .82), .4),
    door=mat('Door_Walnut', (.17, .075, .032), .35, tex='noise', scale=5, col2=(.12, .05, .02)),
    frame=mat('Window_Frame', (.055, .075, .07), .4),
    wood=mat('Oak_Floor', (.42, .25, .13), .35, tex='wood', col2=(.33, .19, .095)),
    marble=mat('Hall_Marble', (.80, .77, .71), .15, tex='checker', scale=2, col2=(.16, .15, .14)),
    tile=mat('Tile', (.62, .60, .56), .35, tex='tile', scale=.4, col2=(.58, .56, .52)),
    paving=mat('Paving', (.52, .47, .40), .8, tex='tile', scale=.6, col2=(.46, .42, .35)),
    top=mat('Worktop', (.72, .71, .69), .2, tex='noise', scale=4, col2=(.60, .59, .57)),
    cab=mat('Cabinet', (.30, .36, .33), .45),
    ceramic=mat('Ceramic', (.90, .90, .88), .1),
    metal=mat('Bronze', (.25, .17, .09), .3, 1), steel=mat('Steel', (.55, .55, .56), .25, 1),
    black=mat('Soot', (.015, .015, .015), .9),
    slate=mat('Roof_Slate', (.13, .145, .165), .6, tex='slate', col2=(.095, .105, .125)),
    lead=mat('Lead', (.15, .16, .17), .7),
    fabric=mat('Fabric_Linen', (.60, .54, .45), .95), blue=mat('Fabric_Blue', (.09, .16, .24), .95),
    rug=mat('Rug', (.40, .15, .11), 1, tex='noise', scale=9, col2=(.26, .10, .09)),
    bed=mat('Bedlinen', (.82, .82, .84), .95),
    grass=mat('Lawn', (.10, .19, .045), 1, tex='noise', scale=1.2, col2=(.07, .14, .03)),
    hedge=mat('Hedge', (.045, .11, .03), 1, tex='noise', scale=14, col2=(.02, .055, .012), bump=1),
    label=mat('Label', (.01, .01, .01), 1), plate=mat('Label_Plate', (.95, .95, .95), 1),
    trunk=mat('Bark', (.12, .08, .05), 1), leaf=mat('Foliage', (.07, .14, .035), 1, tex='noise', scale=3, col2=(.03, .075, .015), bump=1),
)
def make_glass():
    m = bpy.data.materials.new('Glass'); m.use_nodes = True; m.diffuse_color = (.6, .75, .8, .3)
    nt = m.node_tree; nt.nodes.clear(); n = nt.nodes.new
    o, mx, tr, gl, fr = (n('ShaderNode' + k) for k in
        ('OutputMaterial', 'MixShader', 'BsdfTransparent', 'BsdfGlossy', 'Fresnel'))
    tr.inputs[0].default_value = (.90, .95, .94, 1); gl.inputs['Roughness'].default_value = .02
    # no reflection on back faces, otherwise panes turn black at grazing angles
    ge = n('ShaderNodeNewGeometry'); mu = n('ShaderNodeMath'); mu.operation = 'MULTIPLY_ADD'
    mu.inputs[1].default_value = -1; mu.inputs[2].default_value = 1
    m2 = n('ShaderNodeMath'); m2.operation = 'MULTIPLY'
    for a, b in ((ge.outputs['Backfacing'], mu.inputs[0]), (mu.outputs[0], m2.inputs[0]),
                 (fr.outputs[0], m2.inputs[1]), (m2.outputs[0], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]),
                 (gl.outputs[0], mx.inputs[2]), (mx.outputs[0], o.inputs[0])): nt.links.new(a, b)
    return m
M['glass'] = make_glass()

# ------------------------------------------------------------------ mesh helpers
class MB:
    """Collects simple solids into one mesh object."""
    def __init__(s, name, col): s.n, s.c, s.v, s.f, s.m, s.mats, s.sm = name, col, [], [], [], [], []
    def add(s, verts, faces, m, smooth=False):
        if m not in s.mats: s.mats.append(m)
        k = len(s.v); s.v += [tuple(v) for v in verts]
        for f in faces: s.f.append([i + k for i in f]); s.m.append(s.mats.index(m)); s.sm.append(smooth)
    def box(s, x0, y0, z0, x1, y1, z1, m):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        s.hexa([(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)], m)
    def hexa(s, v, m): s.add(v, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], m)
    def lathe(s, cx, cy, prof, m, n=24, sx=1, sy=1):
        """prof: [(r, z), ...] bottom to top."""
        v = [(cx + r*sx*math.cos(2*math.pi*i/n), cy + r*sy*math.sin(2*math.pi*i/n), z)
             for r, z in prof for i in range(n)]
        q = [(j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i) for j in range(len(prof)-1) for i in range(n)]
        s.add(v, q, m, True)
        s.add(v[:n], [tuple(range(n))[::-1]], m); s.add(v[-n:], [tuple(range(n))], m)
    def cyl(s, cx, cy, z0, z1, r, m, n=20): s.lathe(cx, cy, [(r, z0), (r, z1)], m, n)
    def make(s, bevel=0, loc=None):
        me = bpy.data.meshes.new(s.n); me.from_pydata(s.v, [], s.f)
        for m in s.mats: me.materials.append(M[m])
        me.polygons.foreach_set('material_index', s.m); me.polygons.foreach_set('use_smooth', s.sm)
        o = bpy.data.objects.new(s.n, me); s.c.objects.link(o)
        if loc: o.location = loc
        if bevel:
            b = o.modifiers.new('Bevel', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'
        return o

def solid_union(name, col, solids, voids, matfn, zmax=None):
    """Union of boxes minus voids -> one watertight mesh (no booleans, no internal faces).
    Box = (x0,y0,z0,x1,y1,z1). matfn(centre, normal, empty_side_point) -> material key."""
    if zmax is not None: solids = [(*s[:5], min(s[5], zmax)) for s in solids if s[2] < zmax]
    G = []
    for a in range(3):
        v = np.unique(np.round([b[a+k] for b in solids + voids for k in (0, 3)], 4))
        G.append(np.concatenate([[v[0]-1], v, [v[-1]+1]]))
    Cn = [(g[1:]+g[:-1])/2 for g in G]
    occ = np.zeros([len(c) for c in Cn], bool)
    for lst, val in ((solids, True), (voids, False)):
        for b in lst:
            occ[np.ix_(*[(Cn[a] > b[a]) & (Cn[a] < b[a+3]) for a in range(3)])] = val
    mb = MB(name, col); idx = {}; mats = []; V = []; F = []; FM = []
    for a in range(3):
        d = np.diff(occ.astype(np.int8), axis=a)
        u, w = [(1, 2), (2, 0), (0, 1)][a]
        for c in np.argwhere(d != 0):
            sgn = -d[tuple(c)]                          # +1: empty on the high side
            q = []
            for du, dw in ((0,0),(1,0),(1,1),(0,1)):
                k = [0]*3; k[a] = c[a]+1; k[u] = c[u]+du; k[w] = c[w]+dw; q.append(tuple(k))
            if sgn < 0: q.reverse()
            ce = [0]*3; ce[a] = G[a][c[a]+1]; ce[u] = Cn[u][c[u]]; ce[w] = Cn[w][c[w]]
            n = [0]*3; n[a] = int(sgn); e = list(ce); e[a] = Cn[a][c[a] + (1 if sgn > 0 else 0)]
            key = matfn(ce, n, e)
            if key not in mats: mats.append(key)
            for k in q:
                if k not in idx: idx[k] = len(V); V.append([G[i][k[i]] for i in range(3)])
            F.append([idx[k] for k in q]); FM.append(mats.index(key))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F)
    for k in mats: me.materials.append(M[k])
    me.polygons.foreach_set('material_index', FM)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.dissolve_limit(bm, angle_limit=.01, verts=bm.verts, edges=bm.edges, delimit={'MATERIAL'})
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    return o, (G, Cn, occ)

# frame aligned to a wall: a = along wall, d = outward from the outer face
def fb(mb, ax, face, out, a0, a1, d0, d1, z0, z1, m):
    p, q = face + out*d0, face + out*d1
    if ax == 'x': mb.box(a0, p, z0, a1, q, z1, m)
    else: mb.box(p, a0, z0, q, a1, z1, m)

# ------------------------------------------------------------------ GROUND FLOOR WALLS
SOL, VOID, CASE = [], [], []
def wall(x0, y0, x1, y1, z1=CEIL, z0=GROUND):          # sketch pixels
    SOL.append((X(x0), Y(y1), z0, X(x1), Y(y0), z1)); return SOL[-1]
def hole(w, ax, a0, a1, z0=0, z1=DOOR, case=True):     # opening in wall w; a in metres
    a0, a1 = sorted((a0, a1))
    VOID.append((a0, w[1], z0, a1, w[4], z1) if ax == 'x' else (w[0], a0, z0, w[3], a1, z1))
    if case: CASE.append((w, ax, a0, a1, z0, z1))

w_W  = wall(43, 81, 57, 996);   w_E  = wall(1083, 81, 1096, 996)
w_S  = wall(43, 984, 1096, 996)
w_BN = wall(43, 81, 290, 94);   w_BE = wall(278, 81, 290, 310)
w_TN = wall(846, 81, 1096, 94); w_TW = wall(846, 81, 857, 578)
w_FN = wall(278, 297, 857, 310)
w_TS = wall(846, 297, 1096, 310)          # tea / dining
w_BS = wall(43, 297, 290, 307)            # breakfast / maid's bath
w_bE = wall(205, 303, 215, 370)
w_bS = wall(43, 366, 290, 375)            # bath / maid's room
w_mE = wall(247, 370, 254, 518)
w_mS = wall(43, 513, 290, 523)            # maid's room / dressing
w_dE = wall(203, 518, 211, 748)           # dressing + laundry / corridor
w_dS = wall(43, 596, 270, 605)
w_kN = wall(43, 744, 354, 754)            # laundry, corridor / kitchen
w_cE = wall(262, 578, 270, 748)           # corridor / family wc
w_N  = wall(262, 578, 1096, 589)          # family, dining / hall, serving
w_wc = wall(266, 655, 354, 664)
w_HW = wall(349, 578, 358, 990)           # kitchen / hall, serving
w_stW = wall(296, 750, 304, 891)          # stores
wall(300, 815, 354, 824); wall(300, 882, 354, 891)
w_HS = wall(354, 849, 784, 859)           # hall / lobby, serving, guest
w_HE = wall(775, 578, 784, 990)           # hall / salon
w_sS = wall(780, 652, 1096, 662)          # serving, silver / salon
w_sE = wall(897, 585, 903, 656); w_siW = wall(1020, 585, 1026, 656)
w_SL = wall(497, 855, 508, 990); w_LG = wall(630, 855, 640, 990)
w_GW = wall(720, 855, 728, 990)
# nibs and pilasters drawn on the sketch
wall(278, 306, 290, 315); wall(278, 361, 290, 370); wall(278, 518, 290, 527); wall(281, 570, 291, 582)
wall(505, 855, 517, 864); wall(625, 855, 633, 864); wall(505, 972, 518, 990); wall(624, 972, 633, 990)
wall(837, 658, 856, 671); wall(837, 975, 856, 990)
SOL.append((X(837), .35, 2.92, X(856), Y(660), CEIL))      # downstand beam joining the pilasters
# chimney breast with firebox (stack continues with the upper floor)
CH = (X(1096)-.05, Y(871), X(1119), Y(775))
SOL.append((CH[0], CH[1], GROUND, CH[2], CH[3], CEIL))
FBX = (X(1083), Y(847), 0, X(1102), Y(799), .95); VOID.append(FBX)

# internal openings
hole(w_BS, 'x', X(223), X(270), z1=2.6)
hole(w_bS, 'x', X(109), X(149)); hole(w_mS, 'x', X(109), X(152))
hole(w_dE, 'y', Y(530), Y(560)); hole(w_dE, 'y', Y(670), Y(704))
hole(w_dS, 'x', X(221), X(254)); hole(w_kN, 'x', X(218), X(254))
hole(w_N, 'x', X(304), X(339)); hole(w_N, 'x', X(535), X(608), z1=2.6)
hole(w_N, 'x', X(912), X(1013), z1=2.7); hole(w_wc, 'x', X(304), X(340))
hole(w_HW, 'y', Y(905), Y(941))
hole(w_stW, 'y', Y(771), Y(803)); hole(w_stW, 'y', Y(835), Y(869))
hole(w_HS, 'x', X(517), X(625), z1=2.8); hole(w_HS, 'x', X(658), X(701))
hole(w_HE, 'y', Y(600), Y(644)); hole(w_HE, 'y', Y(684), Y(756), z1=2.6)
hole(w_sS, 'x', X(912), X(1013), z1=2.7)
hole(w_sE, 'y', Y(599), Y(643)); hole(w_siW, 'y', Y(605), Y(638))
hole(w_SL, 'y', Y(904), Y(939)); hole(w_GW, 'y', Y(904), Y(940))
hole(w_TS, 'x', X(921), X(1013), z1=2.7); hole(w_TW, 'y', Y(389), Y(495), z1=2.7)

# ------------------------------------------------------------------ windows
win = MB('Windows_Ground', C['Ground_Openings']); trim = MB('Window_Surrounds_Ground', C['Ground_Openings'])
def window(wm, tm, ax, face, out, a0, a1, z0, z1, lights=2, transoms=1, vd=None, keystone=False):
    """Cuts the opening and fills it with a frame set toward the outside face, as drawn."""
    a0, a1 = sorted((a0, a1)); lo, hi = sorted((face, face - out*T))
    (VOID if vd is None else vd).append((a0, lo, z0, a1, hi, z1) if ax == 'x' else (lo, a0, z0, hi, a1, z1))
    f = .055; B = lambda *q: fb(wm, ax, face, out, *q)
    for p, q in ((a0, a0+f), (a1-f, a1)): B(p, q, -.17, -.08, z0, z1, 'frame')
    for p, q in ((z0, z0+f), (z1-f, z1)): B(a0+f, a1-f, -.17, -.08, p, q, 'frame')
    for i in range(1, lights):
        c = a0 + (a1-a0)*i/lights; B(c-.035, c+.035, -.165, -.085, z0+f, z1-f, 'frame')
    for j in range(1, transoms+1):
        c = z0 + (z1-z0)*j/(transoms+1); B(a0+f, a1-f, -.145, -.105, c-.015, c+.015, 'frame')
    B(a0+f, a1-f, -.128, -.122, z0+f, z1-f, 'glass')
    if z0 > .1: B(a0-.02, a1+.02, -T-.03, -.17, z0-.03, z0, 'white')      # inner sill
    surround(tm, ax, face, out, a0, a1, z0, z1, keystone, sill=(z0 % FL2) > .1)
def surround(tm, ax, face, out, a0, a1, z0, z1, keystone=False, sill=True):
    B = lambda *q: fb(tm, ax, face, out, *q); s = .14
    B(a0-s, a0, 0, .045, z0, z1+s, 'stone'); B(a1, a1+s, 0, .045, z0, z1+s, 'stone')
    B(a0, a1, 0, .045, z1, z1+s, 'stone')
    if sill: B(a0-s-.05, a1+s+.05, -.08, .10, z0-.10, z0, 'stone')
    if keystone:
        B(a0-s-.06, a1+s+.06, 0, .13, z1+s, z1+s+.09, 'stone')
G_ = (win, trim)
SILL = .95
FW = (CX-8.15, CX+8.15); BLIND = (CX-4.2, CX+4.2)
for c in FW: window(*G_, 'x', 0, -1, c-.75, c+.75, SILL, WINH, 2, 3, keystone=True)
BLV = []
for c in BLIND:                                         # recessed blind windows
    b = (c-.75, 0, SILL, c+.75, .10, WINH); VOID.append(b); BLV.append(b)
    surround(trim, 'x', 0, -1, c-.75, c+.75, SILL, WINH, True)
window(*G_, 'x', DW, 1, X(109), X(222), .45, WINH, 4, 2); window(*G_, 'x', DW, 1, X(917), X(1028), .45, WINH, 4, 2)
window(*G_, 'y', X(290), 1, Y(138), Y(251), .45, WINH, 4, 2); window(*G_, 'y', X(846), -1, Y(139), Y(251), .45, WINH, 4, 2)
BAYS = [5.15 + .5 + i*(1.452+.762) for i in range(5)]
for a in BAYS: window(*G_, 'x', D, 1, a, a+1.452, 0, WINH, 2, 3)          # french windows
for a, b, z0 in ((421, 465, SILL), (530, 559, 1.2), (901, 960, 1.05)):
    window(*G_, 'y', 0, -1, Y(a), Y(b), z0, WINH if z0 < 1.1 else 2.3, 2 if b-a > 35 else 1, 3)
EW = [(338, 392), (493, 548), (691, 746), (900, 956)]
for a, b in EW: window(*G_, 'y', W, 1, Y(a), Y(b), SILL, WINH, 2, 3)

# entrance: glazed screen, door and side lights within the drawn opening
E0, E1 = CX-1.07, CX+1.07; EH = 2.75
VOID.append((E0, 0, 0, E1, T+.35, EH))
dw = .50
for p, q in ((E0, E0+.06), (CX-dw-.06, CX-dw), (CX+dw, CX+dw+.06), (E1-.06, E1)): fb(win, 'x', 0, -1, p, q, -.18, -.07, 0, EH, 'frame')
fb(win, 'x', 0, -1, E0, E1, -.18, -.07, EH-.06, EH, 'frame'); fb(win, 'x', 0, -1, E0, E1, -.18, -.07, 2.30, 2.36, 'frame')
fb(win, 'x', 0, -1, E0, E1, -.128, -.122, 2.36, EH-.06, 'glass')
for p, q in ((E0+.06, CX-dw-.06), (CX+dw+.06, E1-.06)):
    fb(win, 'x', 0, -1, p, q, -.18, -.07, 0, .5, 'frame'); fb(win, 'x', 0, -1, p, q, -.128, -.122, .5, 2.30, 'glass')
surround(trim, 'x', 0, -1, E0, E1, 0, EH, True, sill=False)
# laundry outside door opening
LD = (Y(700), Y(664)); VOID.append((0, LD[0], 0, T, LD[1], DOOR)); surround(trim, 'y', 0, -1, *LD, 0, DOOR, sill=False)

# ------------------------------------------------------------------ build ground walls
def outside(x, y):
    if any(b[0] < x < b[3] and b[1] < y < b[4] for b in BLV): return True
    if CH[0] < x < CH[2] and CH[1] < y < CH[3]: return False
    return not (0 < x < W and 0 < y < DW) or (5.15 < x < 16.45 and y > D)
def gmat(c, n, e):
    if n[2] > 0 and c[2] > 1.5 and c[2] in CUTS: return 'cut'
    if FBX[0] <= c[0] <= FBX[3] and FBX[1] <= c[1] <= FBX[4] and c[2] <= FBX[5] and c[0] > X(1084): return 'black'
    return 'stucco' if outside(e[0], e[1]) else 'wall'
CUTS = {CEIL, 2.2}
CUT_Z = 2.2
walls, (G, Cn, occ) = solid_union('Ground_Floor_Walls', C['Ground_Walls'], SOL, VOID, gmat)
def make_cut_walls(z=CUT_Z):
    """Same walls sliced at z (used for the plan / cut-away renders)."""
    return solid_union('Ground_Floor_Walls_Cut', C['Ground_Walls'], SOL, VOID, gmat, zmax=z)[0]

# skirting follows every internal wall face at floor level
sk = MB('Skirting', C['Ground_Walls']); k0 = int(np.searchsorted(G[2], .01) - 1)
lay = occ[:, :, k0]
for a in (0, 1):
    for i, j in np.argwhere(np.diff(lay.astype(np.int8), axis=a) != 0):
        g = G[a][(i, j)[a]+1]; o_ = 1-a; r = (i, j)[o_]; hi = lay[i, j]
        s = 1 if hi else -1; lo_, hi_ = G[o_][r], G[o_][r+1]
        p = (g + s*.01, (lo_+hi_)/2) if a == 0 else ((lo_+hi_)/2, g + s*.01)
        if outside(*p) or p[0] > X(1084) or p[0] < .3 or p[1] < .3: continue
        if a == 0: sk.box(g, lo_, 0, g+s*.018, hi_, .14, 'white')
        else: sk.box(lo_, g, 0, hi_, g+s*.018, .14, 'white')
sk.make()

# door casings
cs = MB('Door_Casings', C['Ground_Openings'])
for w, ax, a0, a1, z0, z1 in CASE:
    lo, hi = (w[1], w[4]) if ax == 'x' else (w[0], w[3])
    for face, out in ((lo, -1), (hi, 1)):
        for p, q, r, s in ((a0-.09, a0, z0, z1+.09), (a1, a1+.09, z0, z1+.09), (a0, a1, z1, z1+.09)):
            fb(cs, ax, face, out, p, q, 0, .025, r, s, 'white')
cs.make(); win.make(); trim.make()

# ------------------------------------------------------------------ doors (origin on the hinge)
def door(name, hinge, closed, opened, width, h=DOOR, m='door', t=.045, glazed=False):
    """closed = compass angle (deg, from +x) of the leaf when shut; opened = swing in degrees."""
    mb = MB('Door_' + name, C['Ground_Openings']); w = width - .01; h -= .012
    if glazed:
        for x0, x1, z0, z1 in ((0, .1, 0, h), (w-.1, w, 0, h), (.1, w-.1, 0, .25), (.1, w-.1, h-.12, h),
                               (.1, w-.1, .95, 1.0), (.1, w-.1, 1.65, 1.7)): mb.box(x0, -t/2, z0, x1, t/2, z1, m)
        mb.box(.1, -.004, .25, w-.1, .004, h-.12, 'glass')
    else:
        mb.box(0, -t/2, 0, w, t/2, h, m)
        for z0, z1 in ((.2, .85), (1.05, h-.18)):
            for s in (-1, 1):
                mb.box(.11, s*t/2, z0, w-.11, s*(t/2+.008), z1, m)
                mb.box(.17, s*(t/2+.008), z0+.06, w-.17, s*(t/2+.014), z1-.06, m)
    for s in (-1, 1): mb.box(w-.16, s*(t/2+.02), 1.0, w-.05, s*(t/2+.045), 1.025, 'metal'); mb.box(w-.075, s*t/2, .99, w-.05, s*(t/2+.045), 1.03, 'metal')
    o = mb.make(); o.location = (*hinge, .006); o.rotation_euler.z = math.radians(closed + opened); return o
xm = lambda a, b: (X(a)+X(b))/2
ym = lambda a, b: (Y(a)+Y(b))/2
span = lambda f, a, b: abs(f(a)-f(b))
door('Front', (CX-.5, .125), 0, 0, 1.0, 2.30)
door('Dressing', (X(203), Y(530)), -90, -88, span(Y, 530, 560))
door('Corridor', (X(221), Y(605)), 0, -85, span(X, 221, 254))
door('Laundry', (X(203), Y(670)), -90, -88, span(Y, 670, 704))
door('Laundry_Outside', (T, LD[0]), 90, -88, LD[1]-LD[0])
door('Kitchen', (X(218), Y(754)), 0, -85, span(X, 218, 254))
door('Kitchen_Serving', (X(358), Y(941)), 90, -25, span(Y, 905, 941))
door('Lobby_Serving', (X(497), Y(904)), -90, -27, span(Y, 904, 939))
door('Guest', (X(701), Y(859)), 180, 30, span(X, 658, 701))
door('Guest_WC', (X(728), Y(904)), -90, 30, span(Y, 904, 940))
door('Hall_Serving', (xm(775, 784), Y(600)), -90, -18, span(Y, 600, 644))
hw = span(X, 535, 608)/2
door('Family_L', (X(535), 8.55), 0, 88, hw, 2.6, 'white', glazed=True); door('Family_R', (X(608), 8.55), 180, -88, hw, 2.6, 'white', glazed=True)
hw = span(Y, 684, 756)/2
door('Salon_N', (15.05, Y(684)), -90, 88, hw, 2.6, 'white'); door('Salon_S', (15.05, Y(756)), 90, -88, hw, 2.6, 'white')
hw = span(Y, 605, 638)/2
door('Silver_N', (X(1026), Y(605)), -90, 35, hw); door('Silver_S', (X(1026), Y(638)), 90, -35, hw)
# pocket sliding doors, family / dining, part open as sketched
sl = span(Y, 389, 495)/2
door('Slide_N', (xm(846, 857), Y(389)+sl-.28), -90, 0, sl, 2.7, 'white', glazed=True)
door('Slide_S', (xm(846, 857), Y(495)-sl+.28), 90, 0, sl, 2.7, 'white', glazed=True)

# ------------------------------------------------------------------ floors
fl = MB('Floor_Base', C['Floors'])
fl.box(.1, .1, GROUND, W-.1, D-.1, -.004, 'stone')
for a, b in ((.1, 5.05), (16.55, W-.1)): fl.box(a, D-.1, GROUND, b, DW-.1, -.004, 'stone')
fl.make()
ROOMS = [  # name, written size, x0,y0,x1,y1 (px), floor
 ('BREAKFAST', '4.5 x 4.0', 57, 94, 278, 297, 'wood'), ('TEA', '4.5 x 4.0', 857, 94, 1083, 297, 'wood'),
 ('FAMILY', '11.3 x 5.4', 290, 310, 846, 578, 'wood'), (None, '', 215, 307, 290, 366, 'wood'),
 (None, '', 254, 375, 290, 513, 'wood'), (None, '', 211, 523, 290, 578, 'wood'),
 (None, '', 211, 578, 262, 596, 'wood'),
 ('DINING', '5.5 x 4.5', 857, 310, 1083, 578, 'wood'), ('BATH', '3.0 x 1.2', 57, 307, 205, 366, 'tile'),
 ("MAID'S ROOM", '3.8 x 2.8', 57, 375, 247, 513, 'wood'), ('DRESSING', '2.9 x 1.4', 57, 523, 203, 596, 'wood'),
 ('LAUNDRY', '', 57, 605, 203, 744, 'tile'), (None, '', 211, 605, 262, 744, 'tile'),
 ('FAMILY WC', '3.1 x 1.5', 270, 589, 349, 744, 'tile'), ('KITCHEN', '5.8 x 4.7', 57, 754, 349, 984, 'tile'),
 ('SERVING', '2.8 x 2.5', 358, 859, 497, 984, 'tile'), ('LOBBY', '2.7 x 2.5', 508, 859, 630, 984, 'marble'),
 ('GUEST', '2.7 x 2.5', 640, 859, 720, 984, 'tile'), (None, '', 728, 859, 775, 984, 'tile'),
 ('DOUBLE HEIGHT HALL', '8.5 x 5.2', 358, 589, 775, 849, 'marble'),
 ('SERVING', '2.3 x 1.2', 784, 589, 897, 652, 'tile'), (None, '', 903, 589, 1020, 652, 'wood'),
 ('SILVER', '', 1026, 589, 1083, 652, 'wood'), ('SALON', '6.5 x 5.0', 784, 662, 1083, 984, 'wood')]
LPOS = {'DOUBLE HEIGHT HALL': (600, 715), 'KITCHEN': (195, 875), 'FAMILY': (640, 480), 'LAUNDRY': (128, 665),
        'FAMILY WC': (325, 640), 'BATH': (100, 350), "MAID'S ROOM": (112, 450), 'DRESSING': (125, 545),
        'DINING': (970, 535), 'SALON': (900, 920), 'BREAKFAST': (100, 262), 'TEA': (905, 262),
        'GUEST': (680, 925), 'LOBBY': (569, 925), 'SILVER': (1054, 620)}
def text(s, x, y, size):
    ln = s.split('\n'); hw = max(len(ln[0])*.36, len(ln[-1])*.27)*size + .06; hh = size*(.55 if len(ln) == 1 else 1.05)
    pt = MB('Plate_' + ln[0], C['Room_Labels']); pt.box(x-hw, y-hh, 2.27, x+hw, y+hh, 2.28, 'plate'); pt.make()
    cu = bpy.data.curves.new('Label_' + s, 'FONT'); cu.body = s; cu.size = size
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.space_line = .95; cu.materials.append(M['label'])
    o = bpy.data.objects.new('Label_' + s.split('\n')[0], cu); o.location = (x, y, 2.3); C['Room_Labels'].objects.link(o)
for n, dim, a, b, c, d, m in ROOMS:
    f = MB('Floor_' + (n or 'link').title().replace(' ', '_'), C['Floors'])
    f.box(X(a), Y(d), -.02, X(c), Y(b), 0, m); f.make()
    if n:
        px, py = LPOS.get(n, ((a+c)/2, (b+d)/2))
        text(n + ('\n' + dim if dim else ''), X(px), Y(py), .21 if c-a < 170 or n == 'LOBBY' else .32)

# ------------------------------------------------------------------ stair: 8 + 10 risers = 18, as drawn
st = MB('Stair', C['Stairs']); R = FL2/18; g = .235
LX, LY = 7.70, 4.49                       # inner corner of the quarter landing
x0, y0 = HALL[0], HALL[1]; FX = LX + 7*g  # first riser
def tread(a, b, c, d, z):                 # 40 mm nosed tread
    st.box(a, b, z-.04, c, d, z, 'door')
for i in range(7):
    xr = FX - i*g; z = (i+1)*R
    st.box(LX, y0, z-R, xr, LY, z-.04, 'white'); tread(xr-g, y0, xr+.025, LY+.03, z)
st.cyl(FX-.06, LY+.10, 0, R-.04, .19, 'white', 32); st.cyl(FX-.06, LY+.10, R-.04, R, .215, 'door', 32)
zl = 8*R; st.box(x0, y0, 0, LX, LY, zl-.04, 'white'); tread(x0, y0, LX+.025, LY+.0, zl)
for i in range(9):
    ya = LY + i*g; z = zl + (i+1)*R
    s0, s1 = z-R-.28, z-.28
    st.hexa([(x0,ya,s0),(LX,ya,s0),(LX,ya+g,s1),(x0,ya+g,s1),(x0,ya,z-.04),(LX,ya,z-.04),(LX,ya+g,z-.04),(x0,ya+g,z-.04)], 'white')
    tread(x0, ya-.025, LX+.03, ya+g, z)
TY = LY + 9*g
st.box(x0, TY, CEIL, LX, HALL[3], FL2-.04, 'white'); tread(x0, TY-.025, LX+.03, HALL[3], FL2)
st.make()
RX, RY = LX-.05, LY-.05                   # rail line
zf1 = lambda x: R*((FX-x)/g + .5)
zf2 = lambda y: min(zl + R*((y-LY)/g + .5), FL2)
rail = []; c0 = (FX-.02, RY+.16)          # scroll drawn at the foot of the stair
for k in range(26):
    a = math.radians(-90 + 480*(1-k/25)); r = .055 + .105*k/25
    rail.append((c0[0]+r*math.cos(a), c0[1]+r*math.sin(a), 1.02))
xs = np.linspace(FX-.12, RX+.12, 14); rail += [(x, RY, max(1.02, zf1(x)+.9)) for x in xs]
for k in range(1, 6):
    a = math.pi/2*k/5; rail.append((RX+.12-.12*math.sin(a), RY+.12-.12*math.cos(a), zf1(RX+.12)+.9+(zf2(RY+.12)-zf1(RX+.12))*k/5))
rail += [(RX, y, zf2(y)+.9) for y in np.linspace(RY+.2, TY, 14)] + [(RX, TY+.12, FL2+.95), (RX, HALL[3], FL2+.95)]
cu = bpy.data.curves.new('Handrail', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .03; cu.materials.append(M['door'])
sp = cu.splines.new('POLY'); sp.points.add(len(rail)-1)
for p, c in zip(sp.points, rail): p.co = (*c, 1)
C['Stairs'].objects.link(bpy.data.objects.new('Handrail', cu))
ba = MB('Balusters', C['Stairs'])
for i in range(7):
    for q in (.25, .75):
        x = FX-(i+q)*g; ba.cyl(x, RY, (i+1)*R, max(1.02, zf1(x)+.9), .011, 'metal', 8)
for i in range(9):
    for q in (.25, .75):
        y = LY+(i+q)*g; ba.cyl(RX, y, zl+(i+1)*R, zf2(y)+.9, .011, 'metal', 8)
for y in np.arange(TY+.06, HALL[3]-.03, .115): ba.cyl(RX, y, FL2, FL2+.95, .011, 'metal', 8)
ba.cyl(c0[0], c0[1], R, 1.02, .022, 'metal', 12)
for k in range(5):
    a = math.radians(30+60*k); ba.cyl(c0[0]+.14*math.cos(a), c0[1]+.14*math.sin(a), R, 1.02, .011, 'metal', 8)
ba.make()

# ------------------------------------------------------------------ lobby groin vault (dashed cross on plan)
lv = MB('Lobby_Vault', C['Upper_Floor_INFERRED'])
a, b, c, d = X(508), Y(972), X(630), Y(864); n = 24
arch = lambda t: 2.80 + .36*math.sqrt(max(0, 1-(2*t-1)**2))
lv.add([(a+(c-a)*i/n, b+(d-b)*j/n, max(arch(i/n), arch(j/n))) for j in range(n+1) for i in range(n+1)],
       [(j*(n+1)+i, (j+1)*(n+1)+i, (j+1)*(n+1)+i+1, j*(n+1)+i+1) for j in range(n) for i in range(n)], 'wall')
lv.make()

# ------------------------------------------------------------------ drawn fixtures
fx = MB('Joinery', C['Fixtures']); F_ = C['Fixtures']
def units(x0, y0, x1, y1, front, h=.9, m='cab', top='top', module=.6, mb=None, z0=0):
    """Run of cupboards. front = '+x' '-x' '+y' '-y'."""
    mb = mb or fx; x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
    mb.box(x0, y0, z0, x1, y1, z0+h-(.04 if top else 0), m)
    if top:
        e = .02; mb.box(x0-(e if front == '-x' else 0), y0-(e if front == '-y' else 0), z0+h-.04,
                        x1+(e if front == '+x' else 0), y1+(e if front == '+y' else 0), z0+h, top)
    ax = 'x' if front[1] == 'y' else 'y'; out = 1 if front[0] == '+' else -1
    face = {'+x': x1, '-x': x0, '+y': y1, '-y': y0}[front]
    p0, p1 = (x0, x1) if ax == 'x' else (y0, y1); k = max(1, round((p1-p0)/module))
    for i in range(k):
        q0, q1 = p0+(p1-p0)*i/k+.008, p0+(p1-p0)*(i+1)/k-.008
        fb(mb, ax, face, out, q0, q1, 0, .018, z0+.09, z0+h-.055, m)
        s = q1-.05 if i % 2 == 0 else q0+.04; zc = z0+(h*.75 if h < 1.2 else 1.05)
        fb(mb, ax, face, out, s, s+.012, .018, .04, zc-.08, zc+.08, 'metal')
# kitchen
units(X(57)+.62, Y(780), X(200), Y(754), '-y'); units(X(57), Y(984)+.62, X(57)+.62, Y(754), '+x')
units(X(57), Y(984), X(349), Y(984)+.62, '+y')
fx.box(3.9, .36, 1.55, 4.8, .85, 1.85, 'steel'); fx.box(4.15, .36, 1.85, 4.55, .66, CEIL-.02, 'steel')
fx.box(3.9, .40, .9, 4.8, .93, .915, 'black'); fx.box(3.9, .985, .12, 4.8, .995, .78, 'steel')
for a in (2.1, 2.6): fx.box(a, .5, .901, a+.42, .85, .904, 'steel')
fx.cyl(2.56, .43, .9, 1.2, .012, 'steel', 10); fx.box(2.55, .43, 1.19, 2.57, .62, 1.21, 'steel')
# stores: U-shaped shelving
for t, u in ((754, 815), (824, 882)):
    for z in (.4, .8, 1.2, 1.6, 2.0):
        a, b, c, d = X(304), Y(u), X(349), Y(t)
        fx.box(c-.28, b, z, c, d, z+.025, 'white'); fx.box(a+.02, d-.14, z, c-.28, d, z+.025, 'white'); fx.box(a+.02, b, z, c-.28, b+.14, z+.025, 'white')
# serving pantry, laundry, dressing, family-room built-in
units(X(358), Y(887), X(497), Y(859), '-y', 2.5, 'white', None, .7); units(X(358), Y(984), X(497), Y(957), '+y')
units(X(57), Y(744), X(203), Y(717), '+y', m='white')
for i in range(2):
    fx.box(.55+i*.66, Y(717)+.02, .06, 1.15+i*.66, Y(717)+.035, .84, 'ceramic')
units(X(57), Y(596), X(203), Y(566), '+y', 2.4, 'white', None, .5)
units(X(254), Y(513), X(286), Y(375), '+x', .9, 'cab', 'top', .55)
for z in (1.35, 1.7, 2.05, 2.4): fx.box(X(254), Y(513), z, X(254)+.33, Y(375), z+.03, 'cab')
for i in range(5):
    y = Y(513)+(Y(375)-Y(513)-.03)*i/4; fx.box(X(254), y, .9, X(254)+.33, y+.03, 2.43, 'cab')
fx.box(X(341)+.04, Y(503)+.04, 0, X(409)-.04, Y(391)-.04, .88, 'cab'); fx.box(X(341), Y(503), .88, X(409), Y(391), .93, 'top')
# passage serving + silver cupboards
units(X(784)+.75, Y(589)-.40, X(897), Y(589), '-y', .9, 'white', 'top', .5)
for z in (.5, .95, 1.4, 1.85): fx.box(X(1083)-.35, Y(652), z, X(1083), Y(589), z+.03, 'white')
fx.make(bevel=.004)
# beds and night stand
bd = MB('Maids_Beds', F_)
for t, u in ((377, 415), (472, 512)):
    a, b, c, d = X(163), Y(u), X(245), Y(t)
    bd.box(a, b, .12, c, d, .32, 'door'); bd.box(a+.02, b+.02, .32, c-.02, d-.02, .52, 'bed')
    bd.box(a-.01, b-.01, .36, c-.5, d+.01, .56, 'blue'); bd.box(c-.42, b+.1, .52, c-.06, d-.1, .64, 'bed'); bd.box(c-.02, b, 0, c+.03, d, .95, 'door')
bd.box(X(228), Y(463), 0, X(246), Y(424), .5, 'white'); bd.make(bevel=.02)
# sanitary ware
sw = MB('Sanitary_Ware', F_)
def basin(x, y, z=.86):
    sw.lathe(x, y, [(.06, z-.02), (.17, z+.01), (.22, z+.11), (.205, z+.11), (.15, z+.04), (.02, z+.025)], 'ceramic', 28, 1, .85)
def tap(x, y, dx, dy, z=.86):
    sw.cyl(x, y, z, z+.2, .012, 'metal', 10); sw.box(x-.01+min(0, dx), y-.01+min(0, dy), z+.19, x+.01+max(0, dx), y+.01+max(0, dy), z+.21, 'metal')
def wc(x, y, dx, dy):                       # x,y on the wall; (dx,dy) faces into the room
    P = lambda a, b: (x+dx*a-dy*b, y+dy*a+dx*b)
    p, q = P(0, -.2), P(.17, .2); sw.box(*p, .38, *q, .82, 'ceramic')
    c = P(.42, 0); e = (1.35, 1) if dx else (1, 1.35)
    sw.lathe(*c, [(.11, 0), (.10, .15), (.18, .38), (.19, .42), (.14, .42), (.08, .25)], 'ceramic', 28, *e)
    sw.lathe(*c, [(.195, .425), (.195, .45)], 'white', 28, *e)
    p, q = P(.12, -.1), P(.25, .1); sw.box(*p, 0, *q, .4, 'ceramic')
def vanity(a, b, c, d, front): units(X(a), Y(d), X(c), Y(b), front, .86, 'white', 'top', .6, mb=sw)
vanity(107, 307, 152, 330, '-y'); basin(X(130), Y(319)); tap(X(130), Y(309), 0, -.13); wc(X(82), Y(307), 0, -1)
a, b, c, d = X(163), Y(366), X(205), Y(307)      # shower
sw.box(a, b, 0, c, d, .05, 'ceramic'); sw.box(a, b, .05, a+.01, d, 2.05, 'glass'); sw.cyl(c-.05, (b+d)/2, 1.0, 2.1, .012, 'steel', 8); sw.cyl(c-.2, (b+d)/2, 2.08, 2.1, .1, 'steel'); sw.box(c-.2, (b+d)/2-.01, 2.1, c-.04, (b+d)/2+.01, 2.12, 'steel')
vanity(270, 589, 296, 655, '+x'); basin(X(284), Y(623)); tap(X(273), Y(623), .13, 0)
vanity(270, 664, 295, 703, '+x'); basin(X(284), Y(684)); tap(X(273), Y(684), .13, 0); wc(X(270), Y(724), 1, 0)
vanity(640, 958, 720, 984, '+y'); vanity(728, 958, 775, 984, '+y')
for px in (664, 701, 750): basin(X(px), Y(970)); tap(X(px), Y(982), 0, .13)
wc(X(751), Y(859), 0, -1)
sw.make()
# salon fireplace
fp = MB('Fireplace', F_); a, b, c, d = X(1062), Y(872), X(1083), Y(776); f0, f1 = FBX[1], FBX[4]
fp.box(a, b, 0, c, d, .05, 'stone')
fp.box(c-.16, b+.12, .05, c, f0, 1.12, 'stone'); fp.box(c-.16, f1, .05, c, d-.12, 1.12, 'stone')
fp.box(c-.16, f0, FBX[5], c, f1, 1.12, 'stone'); fp.box(c-.24, b+.04, 1.12, c, d-.04, 1.19, 'stone')
for i in range(4): fp.box(c+.08, f0+.18+i*.13, .02+.03*(i % 2), c+.30, f0+.27+i*.13, .12+.03*(i % 2), 'door')
fp.make(bevel=.008)

# ------------------------------------------------------------------ UPPER FLOOR + ROOF (not on the plan)
US, UV = [], []
b_ = lambda *q: US.append(q)
b_(0, 0, CEIL, W, D, FL2); b_(0, D-.1, CEIL, 5.15, DW, FL2); b_(16.45, D-.1, CEIL, W, DW, FL2)
for q in ((0, 0, W, T), (0, D-T, W, D), (0, 0, T, D), (W-T, 0, W, D)): b_(q[0], q[1], FL2, q[2], q[3], EAVE)
h0, h1, h2, h3 = HALL
b_(h0-.2, h1-.2, FL2, h2+.2, h1, CEIL2); b_(h0-.2, h3, FL2, h2+.2, h3+.2, CEIL2)
b_(h0-.2, h1, FL2, h0, h3, CEIL2); b_(h2, h1, FL2, h2+.2, h3, CEIL2)
b_(T, T, CEIL2, W-T, D-T, EAVE)
LAN = (8.5, 4.35, 12.7, 7.15)                         # roof lantern over the hall
RT = EAVE + 1.55
b_(LAN[0]-.15, LAN[1]-.15, EAVE, LAN[2]+.15, LAN[3]+.15, RT+.30)
UV.append((LAN[0], LAN[1], CEIL2-.01, LAN[2], LAN[3], RT+1))
UV.append((*HALL[:2], CEIL-.01, *HALL[2:], FL2+.001))
UV.append((h0-.2, TY+.45, FL2, h0, TY+1.35, FL2+DOOR))   # door off the stair head
b_(CH[0], CH[1], CEIL, CH[2], CH[3], RT+1.5)
for a, b in ((0, 5.15), (16.45, W)):                  # parapets round the wing roof terraces
    b_(a, DW-.2, FL2, b, DW, FL2+.95); b_(a, D-.05, FL2, a+.2, DW, FL2+.95); b_(b-.2, D-.05, FL2, b, DW, FL2+.95)
uw = MB('Windows_Upper', C['Upper_Floor_INFERRED']); ut = MB('Window_Surrounds_Upper', C['Upper_Floor_INFERRED'])
U_ = (uw, ut); Z0, Z1 = FL2+.75, FL2+2.45
for c in (*FW, *BLIND): window(*U_, 'x', 0, -1, c-.65, c+.65, Z0, Z1, 2, 3, vd=UV)
window(*U_, 'x', 0, -1, CX-.75, CX+.75, FL2+.45, Z1, 2, 3, vd=UV, keystone=True)
for a in BAYS: window(*U_, 'x', D, 1, a+.08, a+1.37, Z0, Z1, 2, 3, vd=UV)
for c in (2.6, W-2.6): window(*U_, 'x', D, 1, c-.7, c+.7, FL2+.02, Z1, 2, 3, vd=UV)
for a, b in EW: window(*U_, 'y', W, 1, Y(a), Y(b), Z0, Z1, 2, 3, vd=UV)
for a, b in ((421, 465), (662, 706), (901, 945)): window(*U_, 'y', 0, -1, Y(a), Y(b), Z0, Z1, 2, 3, vd=UV)
uw.make(); ut.make()
def umat(c, n, e):
    if c[2] > EAVE+.01: return 'stucco' if (e[0] > CH[0]-.2) else 'wall' if (LAN[0] < e[0] < LAN[2] and LAN[1] < e[1] < LAN[3]) else 'lead'
    if n[2] > 0 and abs(c[2]-FL2) < .01: return 'paving' if c[1] > D else 'wood'
    out = not (0 < e[0] < W and 0 < e[1] < D) and not (n[2] < 0 and c[2] < FL2)
    return 'stucco' if out else 'wall'
solid_union('Upper_Floor_Shell', C['Upper_Floor_INFERRED'], US, UV, umat)

mo = MB('Cornice_And_Bands', C['Upper_Floor_INFERRED'])
def ring(mb, x0, y0, x1, y1, o, z0, z1, m, sides='SNWE'):
    if 'S' in sides: mb.box(x0-o, y0-o, z0, x1+o, y0, z1, m)
    if 'N' in sides: mb.box(x0-o, y1, z0, x1+o, y1+o, z1, m)
    if 'W' in sides: mb.box(x0-o, y0, z0, x0, y1, z1, m)
    if 'E' in sides: mb.box(x1, y0, z0, x1+o, y1, z1, m)
for o, z0, z1 in ((.06, EAVE-.42, EAVE-.22), (.16, EAVE-.22, EAVE-.12), (.30, EAVE-.12, EAVE+.02)): ring(mo, 0, 0, W, D, o, z0, z1, 'stone')
for o, z0, z1 in ((.05, CEIL+.02, FL2-.10), (.10, FL2-.10, FL2)):
    mo.box(-o, -o, z0, W+o, 0, z1, 'stone'); mo.box(-o, DW, z0, 5.15+o, DW+o, z1, 'stone'); mo.box(16.45-o, DW, z0, W+o, DW+o, z1, 'stone')
    mo.box(-o, 0, z0, 0, DW, z1, 'stone'); mo.box(W, 0, z0, W+o, CH[1], z1, 'stone'); mo.box(W, CH[3], z0, W+o, DW, z1, 'stone')
    mo.box(5.15, D, z0, 16.45, D+o, z1, 'stone'); mo.box(5.15, D+o, z0, 5.15+o, DW, z1, 'stone'); mo.box(16.45-o, D+o, z0, 16.45, DW, z1, 'stone')
for a, b in ((0, 5.15), (16.45, W)):                  # parapet coping
    z0, z1 = FL2+.95, FL2+1.02; e = .04
    mo.box(a-e, DW-.2-e, z0, b+e, DW+e, z1, 'stone'); mo.box(a-e, D, z0, a+.2+e, DW-.2-e, z1, 'stone'); mo.box(b-.2-e, D, z0, b+e, DW-.2-e, z1, 'stone')
mo.box(CH[0]-.07, CH[1]-.07, RT+1.38, CH[2]+.07, CH[3]+.07, RT+1.5, 'stone')
for i in range(2): mo.cyl((CH[0]+CH[2])/2, CH[1]+.5+i*.85, RT+1.5, RT+1.9, .13, 'slate')
mo.make()
pl = MB('Plinth', C['Ground_Walls'])                  # stone base course, stopped at doors
o, z0, z1 = .05, GROUND, .0
pl.box(-o, -o, z0, W+o, 0, z1, 'stone'); pl.box(-o, 0, z0, 0, DW, z1, 'stone'); pl.box(W, 0, z0, W+o, DW, z1, 'stone')
pl.box(-o, DW, z0, 5.15+o, DW+o, z1, 'stone'); pl.box(16.45-o, DW, z0, W+o, DW+o, z1, 'stone')
pl.box(5.15, D, z0, 5.15+o, DW, z1, 'stone'); pl.box(16.45-o, D, z0, 16.45, DW, z1, 'stone'); pl.make()

# hipped slate roof with a lead flat carrying the lantern
rm = MB('Hipped_Roof', C['Roof_INFERRED']); e, ins = .34, 2.75; z0 = EAVE+.02
lo = [(-e, -e), (W+e, -e), (W+e, D+e), (-e, D+e)]; hi = [(ins, ins), (W-ins, ins), (W-ins, D-ins), (ins, D-ins)]
v = [(*p, z0) for p in lo] + [(*p, RT) for p in hi]
# flat top with a hole for the lantern
L4 = [(LAN[0]-.15, LAN[1]-.15), (LAN[2]+.15, LAN[1]-.15), (LAN[2]+.15, LAN[3]+.15), (LAN[0]-.15, LAN[3]+.15)]
rm.add(v, [(i, (i+1) % 4, (i+1) % 4+4, i+4) for i in range(4)], 'slate')
rm.add([(*p, RT) for p in hi + L4], [(i, (i+1) % 4, (i+1) % 4+4, i+4) for i in range(4)], 'lead')
ro = rm.make(); uvl = ro.data.uv_layers.new(name='UVMap')
for p in ro.data.polygons:                             # u along the eave, v up the slope
    co = [ro.data.vertices[i].co for i in p.vertices]; u = (co[1]-co[0]).normalized(); vv = p.normal.cross(u)
    for li, c in zip(p.loop_indices, co): uvl.data[li].uv = (c.dot(u), c.dot(vv))
lt = MB('Hall_Lantern', C['Roof_INFERRED']); a, b, c, d = LAN; z = RT+.30; pk = z+.75; my = (b+d)/2; r0, r1 = a+1.3, c-1.3
P = [(a-.18, b-.18, z), (c+.18, b-.18, z), (c+.18, d+.18, z), (a-.18, d+.18, z), (r0, my, pk), (r1, my, pk)]
lt.add(P, [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)], 'glass')
def bar(mb, p, q, r, m):
    p, q = Vector(p), Vector(q); ax = (q-p).normalized(); s = ax.cross(Vector((0, 0, 1))); s = s.normalized() if s.length > .01 else Vector((1, 0, 0)); t = s.cross(ax)
    mb.hexa([p-s*r-t*r, p+s*r-t*r, p+s*r+t*r, p-s*r+t*r, q-s*r-t*r, q+s*r-t*r, q+s*r+t*r, q-s*r+t*r], m)
for i, j in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (3, 4), (1, 5), (2, 5), (4, 5)): bar(lt, P[i], P[j], .035, 'frame')
for k in range(4):
    x = r0+(r1-r0)*k/3
    for yy in (b-.18, d+.18): bar(lt, (x, yy, z), (x, my, pk), .02, 'frame')
lt.make()

# ------------------------------------------------------------------ SITE (porch slab is on the plan)
si = MB('Porch_And_Terrace', C['Floors'])
si.box(X(486), -1.30, GROUND, X(652)-.02, -.05, -.02, 'stone'); si.box(X(486)-.3, -1.62, GROUND, X(652)+.28, -.05, -.16, 'stone')
si.box(5.20, D, GROUND, 16.40, DW, -.03, 'paving'); si.box(4.8, DW+.05, GROUND, 16.8, DW+.4, -.16, 'paving')
si.box(-1.0, LD[0]-.15, GROUND, -.05, LD[1]+.15, -.12, 'stone'); si.make()
gr = MB('Lawn', C['Site_INFERRED']); gr.box(-60, -60, GROUND-.2, 80, 80, GROUND, 'grass'); gr.make()
pa = MB('Paths', C['Site_INFERRED']); pa.box(CX-1.6, -16, GROUND, CX+1.6, -1.62, GROUND+.02, 'paving'); pa.box(-9, -22, GROUND, 31, -16, GROUND+.02, 'paving'); pa.make()
def hedge(name, x0, y0, x1, y1, h):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(((x0+x1)/2, (y0+y1)/2, GROUND+h/2)) @ Matrix.Diagonal((x1-x0, y1-y0, h, 1)), verts=bm.verts)
    for ax in range(3):
        n = max(2, int((x1-x0, y1-y0, h)[ax]/.09))
        bmesh.ops.subdivide_edges(bm, edges=[ed for ed in bm.edges if abs((ed.verts[0].co-ed.verts[1].co)[ax]) > .1], cuts=min(n, 90))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(M['hedge'])
    ob = bpy.data.objects.new(name, me); C['Site_INFERRED'].objects.link(ob)
    tx = bpy.data.textures.get('hedge') or bpy.data.textures.new('hedge', 'CLOUDS'); tx.noise_scale = .10
    dm = ob.modifiers.new('Leaves', 'DISPLACE'); dm.texture = tx; dm.strength = .14
hedge('Hedge_L', .3, -1.15, CX-2.3, -.45, .75); hedge('Hedge_R', CX+2.3, -1.15, W-.3, -.45, .75)
for i, y in enumerate((-4, -7.5, -11)):
    for s in (-1, 1): hedge(f'Topiary_{i}{"L" if s < 0 else "R"}', CX+s*2.4-.4, y-.4, CX+s*2.4+.4, y+.4, .95)

def tree(i, x, y, h):
    mb = MB(f'Tree_{i}', C['Site_INFERRED']); mb.lathe(x, y, [(.22, GROUND), (.14, h*.3), (.08, h*.6)], 'trunk', 10); mb.make()
    bm = bmesh.new(); rg = np.random.default_rng(i)
    for k in range(7):
        q = rg.uniform(-1, 1, 3); rad = h*rg.uniform(.17, .25)
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=rad, matrix=Matrix.Translation((x+q[0]*h*.17, y+q[1]*h*.17, h*.62+q[2]*h*.16)))
    me = bpy.data.meshes.new('Crown'); bm.to_mesh(me); bm.free(); me.materials.append(M['leaf'])
    ob = bpy.data.objects.new(f'Tree_{i}_Crown', me); C['Site_INFERRED'].objects.link(ob)
    tx = bpy.data.textures.get('crown') or bpy.data.textures.new('crown', 'CLOUDS'); tx.noise_scale = .45
    dm = ob.modifiers.new('Leaves', 'DISPLACE'); dm.texture = tx; dm.strength = .9
for i, (x, y, h) in enumerate([(-7, 9, 8), (-10, 17, 10), (-5, 24, 9), (3, 33, 10), (29, 8, 9), (33, 16, 10), (28, 25, 9), (17, 36, 11),
                               (-18, 28, 11), (40, 30, 12), (-20, 6, 10), (44, 8, 11), (-8, -27, 9), (4, -30, 10), (18, -29, 9), (30, -26, 10)]): tree(i, x, y, h)

# ------------------------------------------------------------------ loose furniture (not on the plan)
FU = C['Furniture_INFERRED']
def table(name, cx, cy, lx, ly, h=.75, m='door', rnd=False):
    mb = MB(name, FU)
    if rnd: mb.cyl(cx, cy, h-.04, h, lx/2, m, 48); mb.lathe(cx, cy, [(.3, 0), (.28, .04), (.06, .1), (.06, h-.04)], m)
    else:
        mb.box(cx-lx/2, cy-ly/2, h-.05, cx+lx/2, cy+ly/2, h, m)
        for sx in (-1, 1):
            for sy in (-1, 1): mb.box(cx+sx*(lx/2-.06)-.035, cy+sy*(ly/2-.06)-.035, 0, cx+sx*(lx/2-.06)+.035, cy+sy*(ly/2-.06)+.035, h-.05, m)
    mb.make(bevel=.006)
def place(o, x, y, r): o.location = (x, y, 0); o.rotation_euler.z = math.radians(r)
def chair(x, y, r, m='fabric'):                       # faces +y before rotation
    mb = MB('Chair', FU)
    for sx in (-1, 1):
        for sy, h in ((1, .42), (-1, .95)): mb.box(sx*.2-.02, sy*.2-.02, 0, sx*.2+.02, sy*.2+.02, h, 'door')
    mb.box(-.23, -.21, .42, .23, .23, .49, m); mb.box(-.19, -.215, .58, .19, -.185, .95, m); place(mb.make(bevel=.008), x, y, r)
def sofa(name, x, y, r, w=2.2, m='fabric'):
    mb = MB(name, FU); n = max(1, round((w-.4)/.8)); mb.box(-w/2, -.45, .1, w/2, .42, .3, m); mb.box(-w/2, -.45, .3, w/2, -.2, .82, m)
    for s in (-1, 1): mb.box(s*(w/2-.18), -.2, .3, s*w/2, .42, .6, m); [mb.box(s*(w/2-.1)-.025, q-.025, 0, s*(w/2-.1)+.025, q+.025, .1, 'door') for q in (-.38, .35)]
    for i in range(n):
        a = -w/2+.19+i*(w-.38)/n; mb.box(a, -.2, .3, a+(w-.38)/n-.01, .43, .46, m); mb.box(a+.02, -.2, .46, a+(w-.38)/n-.03, -.05, .86, m)
    place(mb.make(bevel=.035), x, y, r)
def rug(x0, y0, x1, y1, m='rug'): mb = MB('Rug', FU); mb.box(x0, y0, .001, x1, y1, .012, m); mb.make()
cx, cy = 19.05, 11.35; rug(cx-1.5, cy-2, cx+1.5, cy+2); table('Dining_Table', cx, cy, 1.1, 2.9)
for i in range(4):
    for s in (-1, 1): chair(cx+s*.72, cy-1.05+i*.7, 90*s, 'blue')
for s in (-1, 1): chair(cx, cy+s*1.65, 90+90*s, 'blue')
table('Breakfast_Table', 2.6, 16.3, 1.4, 1.4, rnd=True)
for k in range(5): a = 2*math.pi*k/5+.3; chair(2.6+.9*math.cos(a), 16.3+.9*math.sin(a), math.degrees(a)+90)
table('Tea_Table', 19.05, 16.4, .9, .9, .5, rnd=True)
for k in range(4): a = math.pi/2*k+math.pi/4; sofa('Tea_Chair', 19.05+1.35*math.cos(a), 16.4+1.35*math.sin(a), math.degrees(a)+90, .85, 'blue')
rug(10.6, 9.5, 14.9, 13.0); table('Family_Coffee_Table', 12.75, 11.3, 1.3, .8, .4)
sofa('Family_Sofa_S', 12.75, 9.85, 0, 2.6); sofa('Family_Sofa_E', 14.75, 11.4, 90, 2.0); sofa('Family_Armchair', 10.75, 11.4, -90, .95, 'blue')
for k in range(3): 
    mb = MB('Stool', FU); mb.lathe(0, 0, [(.17, 0), (.03, .03), (.03, .6), (.17, .62), (.17, .67)], 'door'); place(mb.make(), X(409)+.3, Y(490)+k*.7+.15, 0)
rug(16.9, 2.4, 20.3, 5.6); table('Salon_Coffee_Table', 18.7, 4.0, .8, 1.3, .4)
sofa('Salon_Sofa_N', 18.7, 5.65, 180, 2.3); sofa('Salon_Sofa_S', 18.7, 2.3, 0, 2.3); sofa('Salon_Armchair', 16.9, 4.0, -90, .95, 'blue')
table('Hall_Table', 11.7, 6.5, 1.2, 1.2, rnd=True)
va = MB('Vase', FU); va.lathe(11.7, 6.5, [(.07, .75), (.15, .9), (.12, 1.05), (.05, 1.12), (.08, 1.18)], 'blue', 32); va.make()
table('Hall_Console', 13.0, 8.13, 1.2, .38, .85)

# ------------------------------------------------------------------ lights + sky
def light(name, kind, loc, energy, size=1, rot=None, col=(1, .86, .70)):
    l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = col
    o = bpy.data.objects.new(name, l); o.location = loc; C['Lights'].objects.link(o)
    if kind == 'AREA': l.size = size; o.visible_camera = False; o.visible_glossy = False
    if rot: o.rotation_euler = [math.radians(r) for r in rot]
    return o
s = light('Sun', 'SUN', (0, -10, 30), 3.6, rot=(52, 0, -38), col=(1, .93, .82)); s.data.angle = math.radians(1)
for n, x, y, e in (('Family_1', 8.5, 11.2, 60), ('Family_2', 13, 11.2, 60), ('Dining', 19, 11.3, 60), ('Breakfast', 2.6, 16.3, 40),
                   ('Tea', 19, 16.4, 40), ('Salon', 18.3, 4, 80), ('Kitchen', 3.2, 2.8, 70), ('Lobby', 10.65, 1.6, 25), ('Guest', 12.9, 1.6, 20),
                   ('Serving', 7.7, 1.6, 25), ('Maid', 2.2, 11.1, 30), ('Laundry', 1.8, 6.4, 25)):
    light('Lamp_' + n, 'AREA', (x, y, 2.78 if n != 'Lobby' else 2.75), e, .8)
light('Lamp_Hall', 'AREA', (10.6, 5.75, 6.3), 160, 2.5)
wd = bpy.data.worlds.new('Sky'); scene.world = wd; wd.use_nodes = True; nt = wd.node_tree
bg = next(n for n in nt.nodes if n.type == 'BACKGROUND'); bg.inputs[1].default_value = .75
tc = nt.nodes.new('ShaderNodeTexCoord'); sx = nt.nodes.new('ShaderNodeSeparateXYZ'); cr = nt.nodes.new('ShaderNodeValToRGB')
cr.color_ramp.elements[0].color = (.62, .76, .92, 1); cr.color_ramp.elements[1].color = (.10, .27, .66, 1); cr.color_ramp.elements[1].position = .55
nt.links.new(tc.outputs['Generated'], sx.inputs[0]); nt.links.new(sx.outputs[2], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])

# ------------------------------------------------------------------ cameras
def cam(name, loc, target, lens=35, ortho=None):
    c = bpy.data.cameras.new(name); c.lens = lens; c.clip_end = 500; c.clip_start = .05
    o = bpy.data.objects.new(name, c); C['Cameras'].objects.link(o); o.location = loc
    if ortho: c.type = 'ORTHO'; c.ortho_scale = ortho
    else: o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
scene.camera = cam('Cam_Front', (1.5, -19.5, 2.6), (10.9, 3, 2.9), 30)
cam('Cam_Rear', (22.5, 33.5, 9.5), (10.6, 12, 1.6), 35)
cam('Cam_Cutaway', (17.5, -13, 23), (11.0, 8.2, 0), 34)
cam('Cam_Plan', (10.95, 8.6, 40), None, ortho=24.5)
cam('Cam_Hall', (14.5, 3.75, 1.65), (8.2, 5.3, 2.1), 19)
cam('Cam_Family', (16.1, 9.0, 1.6), (8.0, 11.9, 1.25), 20)
cam('Cam_Salon', (15.5, .75, 1.6), (19.6, 5.2, 1.2), 20)

scene.render.engine = 'CYCLES'; scene.cycles.samples = 128; scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
C['Room_Labels'].hide_render = True; C['Room_Labels'].hide_viewport = True

if __name__ == '__main__':
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'house.blend'), compress=True)
    print('saved house.blend,', len(bpy.data.objects), 'objects')
