"""Registry resolution with fake HA registries."""
from types import SimpleNamespace as N
import runpy,sys,pathlib
root=pathlib.Path(__file__).resolve().parents[1]/"custom_components"/"assist_rewrite"
areas=N(async_get_area=lambda id:N(name=id))
ent=N(device_id="a",area_id="FixtureEntityArea")
reg=lambda x:N(async_get=lambda hass:x)
sys.modules["homeassistant.helpers"]=N(area_registry=reg(areas),entity_registry=reg(N(async_get=lambda s:ent)),device_registry=reg(N(async_get=lambda d:N(area_id={"a":"FixtureDeviceArea","b":"FixtureInputArea"}[d]))))
sys.modules["homeassistant.components.homeassistant.exposed_entities"]=N(async_should_expose=None)
room=runpy.run_path(str(root/"vocabulary.py"))["speaker_room"]
u=N(satellite_id="speaker",device_id="b")
assert room(None,u)=="FixtureEntityArea"
ent.area_id=None
assert room(None,u)=="FixtureDeviceArea"
u.satellite_id=None
assert room(None,u)=="FixtureInputArea"
assert room(None,N()) is None
plan=runpy.run_path(str(root/"commands.py"))["plan"]
for s in ["Schalte das Licht in der Küche und im Wohnzimmer aus","Licht in Küche und Wohnzimmer ausschalten."]:
    cmds=plan(s,s,{"küche","wohnzimmer"})
    assert len(cmds)==2 and all("Licht" in c for c in cmds),cmds
assert not plan("Wenn Licht und Kaffeemaschine einschalten","Licht einschalten; Kaffeemaschine einschalten")
print("Room priority and shared light commands OK")
