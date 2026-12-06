"""Unit classes from the game database (cached in var/units.json), so every civilization's unique units
count: which units are civilians, melee, ranged, siege or support, and the best of each kind.

  civilian   settlers, builders, traders, Great People, religious units, spies, scouts (recon)
  melee      PROMOTION_CLASS_MELEE land units, strongest first (escorts, defenders)
  ranged     PROMOTION_CLASS_RANGED land units, strongest first (city-center garrisons, defenders)
  siege      siege units and support units (rams, towers, medics, ...): shot first when they threaten
             a city, and no garrison on their own
  land       land combat units that can stand by next to a city (no recon, naval, air or support)
"""
from . import client, core, lua

_DB = {}        # unit type -> {"promo", "domain", "formation", "cs", "rs", "bombard"}
_refreshed = False


def parse(txt):
    """lua.UNITS output -> {unit type: fields}."""
    rows = {}
    for line in txt.splitlines():
        p = line.strip().split("|")
        if len(p) == 8 and p[0] == "U":
            rows[p[1]] = {"promo": p[2], "domain": p[3], "formation": p[4],
                          "cs": int(p[5]), "rs": int(p[6]), "bombard": int(p[7])}
    return rows


def _build():
    return parse(client.lua(lua.UNITS, "unit classes", locked=True))


def db():
    if not _DB:
        _DB.update(core.cache_file("units.json", _build) or {})
        if not _DB:
            core.warn("unit classes: the game database could not be read")
    return _DB


def row(unit_type):
    """A unit type's fields; a type missing from the cache (a new ruleset or mod) rebuilds it once."""
    global _refreshed
    d = db()
    if unit_type not in d and unit_type.startswith("UNIT_") and not _refreshed:
        _refreshed = True
        fresh = _build()
        if fresh:
            core.cache_file("units.json", lambda: fresh, rebuild=True)
            d.clear()
            d.update(fresh)
    return d.get(unit_type)


def is_civilian(unit_type):
    r = row(unit_type)
    return bool(r) and (r["formation"] == "FORMATION_CLASS_CIVILIAN" or r["promo"] == "PROMOTION_CLASS_RECON")


def is_siege(unit_type):
    r = row(unit_type)
    return bool(r) and (r["promo"] == "PROMOTION_CLASS_SIEGE" or r["formation"] == "FORMATION_CLASS_SUPPORT")


def is_land(unit_type):
    r = row(unit_type)
    return (bool(r) and r["domain"] == "DOMAIN_LAND" and r["formation"] == "FORMATION_CLASS_LAND_COMBAT"
            and r["promo"] != "PROMOTION_CLASS_RECON")


def _best(promos, key):
    return tuple(t for t, r in sorted(db().items(), key=lambda kv: (-kv[1][key], kv[0]))
                 if r["promo"] in promos and r["domain"] == "DOMAIN_LAND")


def melee():
    return _best(("PROMOTION_CLASS_MELEE",), "cs")


def ranged():
    return _best(("PROMOTION_CLASS_RANGED",), "rs")


def garrison():
    """What an empty city center buys: ranged first (it shoots every turn), then melee and anti-cavalry."""
    return ranged() + _best(("PROMOTION_CLASS_MELEE", "PROMOTION_CLASS_ANTI_CAVALRY"), "cs")


def military():
    """Every land combat unit: any of them in a city's queue counts as a defender queued."""
    return tuple(t for t in db() if is_land(t))
