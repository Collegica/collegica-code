"""The paper duck on the cover: an original scene, modelled from simple shapes and rendered
with Blender's Cycles on a CPU. It is not Pollen Robotics' robot. Helpers are shared with the
humanoid lesson's cover.
Usage: python hero_scene.py OUT_PNG WIDTH HEIGHT SAMPLES (needs `pip install bpy`)"""
import bpy, math, sys, random
from mathutils import Vector
out, W, H, S = sys.argv[-4], int(sys.argv[-3]), int(sys.argv[-2]), int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def srgb(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return [x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in c]+[1]
def mat(name, hexc, bump=.35):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value=.95
    try: b.inputs['Specular IOR Level'].default_value=.1
    except KeyError: pass
    tc=nt.nodes.new('ShaderNodeTexCoord')
    n1=nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value=38; n1.inputs['Detail'].default_value=8
    nt.links.new(tc.outputs['Object'],n1.inputs['Vector'])
    mix=nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=.22
    mix.inputs[1].default_value=srgb(hexc); nt.links.new(n1.outputs[0],mix.inputs[2]); nt.links.new(mix.outputs[0],b.inputs['Base Color'])
    bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=bump; bp.inputs['Distance'].default_value=.01
    nt.links.new(n1.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m
CREAM,NAVY,TEAL,AMBER,PAPER,SAND=[mat(*a) for a in (('cream','#EFE4CC'),('navy','#2A3560'),('teal','#5B8F88'),('amber','#C98A2B'),('paper','#F6F1E6',.2),('sand','#DCCDB0'))]
def finish(o,m,bev=.02):
    o.data.materials.append(m)
    if bev:
        b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=2; b.limit_method='ANGLE'
    return o
def box(c,size,m,rot=(0,0,0),bev=.02):
    bpy.ops.mesh.primitive_cube_add(size=1,location=c,rotation=rot); o=bpy.context.object; o.scale=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return finish(o,m,bev)
def disc(c,r,d,m,rot=(math.pi/2,0,0),n=64):
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d,vertices=n,location=c,rotation=rot); return finish(bpy.context.object,m,.008)
def limb(a,b,w0,w1,d,m,y):
    """flat paper capsule from a to b in the xz plane, tapered, thickness d"""
    a,b=Vector(a),Vector(b); t=(b-a); L=t.length; ang=math.atan2(t.y,t.x)
    pts=[]; n=20
    for i in range(n+1):
        th=ang+math.pi/2+math.pi*i/n; pts.append((a.x+w0*math.cos(th),a.y+w0*math.sin(th)))
    for i in range(n+1):
        th=ang-math.pi/2+math.pi*i/n; pts.append((b.x+w1*math.cos(th),b.y+w1*math.sin(th)))
    v=[(p[0],y-d/2,p[1]) for p in pts]+[(p[0],y+d/2,p[1]) for p in pts]; k=len(pts)
    f=[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k)]
    me=bpy.data.meshes.new('l'); me.from_pydata(v,[],f); me.update(); o=bpy.data.objects.new('l',me); sc.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False)
    return finish(o,m,.012)
def hill(x,y,r,m,sq=1,z=-.36):
    n=48; v=[(x+r*math.cos(math.pi*i/n),y,z+sq*r*math.sin(math.pi*i/n)) for i in range(n+1)]; k=len(v)
    v+= [(p[0],p[1]+.06,p[2]) for p in v]; f=[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k)]
    me=bpy.data.meshes.new('h'); me.from_pydata(v,[],f); me.update(); o=bpy.data.objects.new('h',me); sc.collection.objects.link(o); finish(o,m,.012)

