"""The active strategy as constants: strategies/<CIV6_STRATEGY>.toml merged over strategies/defaults.toml.

The phase modules only read these names (plan.TECH_TARGETS, plan.BUILD, ...). defaults.toml holds what
every strategy shares (the user rules' numbers, the victory watch, game data); a strategy file adds its
plan and may override any default. Its prose half is the strategy's .md file. File format:
strategies/README.md.
"""
import os
import tomllib

from . import config

# name -> (section, key, required in a strategy). Every key a strategy file may set is listed here.
FIELDS = {
    # [strategy]
    "NAME": ("strategy", "name", True),
    "DOC": ("strategy", "doc", False),
    "CIVILIZATION": ("strategy", "civilization", False),
    "LEADER": ("strategy", "leader", False),
    # [diary]: the server end_turn's diary lines (SEND)
    "DIARY_STRATEGIC": ("diary", "strategic", False),
    "DIARY_PLANNING": ("diary", "planning", False),
    # [research]
    "TECH_TARGETS": ("research", "techs", True),
    "CIVIC_TARGETS": ("research", "civics", True),
    # [government]
    "GOV_TIER": ("government", "tiers", True),
    "GOV_UNLOCKS": ("government", "unlocks", True),
    "POLICY_PREF": ("government", "policies", True),
    # [era_score]
    "DEDICATIONS_EARLY": ("era_score", "dedications_early", True),
    "DEDICATIONS_LATE": ("era_score", "dedications_late", True),
    "DEDICATION_EARLY_THROUGH_ERA": ("era_score", "early_through_era", True),
    "DEDICATION_AT_WAR": ("era_score", "dedication_at_war", True),
    "DEDICATIONS_FALLBACK": ("era_score", "dedications_fallback", True),
    # [cities]
    "TARGET_CITIES": ("cities", "target_cities", True),
    "CORE_DISTRICTS": ("cities", "core_districts", True),
    "RESERVE_BY_ERA": ("cities", "reserve_by_era", True),
    "MIN_BUY": ("cities", "min_buy", True),
    "BUY_VALUE": ("cities", "buy_value", True),
    "WALLS_BUY_VALUE": ("cities", "walls_buy_value", True),
    "WALLS_THREAT_RADIUS": ("cities", "walls_threat_radius", True),
    "FRONTIER_RADIUS": ("cities", "frontier_radius", True),
    "BEHIND_IN_TECHS": ("cities", "behind_in_techs", True),
    "TOP_PRODUCTION_CITIES": ("cities", "top_production_cities", True),
    "LOW_GOLD_INCOME": ("cities", "low_gold_income", True),
    "MAX_SETTLERS": ("cities", "max_settlers", True),
    "MIN_POP_FOR_SETTLER": ("cities", "min_pop_for_settler", True),
    "BUILD": ("cities", "build", True),
    # [trade]
    "TRADE_W": ("trade", "weights", True),
    "CS_TYPE_ORDER": ("trade", "city_state_priority", True),
    "TRADE_QUEST_BONUS": ("trade", "quest_bonus", True),
    # [congress]
    "WC_DIPLO_VOTES": ("congress", "diplo_votes", True),
    "WC_OPTION_B": ("congress", "option_b", True),
    # [governors]
    "GOV_ORDER": ("governors", "order", True),
    "GOV_PLAN": ("governors", "promotions", True),
    "GOV_PLACEMENT": ("governors", "placement", True),
    # [great_people]
    "GP_CLASSES": ("great_people", "classes", True),
    "GP_FAITH_MIN": ("great_people", "faith_min", True),
    "GP_GOLD_MIN": ("great_people", "gold_min", True),
    "GP_GOLD_RESERVES": ("great_people", "gold_reserves", True),
    # [civilians] and [army]
    "DANGER": ("civilians", "danger", True),
    "CAMP_RANGE": ("army", "camp_range", True),
    "CAMP_GROUP": ("army", "camp_group", True),
    "MELEE_MIN_HP": ("army", "melee_min_hp", True),
    "SWAP_WOUNDED_HP": ("army", "swap_wounded_hp", True),
    "ESCORT_STRIKE_MIN_HP": ("army", "escort_strike_min_hp", True),
    "SWAP_HEALTHY_HP": ("army", "swap_healthy_hp", True),
    "ESCORTS": ("army", "escorts", True),
    "EXTRA_WHEN_THREATENED": ("army", "extra_when_threatened", True),
    "EXTRA_WHEN_CAMPS_NEAR": ("army", "extra_when_camps_near", True),
    # [watch]
    "WATCH_EVERY": ("watch", "every", True),
    "TECH_ALERT": ("watch", "tech_alert", True),
    "DVP_ALERT": ("watch", "dvp_alert", True),
    "MEET_ALL_ERA": ("watch", "meet_all_era", True),
    "TURN_LIMIT_ALERT": ("watch", "turn_limit_alert", True),
    "LOYALTY_WARN_TURNS": ("watch", "loyalty_turns", True),
    "WATCH_STEP": ("watch", "restop_step", True),
    # [review]: t REVIEW
    "REVIEW_GOLD_BANKED": ("review", "gold_banked", True),
    "REVIEW_FAITH_BANKED": ("review", "faith_banked", True),
}

