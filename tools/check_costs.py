"""Do the automations charge what the game charges? Run after every Stellaris patch:

    python tools/check_costs.py [path to the Stellaris folder]

Reads the installed game's own cost blocks and runs our pricing script
(common/scripted_effects/galactic_overhaul_cost_effects.txt) in a small interpreter, for every
combination of empire type that changes a price, with and without discounts, and compares the totals.
Exit code 1 if anything differs. It checks the numbers, not whether the game accepts the script.
"""
import functools
import itertools
import random
import re
import sys
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent
GAME = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files (x86)\Steam\steamapps\common\Stellaris")
RES = "influence alloys food minerals energy consumer_goods rare_crystals unity".split()
TOKEN = re.compile(r'"[^"]*"|[<>]=?|=|\{|\}|[^\s=<>{}"]+')
problems = []


def parse(text):
    toks = TOKEN.findall(re.sub(r"#.*", "", text))
    pos = 0

    def block():
        nonlocal pos
        out = []
        while pos < len(toks) and toks[pos] != "}":
            key = toks[pos]
            pos += 1
            if pos < len(toks) and toks[pos] in ("=", "<", ">", "<=", ">="):
                op = toks[pos]
                pos += 1
                if toks[pos] == "{":
                    pos += 1
                    value = block()
                    pos += 1
                else:
                    value = toks[pos]
                    pos += 1
                out.append((key, op, value))
            else:
                out.append((key, None, None))
        return out

    out = []
    while pos < len(toks):
        out += block()
        pos += 1  # vanilla has the odd stray closing brace; the game ignores it, so do we
    return out


@functools.lru_cache(None)
def parse_file(path):
    return parse(path.read_text("utf-8-sig", "replace"))


def load(root, folder):
    out = []
    for path in sorted((root / "common" / folder).glob("*.txt")):
        out += parse_file(path)
    return out


def get(block, key):
    return next((v for k, _, v in block if k == key), None)


def constants(entries):
    return {k[1:]: v for k, _, v in entries if k.startswith("@") and isinstance(v, str)}


game_sv, mod_sv = constants(load(GAME, "scripted_variables")), constants(load(MOD, "scripted_variables"))
EFFECTS = {k: v for k, _, v in load(MOD, "scripted_effects") if isinstance(v, list)}
TRIGGERS = {k: v for k, _, v in load(MOD, "scripted_triggers") if isinstance(v, list)}


def number(value, consts, variables=None):
    if value.startswith("@"):
        return float(consts[value[1:]])
    if variables is not None and value in variables:
        return variables[value]
    return float(value)


def fill(block, params):
    def sub(s):
        return re.sub(r"\$(\w+)\$", lambda m: params[m[1]], s) if isinstance(s, str) else s

    return [(sub(k), op, fill(v, params) if isinstance(v, list) else sub(v)) for k, op, v in block]


@functools.lru_cache(None)
def call(kind, name, params):
    return fill({"effect": EFFECTS, "trigger": TRIGGERS}[kind][name], dict(params))


def arguments(v):
    return tuple((a, b) for a, _, b in v) if isinstance(v, list) else ()


def compare(a, op, b):
    eps = 1e-6
    return {"<": a < b - eps, ">": a > b + eps, "<=": a <= b + eps, ">=": a >= b - eps, "=": abs(a - b) <= eps}[op]


