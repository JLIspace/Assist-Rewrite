"""Build a deterministic vocabulary from the same exposure filter as Assist."""
from homeassistant.components.homeassistant.exposed_entities import async_should_expose
from homeassistant.helpers import area_registry, device_registry, entity_registry


def label(name, aliases):
    primary = " ".join(name.split())
    extra = sorted({" ".join(a.split()) for a in aliases or () if isinstance(a, str)} - {primary, ""})
    return primary + (" (" + ", ".join(extra) + ")" if extra else "")


def vocabulary(hass):
    areas = area_registry.async_get(hass)
    entities = entity_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    rooms = {a.id: label(a.name, a.aliases) for a in areas.async_list_areas()}
    groups = {room: set() for room in rooms.values()}
    count = 0
    for state in hass.states.async_all():
        if not async_should_expose(hass, "conversation", state.entity_id):
            continue
        entry = entities.async_get(state.entity_id)
        area = entry.area_id if entry else None
        if not area and entry and entry.device_id:
            device = devices.async_get(entry.device_id)
            area = device.area_id if device else None
        room = rooms.get(area, "Ohne Raum")
        groups.setdefault(room, set()).add(label(state.name, entry.aliases if entry else ()))
        count += 1
    lines = [room + (": " + ", ".join(sorted(names)) if names else "")
             for room, names in sorted(groups.items())]
    return "Bereiche und Assist-Namen (Aliasse in Klammern):\n" + "\n".join(lines), count


def speaker_room(hass, user):
    """Entity area overrides the area inherited from its device."""
    satellite = getattr(user, "satellite_id", None)
    entry = entity_registry.async_get(hass).async_get(satellite) if satellite else None
    areas = area_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    if entry and entry.area_id and (area := areas.async_get_area(entry.area_id)):
        return area.name
    for device_id in (getattr(entry, "device_id", None), getattr(user, "device_id", None)):
        if device_id and (device := devices.async_get(device_id)) and device.area_id:
            if area := areas.async_get_area(device.area_id):
                return area.name
    return None


def area_names(hass):
    return {area.name.casefold() for area in area_registry.async_get(hass).async_list_areas()}


def entity_aliases(hass):
    """Return unambiguous aliases for the exposed entity names Assist receives."""
    entities = entity_registry.async_get(hass)
    candidates = {}
    for state in hass.states.async_all():
        if not async_should_expose(hass, "conversation", state.entity_id):
            continue
        entry = entities.async_get(state.entity_id)
        primary = " ".join((state.name or "").split()).casefold()
        if not primary:
            continue
        candidates.setdefault(primary, set()).add(primary)
        for alias in (entry.aliases if entry else ()):
            clean = " ".join(alias.split()).casefold() if isinstance(alias, str) else ""
            if clean:
                candidates.setdefault(clean, set()).add(primary)
    return {alias: next(iter(names)) for alias, names in candidates.items()
            if alias != next(iter(names)) and len(names) == 1}
