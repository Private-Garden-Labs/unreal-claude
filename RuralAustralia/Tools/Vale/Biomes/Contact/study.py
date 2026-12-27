"""An orthographic ISM fixture for detecting pressure response and perch separation."""
from math import dist
import unreal as u

from . import author, pressure, probe
from ..Botany import plants, regrowth, sward
from ..Botany.author import CLIMATE
from ..Botany.check_aquatic import camera, capture
from ..Flight import insects


V, R = u.Vector, u.Rotator
REST = (pressure.OFF,)*7


def slot(point, index=0):
    touches = list(REST)
    touches[index] = point
    return tuple(touches)


def compare(a, b, width, threshold=32):
    count = x = y = 0
    for i, (p, q) in enumerate(zip(a, b, strict=True)):
        if abs(p.r-q.r)+abs(p.g-q.g)+abs(p.b-q.b) >= threshold:
            count += 1
            x += i%width
            y += i//width
    return dict(pixels=count, centre_px=[round(v/max(1,count), 3) for v in (x,y)])


def centre(pixels, width, height, size):
    count = x = y = 0
    for i, p in enumerate(pixels):
        if p.r+p.g+p.b > 42:
            count += 1
            x += i%width+.5-width*.5
            y += height*.5-i//width-.5
    assert count > 36, count
    return [v*size/(width*count) for v in (x,y)]