# Conditions a build step may name in `when` (cities.CONDITIONS implements them).
BUILD_CONDITIONS = ("always", "low_gold", "threatened", "short_of_army", "no_scout", "below_city_target",
                    "needs_builder", "free_trade_route", "capital", "unhappy", "housing_tight", "behind",
                    "top_production", "frontier")
# Build items that are not game types: the best defender for the army's mix; a trailing * is a prefix.
BUILD_SPECIAL = ("DEFENDERS",)
# Governor placement rules (cities._post): largest:<DISTRICT> is the biggest city with that district.
PLACEMENTS = ("front", "capital", "ask", "productive")


class StrategyError(Exception):
    pass


def _read(path):
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise StrategyError(f"strategy file not found: {path}") from None
    except tomllib.TOMLDecodeError as e:
        raise StrategyError(f"{path}: {e}") from None


def _merge(base, over):
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def available(directory=None):
    """Names of the strategies in the strategy folder."""
    directory = directory or config.STRATEGY_DIR
    return sorted(f[:-5] for f in os.listdir(directory) if f.endswith(".toml") and f != "defaults.toml")


def _check_build(steps):
    problems = []
    for i, step in enumerate(steps if isinstance(steps, list) else [None]):
        if not isinstance(step, dict) or not isinstance(step.get("items"), list) or not step["items"]:
            problems.append(f"cities.build step {i + 1}: needs a non-empty list `items`")
            continue
        when = step.get("when", "always")
        for w in [when] if isinstance(when, str) else when:
            if w not in BUILD_CONDITIONS:
                problems.append(f"cities.build step {i + 1}: unknown condition {w!r} "
                                f"(known: {', '.join(BUILD_CONDITIONS)})")
        for item in step["items"]:
            if not isinstance(item, str) or not (item in BUILD_SPECIAL or item.endswith("*") or "_" in item):
                problems.append(f"cities.build step {i + 1}: {item!r} is not a game type, a prefix* or DEFENDERS")
        unknown = set(step) - {"when", "items"}
        if unknown:
            problems.append(f"cities.build step {i + 1}: unknown keys {sorted(unknown)}")
    return problems


def _check_unlocks(unlocks):
    problems = []
    for i, u in enumerate(unlocks if isinstance(unlocks, list) else [None]):
        if (not (isinstance(u, dict) and isinstance(u.get("civic"), str) and isinstance(u.get("tier"), int)
                 and isinstance(u.get("switch_to"), str)) or set(u) - {"civic", "tier", "switch_to"}):
            problems.append(f"government.unlocks entry {i + 1}: needs exactly civic (text), tier (number) "
                            "and switch_to (text)")
    return problems


def _check_placement(placement):
    if not isinstance(placement, dict):
        return ["governors.placement: needs a table of GOVERNOR_... = rule"]
    return [f"governors.placement.{g}: unknown rule {rule!r} (known: largest:<DISTRICT>, {', '.join(PLACEMENTS)})"
            for g, rule in placement.items()
            if not isinstance(rule, str) or not (rule in PLACEMENTS or rule.startswith("largest:") and len(rule) > 8)]


def load(name=None, directory=None):
    """The merged strategy as {NAME: value}; raises StrategyError listing every problem found."""
    name, directory = name or config.STRATEGY, directory or config.STRATEGY_DIR
    data = _merge(_read(os.path.join(directory, "defaults.toml")), _read(os.path.join(directory, name + ".toml")))
    known = {(s, k) for s, k, _ in FIELDS.values()}
    problems = [f"unknown key {s}.{k}" for s, table in data.items() if isinstance(table, dict)
                for k in table if (s, k) not in known]
    problems += [f"unknown section {s!r}" for s, v in data.items() if not isinstance(v, dict)]
    out = {}
    for attr, (section, key, required) in FIELDS.items():
        if key in data.get(section, {}):
            out[attr] = data[section][key]
        elif required:
            problems.append(f"missing {section}.{key}")
    problems += _check_build(out.get("BUILD", []))
    problems += _check_unlocks(out.get("GOV_UNLOCKS", []))
    problems += _check_placement(out.get("GOV_PLACEMENT", {}))
    if problems:
        raise StrategyError(f"strategy {name!r} ({directory}):\n  " + "\n  ".join(problems))
    out.setdefault("DOC", name + ".md")
    out.setdefault("CIVILIZATION", "")
    out.setdefault("LEADER", "")
    out.setdefault("DIARY_STRATEGIC", out["NAME"])
    out.setdefault("DIARY_PLANNING", "Follow the strategy file.")
    out["STRATEGY"] = name
    out["DOC_PATH"] = os.path.join(directory, out["DOC"])
    out["GOV_UNLOCKS"] = tuple((u["civic"], u["tier"], u["switch_to"]) for u in out["GOV_UNLOCKS"])
    out["CS_TYPE_PRI"] = {kind: i for i, kind in enumerate(out["CS_TYPE_ORDER"])}
    for attr in ("RESERVE_BY_ERA", "WC_OPTION_B", "GP_CLASSES", "CORE_DISTRICTS"):
        out[attr] = tuple(out[attr])
    return out


def use(name=None, directory=None):
    """Make a strategy the active one (this module's names)."""
    globals().update(load(name, directory))


try:
    use()
except StrategyError as e:
    raise SystemExit(f"[strategy] {e}") from None