# the duck walks along +x, out of an open box
def ball(c,size,m,rot=(0,0,0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=1,location=c,rotation=rot); o=bpy.context.object
    o.scale=size; bpy.ops.object.shade_smooth(); return finish(o,m,0)
def pol(p,L,deg): r=math.radians(deg); return (p[0]+L*math.sin(r),p[1]-L*math.cos(r))
hip=(0,1.02)
def leg(y,th,kn,foot,out):
    k=pol(hip,.46,th); a=pol(k,.44,th-kn)
    limb(hip,k,.13,.10,.14,NAVY,y); limb(k,a,.095,.065,.11,NAVY,y+out*.02)
    for p,r in((hip,.085),(k,.07),(a,.05)): disc((p[0],y+out*.09,p[1]),r,.06,AMBER)
    r=math.radians(foot); c=(a[0]+.14*math.cos(r)+.05*math.sin(r),a[1]+.14*math.sin(r)-.07*math.cos(r))
    for t,s in((-14,-1),(0,0),(14,1)):  # three paper toes
        box((c[0]+.04*(s==0),y+s*.085,c[1]),(.40,.10,.07),AMBER,(0,-r,math.radians(t)),.025)
leg(-.22,30,14,10,-1); leg(.22,-16,34,-30,1)
box((-.06,0,1.42),(.98,.70,.62),CREAM,(0,math.radians(-8),0),.16)
box((-.66,0,1.62),(.34,.40,.12),CREAM,(0,math.radians(38),0),.05)
limb((-.32,1.50),(.18,1.36),.17,.09,.05,TEAL,-.39); disc((-.30,-.43,1.50),.05,.03,AMBER)
limb((.26,1.62),(.40,2.14),.15,.12,.20,TEAL,0)
for p in((.26,1.62),(.40,2.14)): disc((p[0],-.12,p[1]),.075,.06,AMBER)
box((.52,0,2.36),(.66,.54,.46),CREAM,(0,math.radians(4),0),.13)
box((.96,0,2.27),(.40,.40,.075),AMBER,(0,math.radians(7),0),.03); box((.92,0,2.17),(.32,.34,.055),AMBER,(0,math.radians(20),0),.025)
disc((.62,-.275,2.43),.075,.03,NAVY); disc((.64,-.295,2.45),.024,.02,CREAM)
for o in list(sc.objects): o.location.z-=.085  # onto its near foot
# the open box behind it, with a shape cut out and missing
bx,bz=-1.75,.42
box((bx,.02,.04),(1.15,1.15,.06),SAND,bev=.01)
for y in(-.55,.59): box((bx,y,bz),(1.15,.05,.80),SAND,bev=.01)
box((bx-.55,.02,bz),(.05,1.15,.80),SAND,bev=.01)
box((bx+.80,.02,.05),(.62,1.10,.05),SAND,(0,math.radians(3),0),.01)
box((bx,.84,.78),(1.15,.55,.05),SAND,(math.radians(-28),0,0),.01)
# flat parts on its side: three real, one only an outline
for i,(x,z,m) in enumerate(((-2.08,.56,TEAL),(-1.74,.56,NAVY),(-1.40,.56,AMBER))): box((x,-.59,z),(.24,.03,.24),m,bev=.02)
for x in(-2.08,-1.74,-1.40):
    for dx,dz,w,h in((0,.115,.25,.02),(0,-.115,.25,.02),(.115,0,.02,.25),(-.115,0,.02,.25)): box((x+dx,-.585,.24+dz),(w,.02,h),NAVY,bev=0)
box((.15,.05,-.09),(4.9,2.3,.18),CREAM,bev=.02); box((.15,.05,-.27),(5.2,2.6,.18),NAVY,bev=.02)
g=box((0,0,-.41),(60,60,.10),PAPER,bev=0); g.is_shadow_catcher=True; sc.render.film_transparent=True
hill(-1.5,2.1,1.25,TEAL); hill(1.0,2.4,1.45,SAND,1.05); hill(1.95,1.8,.8,AMBER); hill(2.45,-1.75,.36,TEAL,.8)
cd=bpy.data.cameras.new('c'); cam=bpy.data.objects.new('c',cd); sc.collection.objects.link(cam); sc.camera=cam
tgt=Vector((-1.75,0,1.12)); cam.location=tgt+Vector((4.4,-11,3.0)); cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Y').to_euler(); cd.type='ORTHO'; cd.ortho_scale=8.6
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=srgb('#FFF8EA'); w.node_tree.nodes['Background'].inputs[1].default_value=.75
def area(loc,size,e):
    l=bpy.data.lights.new('a','AREA'); l.energy=e; l.size=size; o=bpy.data.objects.new('a',l); o.location=loc; o.rotation_euler=(Vector((0,0,1))-Vector(loc)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
area((-5,-6,8),3,1100)
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=S; sc.cycles.use_denoising=True
sc.view_settings.view_transform='Standard'
sc.render.resolution_x,sc.render.resolution_y=W,H; sc.render.filepath=out; bpy.ops.render.render(write_still=True)
