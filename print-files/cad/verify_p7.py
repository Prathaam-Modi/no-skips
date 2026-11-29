import numpy as np, trimesh, math
import manifold3d as m3d
from manifold3d import Manifold
import build_p7_dice as B

die = B.build_die()
print("bbox mm", np.round(die.bounds[1]-die.bounds[0],3), "z range", np.round(die.bounds[:,2],3))

# ---- per-face removed volume (analytic and from the mesh) -------------------
K = {n: n*B.cap_volume(B.a_of(n)) for n in range(1,7)}
print("\nface  pips  dia mm  depth mm  removed mm3 (analytic)")
for n in range(1,7):
    a=B.a_of(n); d,_=B.cap_geom(a)
    print(f"  {n}    {n}    {2*a:5.2f}    {d:5.2f}     {K[n]:6.2f}")
print("spread of removed volume across faces: %.4f mm3" % (max(K.values())-min(K.values())))

ch = B.chamfered_cube()
ch_tm = ch.to_mesh()
ch_vol = trimesh.Trimesh(np.array(ch_tm.vert_properties[:,:3],float), np.array(ch_tm.tri_verts,int)).volume
removed_mesh = ch_vol - die.volume
print("chamfered cube vol %.2f, die vol %.2f, removed (mesh) %.2f vs analytic %.2f" %
      (ch_vol, die.volume, removed_mesh, sum(K.values())))

# ---- centre of mass vs a conventional die with the same-size round pips -----
c = die.center_mass - np.array([0,0,B.H])
print("\nCoM offset from geometric centre (mm): [%.4f %.4f %.4f]  |%.4f|" % (*c, np.linalg.norm(c)))

def conventional(a=1.75):
    d=B.T*a; R=(a*a+d*d)/(2*d)
    cut=[]
    for n,(nrm,u,v) in B.FACES.items():
        nrm,u,v=map(np.array,(nrm,u,v))
        for (pu,pv) in B.pip_layout(n):
            cut.append(Manifold.sphere(R,B.SEG).translate(tuple(nrm*(B.H+R-d)+u*pu+v*pv)))
    m=(B.chamfered_cube()-Manifold.batch_boolean(cut,m3d.OpType.Add)).to_mesh()
    t=trimesh.Trimesh(np.array(m.vert_properties[:,:3],float),np.array(m.tri_verts,int))
    return t
conv=conventional()
cc=conv.center_mass
print("conventional die (all pips 3.5 mm): CoM offset %.4f mm  -> %.1fx more off-centre" %
      (np.linalg.norm(cc), np.linalg.norm(cc)/max(np.linalg.norm(c),1e-9)))

# ---- mass and layout --------------------------------------------------------
rho=1.24
print("\nmass per die: %.2f g  (PLA 1.24 g/cm3)" % (die.volume/1000*rho))

# ---- minimum pip-to-edge margin (distance from pip rim to the start of the bevel)
usable=B.H-B.BEVEL
worst=min(usable-(max(abs(pu),abs(pv))+B.a_of(n)) for n in range(1,7) for pu,pv in B.pip_layout(n))
print("min pip rim margin to bevel start: %.2f mm" % worst)
gap=min(
  min(math.dist(p,q)-2*B.a_of(n) for i,p in enumerate(B.pip_layout(n)) for q in B.pip_layout(n)[i+1:])
  for n in range(2,7))
print("min gap between neighbouring pips: %.2f mm" % gap)

# ---- overhang audit (print orientation as built: 6 face on the bed) ---------
nz=die.face_normals[:,2]; area=die.area_faces; zc=die.triangles_center[:,2]
ang=np.degrees(np.arcsin(np.clip(-nz,-1,1)))      # 0 = vertical wall, 90 = flat ceiling
down=(nz<-1e-6)
on_bed=(zc<1e-3)
print("\noverhang audit (downward faces, angle from vertical):")
for lo,hi,lab in [(0,30,"<30"),(30,40,"30-40"),(40,46,"40-46"),(46,60,"46-60"),(60,91,">60")]:
    sel=down&~on_bed&(ang>=lo)&(ang<hi)
    print(f"  {lab:>6} deg : {area[sel].sum():7.3f} mm2")
bed_dimple=down&~on_bed&(zc<B.cap_geom(B.a_of(6))[0]+0.05)
print("  of which inside the bed-face dimples (z<%.2f): %.3f mm2, max %.1f deg" %
      (B.cap_geom(B.a_of(6))[0]+0.05, area[bed_dimple].sum(), ang[bed_dimple].max()))
side=down&~on_bed&~bed_dimple
print("  everything else downward: max %.1f deg (bottom bevel is 45)" % ang[side].max())

# layer step of the bed dimple dome at 0.12 and 0.20 layers (rim slope)
a=B.a_of(6); d,R=B.cap_geom(a); alpha=math.degrees(math.asin(a/R))
for lh in (0.08,0.12,0.20):
    print("  bed dimple rim: layer %.2f mm steps inward %.2f mm per layer (nozzle line 0.42)" % (lh, lh/math.tan(math.radians(alpha))))
print("  largest bridge closing a bed dimple at 0.12 layers: %.2f mm wide" % (2*math.sqrt(2*R*0.12)))
