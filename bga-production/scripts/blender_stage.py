"""Blender 4.3+. Bake shot cameras, optionally bind pulses, render selected frames on CPU."""
import bpy,sys,json,csv,math,time
from pathlib import Path
from mathutils import Vector,Matrix

cfg,run,mode=sys.argv[sys.argv.index("--")+1:]
cfg=json.loads(Path(cfg).read_text(encoding="utf8"))
run=Path(run).resolve()
scene=bpy.context.scene
fps=cfg["fps"]
n=cfg["frames"]
if cfg.get("demo"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("Studio")
    scene.world.color=(.018,.031,.04)
    def material(name,rgb):
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(*rgb,1)
        return m
    porcelain=material("Porcelain",(.51,.73,.65))
    accent=material("Marker",(.91,.24,.055))
    for i in range(6):
        bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=6,major_radius=1+i*.14,minor_radius=.08,location=(0,i*.48,0),rotation=(math.pi/2,0,i*.21))
        ob=bpy.context.object
        ob.data.materials.append(porcelain)
        ob.keyframe_insert(data_path="rotation_euler",frame=1)
        ob.rotation_euler.z+=.52
        ob.keyframe_insert(data_path="rotation_euler",frame=n)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.42)
    bpy.context.object.data.materials.append(accent)
    for name,a,b in [("Camera",(-1,-6,1.4),(0,-5,.5)),("Side",(4,-3,1),(3,-2,.5))]:
        bpy.ops.object.camera_add()
        obj=bpy.context.object
        obj.name=name
        obj.data.lens=36
        for frame,pos in [(1,a),(n,b)]:
            obj.location=pos
            obj.rotation_euler=(Vector((0,.4,0))-obj.location).to_track_quat("-Z","Y").to_euler()
            obj.keyframe_insert(data_path="location",frame=frame)
            obj.keyframe_insert(data_path="rotation_euler",frame=frame)
    bpy.ops.object.light_add(type="AREA",location=(2,-2,4))
    lamp=bpy.context.object
    lamp.name="Key"
    lamp.data.energy=550
    lamp.data.size=4
    lamp.rotation_euler=(-lamp.location).to_track_quat("-Z","Y").to_euler()
    lamp.data.keyframe_insert(data_path="energy",frame=1)
    lamp.data.energy=800
    lamp.data.keyframe_insert(data_path="energy",frame=n)
# Author new camera tracks on the derived scene. Leave the input cameras intact.
created={}
for pose in cfg.get("poses",[]):
    name=pose["camera"]
    if name not in created:
        if name in scene.objects:raise ValueError("Choose a new rig name for "+name)
        cam=bpy.data.objects.new(name,bpy.data.cameras.new(name))
        scene.collection.objects.link(cam)
        created[name]=cam
    cam=created[name]
    i=round(float(pose["second"])*fps)+1
    if not 1<=i<=n:raise ValueError("Camera key outside the clip")
    cam.location=Vector(tuple(float(pose[k]) for k in ("x","y","z")))
    target=Vector(tuple(float(pose[k]) for k in ("aim_x","aim_y","aim_z")))
    if (target-cam.location).length<.001:raise ValueError("Camera inside target")
    R=(target-cam.location).to_track_quat("-Z","Y").to_matrix()
    R=R@Matrix.Rotation(math.radians(float(pose["roll_deg"])),3,"Z")
    cam.rotation_euler=R.to_euler("XYZ",cam.rotation_euler)
    cam.data.lens=float(pose["lens_mm"])
    cam.keyframe_insert(data_path="location",frame=i)
    cam.keyframe_insert(data_path="rotation_euler",frame=i)
    cam.data.keyframe_insert(data_path="lens",frame=i)
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=cfg["samples"]
scene.cycles.use_denoising=cfg.get("denoise",False)
scene.render.resolution_x=cfg["width"]
scene.render.resolution_y=cfg["height"]
scene.render.resolution_percentage=100
scene.render.fps=fps
scene.render.fps_base=1
scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
scene.frame_start=1
scene.frame_end=n
scene.render.use_sequencer=False
scene.render.image_settings.file_format="PNG"
scene.render.image_settings.color_mode="RGB"
scene.render.image_settings.color_depth="8"
# Replace camera bindings only in this derived copy. Preserve unrelated timeline labels.
for m in list(scene.timeline_markers):
    if m.camera: scene.timeline_markers.remove(m)
for row in cfg["shots"]:
    camera=scene.objects.get(row["camera"])
    if camera is None or camera.type!="CAMERA":raise ValueError("Missing camera "+row["camera"])
    marker=scene.timeline_markers.new(row["event"],frame=row["frame"])
    marker.camera=camera
if cfg.get("pulse_light"):
    lamp=scene.objects[cfg["pulse_light"]].data
    base=lamp.energy
    with open(cfg["pulse"],encoding="utf8") as fh:
        for row in csv.DictReader(fh):
            lamp.energy=base*(1+cfg.get("pulse_gain",.12)*min(float(row["transient"]),1))
            lamp.keyframe_insert(data_path="energy",frame=int(row["frame1"]))
scene.frame_set(1)
scene.camera=scene.objects[cfg["shots"][0]["camera"]]
bpy.context.preferences.filepaths.save_version=0
if mode=="bake":
    bpy.ops.wm.save_as_mainfile(filepath=str(run/"timeline.blend"),relative_remap=True)
else:
    scene.render.use_persistent_data=True
    for i in cfg["frame_list"]:
        path=run/f"{i:08d}.png"
        scene.frame_set(i)
        shot=next(s for s in reversed(cfg["shots"]) if s["frame"]<=i)
        scene.camera=scene.objects[shot["camera"]]
        scene.render.filepath=str(run/f"temp-{i:08d}.png")
        start=time.monotonic()
        status=bpy.ops.render.render(write_still=True)
        if "FINISHED" not in status:raise RuntimeError("Render did not finish")
        Path(scene.render.filepath).replace(path)
        with (run/"render.csv").open("a",newline="",encoding="utf8") as f:
            csv.writer(f).writerow([i,scene.camera.name,round(time.monotonic()-start,5)])

