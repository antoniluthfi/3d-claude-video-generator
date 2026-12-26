"""A real Earth for shot scripts: ball, cube, or anything in between (runs inside Blender).

Needs a world map in equirectangular projection (2:1, centred on 0 degrees longitude). NASA Blue Marble
is public domain; ask the user before downloading it, and keep it in <project>/assets/bluemarble.jpg:

    https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography-bathymetry/april/world.topo.bathy.200404.3x5400x2700.jpg

(5400 x 2700, about 2.5 MB. The older eoimages.gsfc.nasa.gov host did not answer.)

    import earth
    obj, round_key, material = earth.planet(map_path)     # half-size 1 cube at the origin
    round_key.value = 1.0                                 # 1 = ball of equal volume, 0 = cube

To draw something over the continents (flooding, lava, ice), take map_color(...) and mix it in your own
material, or edit the returned material: the colour feeding Principled "Base Color" is the map.

Which longitude faces the camera: visible longitude = camera azimuth + map_turn - object z rotation.
The default 160 puts Indonesia and Asia in front of a camera at azimuth -50. To show other continents
turn the planet, not the camera, so the lit side stays in view. Add a weak sun from the camera side,
or oceans on the shaded faces go black.
"""
import math

import bmesh
import bpy


def map_color(nodes, links, vector, map_path, map_turn=160, gamma=0.68):
    """Colour socket of the world map seen along `vector` (a direction from the planet's centre)."""
    turn = nodes.new("ShaderNodeVectorRotate")
    turn.rotation_type = "Z_AXIS"
    turn.inputs["Angle"].default_value = math.radians(map_turn)
    links.new(vector, turn.inputs["Vector"])
    flip = nodes.new("ShaderNodeVectorMath")  # an environment map is drawn for viewing from inside
    flip.operation = "MULTIPLY"
    flip.inputs[1].default_value = (1, -1, 1)
    links.new(turn.outputs[0], flip.inputs[0])
    image = nodes.new("ShaderNodeTexEnvironment")  # no seam at the date line, unlike atan2 UVs
    image.image = bpy.data.images.load(map_path, check_existing=True)
    links.new(flip.outputs[0], image.inputs["Vector"])
    bright = nodes.new("ShaderNodeGamma")
    bright.inputs["Gamma"].default_value = gamma
    links.new(image.outputs["Color"], bright.inputs["Color"])
    return bright.outputs[0]


def material(map_path, map_turn=160):
    m = bpy.data.materials.new("earth")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.65
    centred = nodes.new("ShaderNodeVectorMath")  # Generated 0..1 -> -1..1; stays put under shape keys
    centred.operation = "MULTIPLY_ADD"
    centred.inputs[1].default_value = (2, 2, 2)
    centred.inputs[2].default_value = (-1, -1, -1)
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Generated"], centred.inputs[0])
    links.new(map_color(nodes, links, centred.outputs[0], map_path, map_turn), bsdf.inputs["Base Color"])
    return m


def planet(map_path, cuts=90, map_turn=160):
    """(object, 'round' shape key, material)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("earth")
    bm.to_mesh(me)
    bm.free()
    mat = material(map_path, map_turn)
    me.materials.append(mat)
    obj = bpy.data.objects.new("earth", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.shape_key_add(name="Basis")
    key = obj.shape_key_add(name="round")
    radius = 2 / (4 * math.pi / 3) ** (1 / 3)
    for i, v in enumerate(me.vertices):
        key.data[i].co = v.co.normalized() * radius
    for poly in me.polygons:  # smooth for the ball; the sharp angle keeps the cube's edges crisp
        poly.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(40))
    return obj, key, mat