class Fixture:
    def __init__(self):
        self.world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
        self.sensor = camera(self.world, 220., 27.)
        self.climate = author.load(CLIMATE)
        self.field = author.collection(False)
        self.meadow, self.flight = [u.MaterialLibrary.create_dynamic_material_instance(
            self.world, author.load(author.STUDIES[k])) for k in (plants.MATERIAL, insects.MATERIAL)]
        self.meadow.set_scalar_parameter_value("Breeze", 0.)
        self.flight.set_scalar_parameter_value("StudySeconds", 0.)
        self.groups = []
        self.last = (pressure.OFF,)*8
        self.original = [(c,k,u.MaterialLibrary.get_vector_parameter_value(self.world,c,k))
                         for c, names in ((self.climate, ("Weather","Harvest","Watershed")),
                                          (self.field, pressure.PARAMETERS)) for k in names]

    def set(self, field, key, value):
        lib = u.MaterialLibrary
        encoded = u.LinearColor(*value)
        lib.set_vector_parameter_value(self.world, field, key, encoded)
        assert lib.get_vector_parameter_value(self.world, field, key) == encoded

    def close(self):
        for field, key, value in self.original:
            u.MaterialLibrary.set_vector_parameter_value(self.world, field, key, value)

    def series(self, size, centre_z, width, height, centre_y=0.):
        for group in self.groups:
            group.set_visibility(False, True)
        self.size, self.width, self.height = size, width, height
        self.sensor.set_editor_property("ortho_width", size)
        self.sensor.get_owner().set_actor_location(V(-360., centre_y, centre_z), False, True)
        self.last = (pressure.OFF,)*8

    def plant(self, mesh, point=(0.,0.,0.), yaw=0., z_scale=1., flex=None):
        pose = u.Transform(V(*point), R(0.,0.,yaw), V(1.,1.,z_scale))
        group = u.ValeEditorTasks.make_group(self.world, author.load(mesh), [pose], 1900, False)
        group.set_editor_property("forced_lod_model", 1)
        group.set_cast_shadow(False)
        if flex is not None:
            group.set_num_custom_data_floats(2)
            assert group.set_custom_data_value(0, 0, .05, False)
            assert group.set_custom_data_value(0, 1, flex, True)
        group.set_material(0,self.meadow if flex is None else self.flight)
        self.groups.append(group)
        return group

    def frame(self, name, touches=REST, frost=0.):
        self.set(self.climate,"Weather", (0., .18, 0., .02))
        self.set(self.climate,"Watershed", (3., 12., .38, .08))
        self.set(self.climate,"Harvest", (.88, .05, frost, 1.))
        current = (probe.gate(touches), *touches)
        for k, v in zip(pressure.PARAMETERS, current+self.last, strict=True):
            self.set(self.field,k,v)
        self.last = current
        u.SystemLibrary.execute_console_command(self.world,"Editor.AsyncAssetCompilationFinishAll")
        return capture(self.world, self.sensor, "Pressure_"+name, self.width, self.height)

    def meadow_sequence(self):
        self.series(193., 29., 948, 396)
        self.plant(sward.path("Bent"))
        rest = self.frame("Meadow_Rest")
        assert sum(p.r+p.g+p.b>42 for p in rest)>1200
        data = {}
        moving = {
            "Distant":slot((0.,240.,0.,1.)),
            "Bridge":slot((0.,0.,220.,1.)),
            "Enter":slot((0.,-37.,0.,1.)),
            "Centre":slot((0.,0.,0.,1.)),
            "Pass":slot((0.,36.,0.,1.)),
            "Resident":slot((0.,0.,0.,.71),3),
            "Wake":((0.,52.,0.,1.), (0.,12.,0.,.61), (0.,-28.,0.,.32), *REST[3:]),
            "Release":slot((0.,36.,0.,.22),2),
            "Recover":REST,
        }
        for name, touches in moving.items():
            current = self.frame("Meadow_"+name, touches)
            data[name] = compare(rest, current, self.width)
        u.log("VALE_BIOME Pressure meadow "+str(data))
        count = lambda key: data[key]["pixels"]
        assert min(count(k) for k in ("Enter","Centre","Pass","Resident","Wake")) > 500, data
        assert data["Pass"]["centre_px"][0]-data["Enter"]["centre_px"][0] > 170, data
        assert max(count(k) for k in ("Distant","Bridge","Recover")) < .12*count("Centre"), data
        return data

    def graze_sequence(self):
        self.series(70., 6., 968, 310)
        self.plant(regrowth.path(regrowth.CLOVER))
        self.plant(regrowth.path(regrowth.GRASS), (14., 18., 0.), 20., .84)
        rest = self.frame("Sward_Rest")
        result = {}
        for label, h, phase in (("Hover",36.,-1.), ("Muzzle",8.,-1.),
                                ("Ease",8.,-.37), ("Hoof",0.,-.83), ("Clear",0.,0.)):
            current = self.frame("Sward_"+label, slot((0.,0.,h,phase),5))
            result[label] = compare(rest, current, self.width)
        u.log("VALE_BIOME Pressure grazing "+str(result))
        active = result["Muzzle"]["pixels"]
        assert min(result["Hoof"]["pixels"],active) > 225, result
        assert max(result["Hover"]["pixels"], result["Clear"]["pixels"]) < .12*active, result
        assert result["Ease"]["pixels"] < active, result
        return result

    def perch_sequence(self):
        (x,y,z), flex, _ = insects.sites("Oxeye","A",2)[4]
        self.series(22., z-2., 640, 384, y+2.5)
        stem = self.plant(plants.path("Oxeye","A"))
        self.plant(insects.MESHES["Copper"], (x,y,z), flex=flex)
        contact = slot((x, y-16., 0., 1.))
        for name, touches in (("Still",REST), ("Bend",contact)):
            self.frame("Perch_"+name, touches)
        stem.set_visibility(False, True)
        def measure(name, touches, frost=0.):
            picture = self.frame("Copper_"+name, touches, frost)
            return centre(picture,self.width,self.height,self.size)
        poses = {}
        base = measure("Still", REST)
        for label, frost in (("Press",0.), ("Frozen",1.)):
            point = measure(label, contact, frost)
            actual = [a-b for a,b in zip(point,base)]
            expected = probe.deflect((x,y,z), flex, contact, frost=frost)[1:]
            poses[label] = dict(predicted_cm=expected, observed_cm=actual, error_cm=dist(expected,actual))
        recovered = measure("Released", REST)
        poses["recovery_cm"] = dist(base,recovered)
        u.log("VALE_BIOME Pressure perches "+str(poses))
        assert poses["recovery_cm"] < .14 and max(poses[k]["error_cm"] for k in ("Press","Frozen")) < .33, poses
        return poses


def render():
    fixture = Fixture()
    try:
        return dict(meadow=fixture.meadow_sequence(), grazing=fixture.graze_sequence(),
                    perch=fixture.perch_sequence())
    finally:
        fixture.close()