class Empire:
    """One empire: which yes/no triggers hold, its modifiers, stockpile and script variables."""

    def __init__(self, facts, mods=None, jumps=1, host_megacorp=False):
        self.facts, self.mods = facts, mods or {}
        self.jumps, self.host = jumps, host_megacorp
        self.vars, self.stock = {}, dict.fromkeys(RES, 0.0)
        self.consts = {**game_sv, **mod_sv}

    def test(self, block, consts=None):
        return all(self.test_one(k, op, v, consts or self.consts) for k, op, v in block)

    def test_one(self, k, op, v, consts):
        if k in ("AND", "from", "root"):
            return self.test(v, consts)
        if k == "OR":
            return any(self.test_one(*x, consts) for x in v)
        if k in ("NOT", "NOR"):
            return not any(self.test_one(*x, consts) for x in v)
        if k == "go_bo_within_jumps":
            return self.jumps <= int(get(v, "N"))
        if k == "owner":
            return self.host == (get(v, "is_megacorp") == "yes")
        if k == "exists":
            return True
        if k == "is_variable_set":
            return v in self.vars
        if k == "check_variable":
            name, cmp_op, value = get(v, "which"), *next((o, x) for key, o, x in v if key == "value")
            return compare(self.vars[name], cmp_op, number(value, consts, self.vars))
        if k == "resource_stockpile_compare":
            cmp_op, value = next((o, x) for key, o, x in v if key == "value")
            mult = get(v, "mult")
            want = number(value, consts, self.vars) * (self.vars[mult] if mult else 1)
            return compare(self.stock[get(v, "resource")], cmp_op, want)
        if k in TRIGGERS:
            return self.test(call("trigger", k, arguments(v)), consts)
        if k in ("has_origin", "has_valid_civic", "has_country_flag"):
            return self.facts.get(v, False)
        if k in self.facts:
            return self.facts[k] == (v == "yes")
        raise KeyError(f"check_costs.py does not know the trigger {k}")

    def run(self, block):
        taken = False
        for k, _, v in block:
            if k in ("if", "else_if", "else"):
                if k == "if":
                    taken = False
                if not taken and (k == "else" or self.test(get(v, "limit"))):
                    taken = True
                    self.run([x for x in v if x[0] != "limit"])
            elif k == "root":
                self.run(v)
            elif k in ("set_variable", "change_variable", "multiply_variable"):
                name, value = get(v, "which"), number(get(v, "value"), self.consts, self.vars)
                old = 0 if k == "set_variable" else self.vars.get(name, 0)
                self.vars[name] = old * value if k == "multiply_variable" else old + value
            elif k == "export_modifier_to_variable":
                self.vars[get(v, "variable")] = self.mods.get(get(v, "modifier"), 0.0)
                used.add(get(v, "modifier"))
            elif k == "add_resource":
                mult = self.vars[get(v, "mult")] if get(v, "mult") else 1
                for res, _, value in v:
                    if res != "mult":
                        self.stock[res] += number(value, self.consts, self.vars) * mult
            elif k in EFFECTS:
                self.run(call("effect", k, arguments(v)))
            else:
                raise KeyError(f"check_costs.py does not know the effect {k}")

    def price(self, job):
        return {r: self.vars[f"go_c_{job}_{r}"] for r in RES}


# ---- what the game charges ----
@functools.lru_cache(None)
def definition(folder, name):
    for path in sorted((GAME / "common" / folder).glob("*.txt")):
        entries = parse_file(path)
        if found := get(entries, name):
            return found, {**game_sv, **constants(entries)}
    sys.exit(f"{name} is no longer in common/{folder}: the game renamed or removed it")


CATEGORIES = {k: v for k, _, v in load(GAME, "economic_categories") if isinstance(v, list)}
# Triggered cost modifiers that apply to the thing being built (their triggers test the ship itself).
APPLIES = {"starbase_outpost", "ship_colonizer", "starbase_shipyard_build"}


def discounts(category):
    names = []
    while category:
        block = CATEGORIES[category]
        if any(k == "cost" for k, _, _ in get(block, "generate_mult_modifiers") or []):
            names.append(category)
        names += [get(v, "key") for k, _, v in block if k == "triggered_cost_modifier" and get(v, "key") in APPLIES]
        category = get(block, "parent")
    return names


def game_price(empire, folder, name):
    block, consts = definition(folder, name)
    resources = get(block, "resources")
    total = dict.fromkeys(RES, 0.0)
    for _, _, cost in (x for x in resources if x[0] == "cost"):
        if not empire.test(get(cost, "trigger") or [], consts):
            continue
        mult = number(get(cost, "mult"), consts) if get(cost, "mult") else 1
        for res, _, value in cost:
            if res not in ("trigger", "mult"):
                total[res] += number(value, consts) * mult
    names = discounts(get(resources, "category"))
    for res in RES:
        change = sum(empire.mods.get(f"{n}_cost_mult", 0) + empire.mods.get(f"{n}_{res}_cost_mult", 0) for n in names)
        total[res] *= max(1 + change, floor)
    return total


def check(what, ours, theirs):
    for res in RES:
        if abs(ours[res] - theirs[res]) > 0.01:
            problems.append(f"{what}: we charge {ours[res]:g} {res}, the game {theirs[res]:g}")


defines = (GAME / "common/defines/00_defines.txt").read_text("utf-8-sig", "replace")


def define(name):
    return float(re.search(rf"(?m)^\s*{name}\s*=\s*(-?[\d.]+)", defines)[1])


floor = 1 + define("MIN_ECONOMIC_MODIFIER_MULT")
used = set()
JOBS = {
    "mining": ("ship_sizes", "mining_station"), "research": ("ship_sizes", "research_station"),
    "outpost": ("ship_sizes", "starbase_outpost"), "relay": ("megastructures", "hyper_relay"),
    "gateway": ("megastructures", "gateway_0"), "ring": ("megastructures", "orbital_ring"),
    "habitat": ("megastructures", "habitat_central_complex"), "colony": ("ship_sizes", "colonizer"),
}
SWITCHES = ["country_uses_bio_ships", "is_machine_empire", "is_hive_empire", "is_robot_empire", "is_virtual_empire",
            "is_lithoid_empire", "is_infernal_empire", "origin_synthetic_fertility", "civic_void_hive"]
