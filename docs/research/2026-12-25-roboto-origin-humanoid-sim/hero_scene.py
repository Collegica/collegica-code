"""The paper humanoid on the cover: an original scene, modelled from simple shapes and
rendered with Blender's Cycles on a CPU. It is not RoboParty's robot.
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
# walks along +x. y is sideways. side pivots are discs facing y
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
DZ=.19
def pol(p,L,deg): r=math.radians(deg); return (p[0]+L*math.sin(r),p[1]-L*math.cos(r))
hip=(0,1.62-DZ)
def leg(y,th,kn,foot,mU,mL,out):
    k=pol(hip,.72,th); a=pol(k,.70,th-kn)
    limb(hip,k,.17,.135,.17,mU,y); limb(k,a,.125,.085,.13,mL,y+out*.02)
    for p,r in((hip,.10),(k,.085),(a,.055)): disc((p[0],y+out*.10,p[1]),r,.07,AMBER)
    r=math.radians(foot); c=(a[0]+.11*math.cos(r)+.07*math.sin(r),a[1]+.11*math.sin(r)-.09*math.cos(r))
    box((c[0],y,c[1]),(.46,.24,.10),CREAM,(0,-r,0),.03); return a
near,far=-.24,.24
print(leg(near,27,3,14,TEAL,NAVY,-1), leg(far,-14,36,-34,TEAL,NAVY,1))
import builtins
_b,_d,_l=box,disc,limb
box=lambda c,*k,**q:_b((c[0],c[1],c[2]-DZ),*k,**q)
disc=lambda c,*k,**q:_d((c[0],c[1],c[2]-DZ),*k,**q)
limb=lambda a,b,*k,**q:_l((a[0],a[1]-DZ),(b[0],b[1]-DZ),*k,**q)
# hips, torso, head
box((0,0,1.70),(.34,.36,.24),NAVY,bev=.04)
disc((0.02,0,1.86),.13,.14,AMBER,(0,0,0))
lean=math.radians(5)
box((.06,0,2.25),(.44,.66,.66),CREAM,(0,lean,0),.06)
box((.285,0,2.28),(.03,.40,.34),NAVY,(0,lean,0),.012)
for i,(dy,dz) in enumerate([(-.1,.09),(0,.09),(.1,.09),(-.1,0),(-.1,-.09),(0,-.09),(.1,-.09)]):
    disc((.308-dz*.0+dz*math.tan(lean),dy,2.28+dz),.028,.012,CREAM,(0,math.pi/2+lean,0),32)
disc((.09,0,2.63),.10,.12,AMBER,(0,0,0))
box((.13,0,2.89),(.42,.46,.40),TEAL,(0,lean,0),.09)
box((.345,0,2.90),(.03,.36,.15),NAVY,(0,lean,0),.012)
for dy in(-.09,.09): disc((.364,dy,2.90),.034,.012,CREAM,(0,math.pi/2+lean,0),32)
def arm(y,sh,el,out):
    s=(.07,2.45); e=pol(s,.46,sh); h=pol(e,.42,sh+el)
    limb(s,e,.115,.09,.13,NAVY,y); limb(e,h,.085,.065,.11,TEAL,y+out*.01)
    for p,r in((s,.075),(e,.06)): disc((p[0],y+out*.08,p[1]),r,.05,AMBER)
    disc((h[0],y,h[1]),.095,.12,CREAM)
arm(near-.20,-30,38,-1); arm(far+.20,26,48,1)
box,disc,limb=_b,_d,_l
# stage: paper plinth steps, footprints, hills
box((.15,.05,-.09),(4.3,1.9,.18),CREAM,bev=.02); box((.15,.05,-.27),(4.6,2.2,.18),NAVY,bev=.02)
g=box((0,0,-.41),(60,60,.10),PAPER,bev=0); g.is_shadow_catcher=True; sc.render.film_transparent=True
for i,x in enumerate((-.95,-1.45,-1.95)): disc((x,near if i%2==0 else far,.004),.12,.012,SAND,(0,0,0)); 
def hill(x,y,r,m,sq=1,z=-.36):
    n=48; v=[(x+r*math.cos(math.pi*i/n),y,z+sq*r*math.sin(math.pi*i/n)) for i in range(n+1)]; k=len(v)
    v+= [(p[0],p[1]+.06,p[2]) for p in v]; f=[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k)]
    me=bpy.data.meshes.new('h'); me.from_pydata(v,[],f); me.update(); o=bpy.data.objects.new('h',me); sc.collection.objects.link(o); finish(o,m,.012)
hill(-.95,2.0,1.35,AMBER); hill(1.35,2.4,1.55,SAND,1.05); hill(-2.0,1.7,.8,TEAL); hill(2.35,1.7,.85,TEAL)
hill(2.35,-1.55,.42,AMBER,.8); hill(2.8,-1.75,.36,TEAL,.8)
# camera & light
cd=bpy.data.cameras.new('c'); cam=bpy.data.objects.new('c',cd); sc.collection.objects.link(cam); sc.camera=cam
tgt=Vector((-1.62,0,1.16)); cam.location=tgt+Vector((5.2,-11,3.2)); cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Y').to_euler(); cd.type='ORTHO'; cd.ortho_scale=7.3
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=srgb('#FFF8EA'); w.node_tree.nodes['Background'].inputs[1].default_value=.75
def area(loc,size,e):
    l=bpy.data.lights.new('a','AREA'); l.energy=e; l.size=size; o=bpy.data.objects.new('a',l); o.location=loc; o.rotation_euler=(Vector((0,0,1))-Vector(loc)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
area((-5,-6,8),3,1100)
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=S; sc.cycles.use_denoising=True
sc.view_settings.view_transform='Standard'
sc.render.resolution_x,sc.render.resolution_y=W,H; sc.render.filepath=out; bpy.ops.render.render(write_still=True)