ALL_MODS = [f"{c}_{r}cost_mult" for c in ["country", "stations", "station_gatherers", "station_researchers", "megastructures",
            "megastructures_hyper_relay", "megastructures_gateways", "megastructures_habitat", "starbases", "starbase_outpost",
            "ships", "colonies", "ship_colonizer", "starbase_shipyard_build"] for r in [""] + [x + "_" for x in RES]]
rng, count = random.Random(1), 0
for bits in itertools.product([False, True], repeat=len(SWITCHES)):
    facts = dict(zip(SWITCHES, bits))
    if facts["is_machine_empire"] and (facts["is_hive_empire"] or not facts["is_robot_empire"]):
        continue
    facts["is_gestalt"] = facts["is_machine_empire"] or facts["is_hive_empire"]
    random_mods = {m: rng.uniform(-0.12, 0.06) for m in ALL_MODS}
    for mods in ({}, random_mods, {"country_cost_mult": -2.0}):
        for job, (folder, name) in JOBS.items():
            empire = Empire(facts, mods)
            empire.run([(f"go_price_{job}", "=", "yes")])
            ours, theirs = empire.price(job), game_price(empire, folder, name)
            if job == "outpost":  # the influence is an engine rule, not part of the cost block
                theirs["influence"] = define("EXPANSION_COST_BASE") * max(1 + mods.get("country_starbase_influence_cost_mult", 0), floor)
            who = " + ".join(k for k in SWITCHES if facts[k]) or "ordinary empire"
            check(f"{job} ({who}{', discounts' if mods else ''})", ours, theirs)
            # paying: exactly enough is enough and leaves nothing; a little less is not
            empire.stock = dict(ours)
            can = [("go_can_pay", "=", [("JOB", "=", job)])]
            if not empire.test(can):
                problems.append(f"{job} ({who}): refused with exactly enough")
            for res in (r for r in RES if ours[r] > 0.01):
                empire.stock[res] -= 0.01
                if empire.test(can):
                    problems.append(f"{job} ({who}): accepted without enough {res}")
                empire.stock[res] += 0.01
            empire.run([("go_pay", "=", [("JOB", "=", job)])])
            if any(abs(v) > 1e-6 for v in empire.stock.values()):
                problems.append(f"{job} ({who}): payment left {empire.stock}")
            count += 1

# ---- branch offices ----
BRANCH = ["country", "planet_branch_offices"]
for mods in ({}, {f"{c}_{r}cost_mult": rng.uniform(-0.1, 0.05) for c in BRANCH for r in ("", "influence_")}
             | {"country_branch_office_influence_cost_mult": -0.15}):
    cut = sum(v for k, v in mods.items())
    holding_cut = sum(v for k, v in mods.items() if k in ("country_cost_mult", "country_influence_cost_mult"))
    for jumps in range(1, 31):
        corp = Empire({}, mods, jumps)
        corp.run([("go_price_branch", "=", "yes"), ("go_price_office_here", "=", "yes")])
        want = (define("BRANCH_OFFICE_INFLUENCE_COST_BASE") + jumps * define("BRANCH_OFFICE_INFLUENCE_COST_INCREASE_SCALE")) * (1 + cut)
        check(f"branch office {jumps} jumps away", corp.price("office"), {**dict.fromkeys(RES, 0.0), "influence": want})
        count += 1
    text = (MOD / "common/scripted_effects/galactic_overhaul_branch_effects.txt").read_text("utf-8")
    holdings = set(re.findall(r"HOLDING = (building_\w+) COST = (\d+)", text))
    if len(holdings) != len({h for h, _ in holdings}) or len(re.findall(r"HOLDING = building_", text)) != len(re.findall(r"HOLDING = building_\w+ COST = \d+", text)):
        problems.append("a holding has no COST, or two different ones")
    for holding, cost in sorted(holdings):
        block, consts = definition("buildings", holding)
        for megacorp in (False, True):
            corp = Empire({}, mods, 1, megacorp)
            corp.run([("go_price_branch", "=", "yes"), ("go_price_holding_here", "=", [("COST", "=", cost)])])
            want = dict.fromkeys(RES, 0.0)
            for _, _, c in (x for x in get(block, "resources") if x[0] == "cost"):
                if get(c, "trigger") is None or megacorp:
                    for res, _, value in c:
                        if res != "trigger":
                            want[res] += number(value, consts) * (1 + holding_cut)
            check(f"{holding}{' on a megacorp world' if megacorp else ''}", corp.price("holding"), want)
            count += 1

known = set(re.findall(r"\w+", " ".join(ALL_MODS))) | {f"{c}_{r}cost_mult" for c in BRANCH for r in ("", "influence_")} | {
    "country_starbase_influence_cost_mult", "country_branch_office_influence_cost_mult"}
if extra := used - known:
    problems.append(f"our script reads modifiers this check does not test: {sorted(extra)}")

for line in problems[:40]:
    print("DIFFERENT ", line)
print(f"{count} prices compared with the game's own files, {len(problems)} differences")
sys.exit(bool(problems))
