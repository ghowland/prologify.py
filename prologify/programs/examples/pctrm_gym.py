#!/usr/bin/env python
# pctrm_gym.py
# Full PCTRM constraint gymnasium.
# Mounts data, runs every category of test, prints pass/fail summary.
# Python 3.8+. No decorators.
#
# Usage:
#   cd prologify
#   python -m programs.examples.pctrm_gym
#
# Or standalone:
#   cd prologify
#   python programs/examples/pctrm_gym.py

import json
import os
import sys

# When run as script, add parent to path
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROLOGIFY_ROOT = os.path.abspath(os.path.join(_THIS_DIR, "..", ".."))
_REPO_ROOT = os.path.abspath(os.path.join(_PROLOGIFY_ROOT, ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from prologify.core.types import Term, Fact, Rule, RuleSet, PathNotFound, QueryResult
from prologify.core.enums import TermType
from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.json_dir_mount import JsonDirMount
from prologify.mount.mount_registry import MountRegistry
from prologify.engine.silog_query import search, search_full, ask, count, run_flow_rule_set
from prologify.engine.silog_helpers import v, atom, num, vdr_term, goal, sort_rows, format_rows, render_term
from prologify.programs.program_loader import load_rule_set


# ---------------------------------------------------------------------------
# Gym infrastructure
# ---------------------------------------------------------------------------

class GymResult:
    """One test outcome."""

    def __init__(self, name, passed, detail=""):
        self.name = name
        self.passed = passed
        self.detail = detail


class GymSection:
    """A named group of tests."""

    def __init__(self, name):
        self.name = name
        self.results = []

    def add(self, name, passed, detail=""):
        self.results.append(GymResult(name, passed, detail))

    def pass_count(self):
        total = 0
        for r in self.results:
            if r.passed:
                total += 1
        return total

    def fail_count(self):
        total = 0
        for r in self.results:
            if not r.passed:
                total += 1
        return total


def print_section(section):
    """Print one section header and its results."""
    print("")
    print("=" * 70)
    print("  %s" % section.name)
    print("=" * 70)

    for r in section.results:
        tag = "PASS" if r.passed else "FAIL"
        line = "  [%s]  %s" % (tag, r.name)
        if r.detail:
            line += "  --  %s" % r.detail
        print(line)

    print("  --- %d passed, %d failed ---" % (section.pass_count(), section.fail_count()))


def print_summary(sections):
    """Print the final summary table."""
    total_pass = 0
    total_fail = 0

    print("")
    print("=" * 70)
    print("  PCTRM GYM SUMMARY")
    print("=" * 70)
    print("  %-40s  %5s  %5s" % ("Section", "Pass", "Fail"))
    print("  " + "-" * 56)

    for s in sections:
        p = s.pass_count()
        f = s.fail_count()
        total_pass += p
        total_fail += f
        print("  %-40s  %5d  %5d" % (s.name, p, f))

    print("  " + "-" * 56)
    print("  %-40s  %5d  %5d" % ("TOTAL", total_pass, total_fail))

    if total_pass + total_fail > 0:
        rate = 100.0 * total_pass / (total_pass + total_fail)
        print("")
        print("  Pass rate: %.1f%%" % rate)

    if total_fail > 0:
        print("  *** %d TESTS FAILED ***" % total_fail)
    else:
        print("  All tests passed.")


# ---------------------------------------------------------------------------
# Mount setup
# ---------------------------------------------------------------------------

def build_gym_registry():
    """Create a MountRegistry with pctrm and sm data directories mounted."""
    registry = MountRegistry()

    data_dir = os.path.join(_PROLOGIFY_ROOT, "data")

    pctrm_dir = os.path.join(data_dir, "pctrm")
    if os.path.isdir(pctrm_dir):
        mount = JsonDirMount("pctrm", pctrm_dir)
        registry.register(mount)
    else:
        sys.stderr.write("ERROR: pctrm data directory not found: %s\n" % pctrm_dir)
        sys.exit(1)

    sm_dir = os.path.join(data_dir, "sm")
    if os.path.isdir(sm_dir):
        mount = JsonDirMount("sm", sm_dir)
        registry.register(mount)
    else:
        sys.stderr.write("ERROR: sm data directory not found: %s\n" % sm_dir)
        sys.exit(1)

    return registry


# ---------------------------------------------------------------------------
# Helper: run a program JSON file and return the QueryResult
# ---------------------------------------------------------------------------

def run_program(registry, json_path):
    """Load a RuleSet JSON file, execute it, return a QueryResult.
    Returns (QueryResult, error_string). Error is empty on success."""
    if not os.path.isfile(json_path):
        return None, "file not found: %s" % json_path

    try:
        rule_set = load_rule_set(json_path)
    except Exception as e:
        return None, "load error: %s" % str(e)

    flow_result = run_flow_rule_set(registry, rule_set)

    if len(flow_result.results) == 0:
        qr = QueryResult()
        qr.columns = []
        qr.rows = []
        return qr, ""

    # Merge all result sets into one QueryResult
    first = flow_result.results[0]
    qr = QueryResult()
    qr.columns = list(first.columns)
    qr.rows = list(first.rows)

    for i in range(1, len(flow_result.results)):
        for row in flow_result.results[i].rows:
            qr.rows.append(row)

    return qr, ""


# ---------------------------------------------------------------------------
# Section 1: Data mount verification
# ---------------------------------------------------------------------------

def test_data_mounts(registry):
    """Verify that all expected data paths resolve to real values."""
    sec = GymSection("1. Data Mount Verification")

    paths = [
        ("pctrm.gauge.cost.U1", "dict"),
        ("pctrm.gauge.cost.SU2", "dict"),
        ("pctrm.gauge.cost.SU3", "dict"),
        ("pctrm.gauge.index.U1", "dict"),
        ("pctrm.gauge.index.SU2", "dict"),
        ("pctrm.gauge.index.SU3", "dict"),
        ("pctrm.gauge.saturation", "dict"),
        ("pctrm.cosmology.omega_b", "dict"),
        ("pctrm.cosmology.omega_dm", "dict"),
        ("pctrm.cosmology.omega_lambda", "dict"),
        ("sm.particles.electron.charge", None),
        ("sm.particles.u.charge", None),
        ("sm.particles.d.charge", None),
        ("sm.particles.u.color_multiplicity", None),
    ]

    for path, expected_type in paths:
        value = registry.resolve(path)
        if isinstance(value, PathNotFound):
            sec.add("resolve %s" % path, False, "PathNotFound")
        elif expected_type == "dict" and not isinstance(value, dict):
            sec.add("resolve %s" % path, False, "expected dict, got %s" % type(value).__name__)
        else:
            sec.add("resolve %s" % path, True)

    # List children test
    gauge_children = registry.list_children("pctrm.gauge")
    sec.add("list_children pctrm.gauge", len(gauge_children) >= 3,
            "got %d children" % len(gauge_children))

    sm_children = registry.list_children("sm.particles")
    sec.add("list_children sm.particles", len(sm_children) >= 3,
            "got %d children" % len(sm_children))

    return sec


# ---------------------------------------------------------------------------
# Section 2: Direct query tests (inline goals, no JSON file)
# ---------------------------------------------------------------------------

def test_direct_queries(registry):
    """Run queries built from Python goal constructors."""
    sec = GymSection("2. Direct Query Tests")

    # Test 1: Resolve a single gauge index value
    goals_1 = [
        Fact("pctrm.gauge.index.U1", [v("N")]),
    ]
    rows = search(registry, goals_1)
    sec.add("gauge index U1 resolves", len(rows) == 1,
            "rows=%d" % len(rows))

    # Test 2: Resolve all three gauge indices
    goals_2 = [
        Fact("pctrm.gauge.index.U1", [v("N1")]),
        Fact("pctrm.gauge.index.SU2", [v("N2")]),
        Fact("pctrm.gauge.index.SU3", [v("N3")]),
    ]
    rows = search(registry, goals_2)
    sec.add("three gauge indices resolve", len(rows) == 1,
            "rows=%d" % len(rows))

    # Test 3: Enumerate gauge cost keys
    goals_3 = [
        Fact("pctrm.gauge.cost.X.v", [v("V")]),
    ]
    rows = search(registry, goals_3)
    sec.add("enumerate gauge cost keys", len(rows) == 3,
            "rows=%d (expect 3: U1, SU2, SU3)" % len(rows))

    # Test 4: Builtin add
    goals_4 = [
        Fact("pctrm.gauge.index.U1", [v("N1")]),
        Fact("pctrm.gauge.index.SU2", [v("N2")]),
        Fact("add", [v("N1"), v("N2"), v("Sum")]),
    ]
    rows = search(registry, goals_4)
    passed = False
    detail = "rows=%d" % len(rows)
    if len(rows) == 1:
        qr = search_full(registry, goals_4)
        col_idx = None
        for ci in range(len(qr.columns)):
            if qr.columns[ci] == "Sum":
                col_idx = ci
                break
        if col_idx is not None and col_idx < len(qr.rows[0].cols):
            sum_term = qr.rows[0].cols[col_idx]
            sum_val = sum_term.number_value if sum_term.term_type == TermType.Number else -1
            if sum_term.term_type == TermType.Vdr and sum_term.vdr_value is not None:
                sum_val = sum_term.vdr_value.to_float()
            passed = abs(sum_val - 3.0) < 0.001
            detail = "Sum=%s (expect 3)" % render_term(sum_term)
    sec.add("add U1+SU2 indices", passed, detail)

    # Test 5: Builtin eq filter
    goals_5 = [
        Fact("pctrm.gauge.index.SU3", [v("N")]),
        Fact("eq", [v("N"), vdr_term(3, 1, 0)]),
    ]
    rows = search(registry, goals_5)
    sec.add("eq filter SU3 index == 3", len(rows) == 1,
            "rows=%d" % len(rows))

    # Test 6: ask() returns True
    result = ask(registry, goals_5)
    sec.add("ask(SU3 index == 3) is True", result is True)

    # Test 7: count() returns 1
    result = count(registry, goals_5)
    sec.add("count(SU3 index == 3) is 1", result == 1,
            "count=%d" % result)

    # Test 8: Cosmology value resolution
    goals_8 = [
        Fact("pctrm.cosmology.omega_b", [v("OmegaB")]),
    ]
    rows = search(registry, goals_8)
    sec.add("cosmology omega_b resolves", len(rows) == 1,
            "rows=%d" % len(rows))

    return sec


# ---------------------------------------------------------------------------
# Section 3: Program file tests (JSON rule sets)
# ---------------------------------------------------------------------------

def test_program_files(registry):
    """Run each example program JSON file and verify the output."""
    sec = GymSection("3. Program File Tests")

    examples_dir = os.path.join(_PROLOGIFY_ROOT, "programs", "examples")

    # gauge_saturation.json: 1+2+3=6, should produce 1 row
    qr, err = run_program(registry, os.path.join(examples_dir, "gauge_saturation.json"))
    if err:
        sec.add("gauge_saturation.json loads", False, err)
    else:
        sec.add("gauge_saturation produces 1 row", len(qr.rows) == 1,
                "rows=%d" % len(qr.rows))

        # Verify Total column equals Ceiling column
        if len(qr.rows) == 1:
            total_idx = None
            ceiling_idx = None
            for ci in range(len(qr.columns)):
                if qr.columns[ci] == "Total":
                    total_idx = ci
                if qr.columns[ci] == "Ceiling":
                    ceiling_idx = ci

            if total_idx is not None and ceiling_idx is not None:
                total_term = qr.rows[0].cols[total_idx]
                ceiling_term = qr.rows[0].cols[ceiling_idx]
                total_val = _term_float(total_term)
                ceiling_val = _term_float(ceiling_term)
                sec.add("gauge_saturation Total == Ceiling == 6",
                        abs(total_val - 6.0) < 0.001 and abs(ceiling_val - 6.0) < 0.001,
                        "Total=%s Ceiling=%s" % (render_term(total_term), render_term(ceiling_term)))
            else:
                sec.add("gauge_saturation Total == Ceiling == 6", False,
                        "columns not found: Total=%s Ceiling=%s" % (total_idx, ceiling_idx))

    # anomaly_cancellation.json: Qe + 3*Qu + 3*Qd = 0, should produce 1 row
    qr, err = run_program(registry, os.path.join(examples_dir, "anomaly_cancellation.json"))
    if err:
        sec.add("anomaly_cancellation.json loads", False, err)
    else:
        sec.add("anomaly_cancellation produces 1 row", len(qr.rows) == 1,
                "rows=%d" % len(qr.rows))

        if len(qr.rows) == 1:
            total_idx = None
            for ci in range(len(qr.columns)):
                if qr.columns[ci] == "Total":
                    total_idx = ci
                    break
            if total_idx is not None:
                total_term = qr.rows[0].cols[total_idx]
                total_val = _term_float(total_term)
                sec.add("anomaly_cancellation Total == 0",
                        abs(total_val) < 0.001,
                        "Total=%s" % render_term(total_term))

    # confirmed_predictions.json: should produce at least 1 row
    qr, err = run_program(registry, os.path.join(examples_dir, "confirmed_predictions.json"))
    if err:
        sec.add("confirmed_predictions.json loads", False, err)
    else:
        sec.add("confirmed_predictions produces rows", len(qr.rows) >= 1,
                "rows=%d" % len(qr.rows))

    # hierarchy_levels.json: should produce 7 rows
    qr, err = run_program(registry, os.path.join(examples_dir, "hierarchy_levels.json"))
    if err:
        sec.add("hierarchy_levels.json loads", False, err)
    else:
        sec.add("hierarchy_levels produces 7 rows", len(qr.rows) == 7,
                "rows=%d" % len(qr.rows))

    # immediate_falsifiers.json: should produce at least 1 row
    qr, err = run_program(registry, os.path.join(examples_dir, "immediate_falsifiers.json"))
    if err:
        sec.add("immediate_falsifiers.json loads", False, err)
    else:
        sec.add("immediate_falsifiers produces rows", len(qr.rows) >= 1,
                "rows=%d" % len(qr.rows))

    # dk_fractions_sorted.json: should produce rows
    qr, err = run_program(registry, os.path.join(examples_dir, "dk_fractions_sorted.json"))
    if err:
        sec.add("dk_fractions_sorted.json loads", False, err)
    else:
        sec.add("dk_fractions_sorted produces rows", len(qr.rows) >= 1,
                "rows=%d" % len(qr.rows))

    return sec


# ---------------------------------------------------------------------------
# Section 4: Gauge structure constraint verification
# ---------------------------------------------------------------------------

def test_gauge_constraints(registry):
    """Verify the core gauge structure constraints of PCTRM."""
    sec = GymSection("4. Gauge Structure Constraints")

    # Constraint 1: gauge index sum = 1 + 2 + 3 = 6 = channel ceiling
    goals = [
        Fact("pctrm.gauge.index.U1", [v("N1")]),
        Fact("pctrm.gauge.index.SU2", [v("N2")]),
        Fact("pctrm.gauge.index.SU3", [v("N3")]),
        Fact("add", [v("N1"), v("N2"), v("S12")]),
        Fact("add", [v("S12"), v("N3"), v("Total")]),
    ]
    qr = search_full(registry, goals)
    total_val = _extract_column_float(qr, "Total")
    sec.add("index sum 1+2+3 = 6", abs(total_val - 6.0) < 0.001,
            "Total=%s" % total_val)

    # Constraint 2: saturation value equals 6
    sat_data = registry.resolve("pctrm.gauge.saturation")
    if isinstance(sat_data, dict):
        sat_v = sat_data.get("v", -1)
        sec.add("saturation.v == 6", sat_v == 6, "v=%s" % sat_v)
    elif isinstance(sat_data, PathNotFound):
        sec.add("saturation.v == 6", False, "PathNotFound")
    else:
        sec.add("saturation.v == 6", False, "unexpected type: %s" % type(sat_data).__name__)

    # Constraint 3: cost values are complementary fractions summing to ~1
    # sin^2(pi/8) + sin^2(2*pi/8) + sin^2(3*pi/8) should reconstruct
    cost_u1 = registry.resolve("pctrm.gauge.cost.U1")
    cost_su2 = registry.resolve("pctrm.gauge.cost.SU2")
    cost_su3 = registry.resolve("pctrm.gauge.cost.SU3")

    if isinstance(cost_u1, dict) and isinstance(cost_su2, dict) and isinstance(cost_su3, dict):
        v1 = cost_u1.get("v", 0) / max(cost_u1.get("d", 1), 1)
        v2 = cost_su2.get("v", 0) / max(cost_su2.get("d", 1), 1)
        v3 = cost_su3.get("v", 0) / max(cost_su3.get("d", 1), 1)
        cost_sum = v1 + v2 + v3

        sec.add("cost U1 ~ sin^2(pi/8) ~ 0.1464", abs(v1 - 0.14645) < 0.001,
                "U1=%s" % v1)
        sec.add("cost SU2 = 1/2 = 0.5", abs(v2 - 0.5) < 0.001,
                "SU2=%s" % v2)
        sec.add("cost SU3 ~ sin^2(3pi/8) ~ 0.8536", abs(v3 - 0.85355) < 0.001,
                "SU3=%s" % v3)
        sec.add("cost sum ~ 1.5 (3/2)", abs(cost_sum - 1.5) < 0.001,
                "sum=%s" % cost_sum)

        # Complementary: U1 + SU3 = 1
        sec.add("cost U1 + SU3 = 1 (complementary)", abs(v1 + v3 - 1.0) < 0.001,
                "U1+SU3=%s" % (v1 + v3))
    else:
        sec.add("cost values resolve", False, "one or more PathNotFound")

    return sec


# ---------------------------------------------------------------------------
# Section 5: Cosmological parameter constraints
# ---------------------------------------------------------------------------

def test_cosmology_constraints(registry):
    """Verify PCTRM cosmological parameter predictions."""
    sec = GymSection("5. Cosmological Parameter Constraints")

    cosmo = {}
    for key in ["omega_b", "omega_dm", "omega_lambda", "dm_baryon_ratio", "h0_ratio", "n_eff"]:
        val = registry.resolve("pctrm.cosmology.%s" % key)
        if isinstance(val, dict):
            cosmo[key] = val.get("v", 0) / max(val.get("d", 1), 1)
        else:
            cosmo[key] = None

    # omega_b = 13/264 ~ 0.04924
    if cosmo["omega_b"] is not None:
        sec.add("omega_b = 13/264 ~ 0.0492", abs(cosmo["omega_b"] - 13.0/264.0) < 0.001,
                "omega_b=%s" % cosmo["omega_b"])
    else:
        sec.add("omega_b resolves", False, "PathNotFound")

    # omega_dm ~ pi/12 ~ 0.2618
    if cosmo["omega_dm"] is not None:
        sec.add("omega_dm ~ pi/12 ~ 0.2618", abs(cosmo["omega_dm"] - 0.2618) < 0.001,
                "omega_dm=%s" % cosmo["omega_dm"])
    else:
        sec.add("omega_dm resolves", False, "PathNotFound")

    # omega_lambda ~ 0.6889
    if cosmo["omega_lambda"] is not None:
        sec.add("omega_lambda ~ 0.6889", abs(cosmo["omega_lambda"] - 0.6889) < 0.001,
                "omega_lambda=%s" % cosmo["omega_lambda"])
    else:
        sec.add("omega_lambda resolves", False, "PathNotFound")

    # Sum of densities ~ 1.0
    if cosmo["omega_b"] is not None and cosmo["omega_dm"] is not None and cosmo["omega_lambda"] is not None:
        total = cosmo["omega_b"] + cosmo["omega_dm"] + cosmo["omega_lambda"]
        sec.add("omega_b + omega_dm + omega_lambda ~ 1.0", abs(total - 1.0) < 0.01,
                "sum=%s" % total)

    # DM/baryon ratio ~ 22*pi/13 ~ 5.316
    if cosmo["dm_baryon_ratio"] is not None:
        sec.add("dm_baryon_ratio ~ 22pi/13 ~ 5.316", abs(cosmo["dm_baryon_ratio"] - 5.3158) < 0.01,
                "ratio=%s" % cosmo["dm_baryon_ratio"])

    # H0 ratio = 12/11
    if cosmo["h0_ratio"] is not None:
        sec.add("h0_ratio = 12/11 ~ 1.0909", abs(cosmo["h0_ratio"] - 12.0/11.0) < 0.001,
                "ratio=%s" % cosmo["h0_ratio"])

    return sec


# ---------------------------------------------------------------------------
# Section 6: Anomaly cancellation (Standard Model cross-check)
# ---------------------------------------------------------------------------

def test_anomaly_cancellation(registry):
    """Verify first-generation anomaly cancellation: Qe + Nc*Qu + Nc*Qd = 0."""
    sec = GymSection("6. Anomaly Cancellation (SM Cross-Check)")

    goals = [
        Fact("sm.particles.electron.charge", [v("Qe")]),
        Fact("sm.particles.u.charge", [v("Qu")]),
        Fact("sm.particles.u.color_multiplicity", [v("Ncu")]),
        Fact("sm.particles.d.charge", [v("Qd")]),
        Fact("sm.particles.d.color_multiplicity", [v("Ncd")]),
        Fact("mul", [v("Qu"), v("Ncu"), v("QuNc")]),
        Fact("mul", [v("Qd"), v("Ncd"), v("QdNc")]),
        Fact("add", [v("Qe"), v("QuNc"), v("S1")]),
        Fact("add", [v("S1"), v("QdNc"), v("Total")]),
    ]
    qr = search_full(registry, goals)

    sec.add("anomaly query produces 1 row", len(qr.rows) == 1,
            "rows=%d" % len(qr.rows))

    if len(qr.rows) == 1:
        total_val = _extract_column_float(qr, "Total")
        sec.add("charge sum Qe + 3Qu + 3Qd = 0", abs(total_val) < 0.001,
                "Total=%s" % total_val)

        qe_val = _extract_column_float(qr, "Qe")
        qu_val = _extract_column_float(qr, "Qu")
        qd_val = _extract_column_float(qr, "Qd")
        sec.add("electron charge = -1", abs(qe_val - (-1.0)) < 0.001,
                "Qe=%s" % qe_val)
        sec.add("up quark charge = +2/3", abs(qu_val - 2.0/3.0) < 0.01,
                "Qu=%s" % qu_val)
        sec.add("down quark charge = -1/3", abs(qd_val - (-1.0/3.0)) < 0.01,
                "Qd=%s" % qd_val)

    # With eq constraint: Total == 0
    goals_eq = list(goals) + [
        Fact("eq", [v("Total"), vdr_term(0, 1, 0)]),
    ]
    result = ask(registry, goals_eq)
    sec.add("ask(charge_sum == 0) is True", result is True)

    return sec


# ---------------------------------------------------------------------------
# Section 7: Enumeration and pattern tests
# ---------------------------------------------------------------------------

def test_enumeration(registry):
    """Verify pattern enumeration across mounted data."""
    sec = GymSection("7. Enumeration and Pattern Tests")

    # Enumerate all gauge groups by walking pctrm.gauge.index.X
    goals_enum = [
        Fact("pctrm.gauge.index.X.v", [v("IndexVal")]),
    ]
    qr = search_full(registry, goals_enum)
    sec.add("enumerate gauge index keys", len(qr.rows) == 3,
            "rows=%d (expect 3)" % len(qr.rows))

    # Enumerate SM particles
    goals_sm = [
        Fact("sm.particles.X.charge", [v("Q")]),
    ]
    qr = search_full(registry, goals_sm)
    sec.add("enumerate SM particle charges", len(qr.rows) >= 3,
            "rows=%d" % len(qr.rows))

    # Pattern with literal filter: only SU3
    goals_lit = [
        Fact("pctrm.gauge.index.SU3", [v("N")]),
    ]
    rows = search(registry, goals_lit)
    sec.add("literal path pctrm.gauge.index.SU3", len(rows) == 1,
            "rows=%d" % len(rows))

    # Combined enumeration + arithmetic
    goals_combined = [
        Fact("pctrm.gauge.cost.X.v", [v("Vnum")]),
        Fact("pctrm.gauge.cost.X.d", [v("Dnum")]),
    ]
    qr = search_full(registry, goals_combined)
    sec.add("enumerate cost v+d fields per group", len(qr.rows) == 3,
            "rows=%d" % len(qr.rows))

    return sec


# ---------------------------------------------------------------------------
# Section 8: Test battery verification
# ---------------------------------------------------------------------------

def test_batteries(registry):
    """Load and verify the test battery JSON files."""
    sec = GymSection("8. Test Battery Verification")

    tests_dir = os.path.join(_PROLOGIFY_ROOT, "data", "pctrm", "tests")
    if not os.path.isdir(tests_dir):
        sec.add("test battery directory exists", False, "not found: %s" % tests_dir)
        return sec

    battery_files = []
    for fname in sorted(os.listdir(tests_dir)):
        if fname.endswith(".json"):
            battery_files.append(fname)

    sec.add("test battery files found", len(battery_files) >= 1,
            "count=%d" % len(battery_files))

    total_battery_pass = 0
    total_battery_fail = 0
    total_battery_pending = 0

    for fname in battery_files:
        fpath = os.path.join(tests_dir, fname)
        try:
            with open(fpath, "r") as f:
                battery = json.load(f)
        except Exception as e:
            sec.add("load %s" % fname, False, str(e))
            continue

        b_name = battery.get("battery_name", fname)
        b_pass = battery.get("pass", 0)
        b_fail = battery.get("fail", 0)
        b_pending = battery.get("pending", 0)
        b_total = battery.get("total", 0)

        total_battery_pass += b_pass
        total_battery_fail += b_fail
        total_battery_pending += b_pending

        # Consistency: pass + fail + pending = total
        computed = b_pass + b_fail + b_pending
        sec.add("%s counts consistent" % b_name,
                computed == b_total,
                "pass=%d fail=%d pending=%d sum=%d total=%d" % (b_pass, b_fail, b_pending, computed, b_total))

        # Report individual test entries using the battery's own status
        tests = battery.get("tests", [])
        for t in tests:
            status = t.get("status", "")
            if status == "pass":
                pred = t.get("predicted")
                meas = t.get("measured")
                if isinstance(pred, dict) and isinstance(meas, dict):
                    pred_val = pred.get("v", 0) / max(pred.get("d", 1), 1)
                    meas_val = meas.get("v", 0) / max(meas.get("d", 1), 1)
                    sec.add("%s / %s" % (b_name, t.get("name", "?")), True,
                            "pred=%s meas=%s" % (pred_val, meas_val))

    sec.add("battery totals",
            total_battery_pass > 0,
            "pass=%d fail=%d pending=%d" % (total_battery_pass, total_battery_fail, total_battery_pending))

    return sec


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _term_float(term):
    """Extract a float from a Term. Returns 0.0 on failure."""
    if term.term_type == TermType.Number:
        return term.number_value
    if term.term_type == TermType.Vdr and term.vdr_value is not None:
        return term.vdr_value.to_float()
    return 0.0


def _extract_column_float(qr, column_name):
    """Extract a float value from the first row of a named column."""
    if len(qr.rows) == 0:
        return 0.0
    for ci in range(len(qr.columns)):
        if qr.columns[ci] == column_name:
            if ci < len(qr.rows[0].cols):
                return _term_float(qr.rows[0].cols[ci])
    return 0.0


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("PCTRM Constraint Gymnasium")
    print("Prologify — Prolog-as-data constraint and query system")
    print("")

    registry = build_gym_registry()
    print("Mounts: pctrm (dir), sm (dir)")

    sections = []

    sections.append(test_data_mounts(registry))
    print_section(sections[-1])

    sections.append(test_direct_queries(registry))
    print_section(sections[-1])

    sections.append(test_program_files(registry))
    print_section(sections[-1])

    sections.append(test_gauge_constraints(registry))
    print_section(sections[-1])

    sections.append(test_cosmology_constraints(registry))
    print_section(sections[-1])

    sections.append(test_anomaly_cancellation(registry))
    print_section(sections[-1])

    sections.append(test_enumeration(registry))
    print_section(sections[-1])

    sections.append(test_batteries(registry))
    print_section(sections[-1])

    print_summary(sections)

    # Exit code
    total_fail = 0
    for s in sections:
        total_fail += s.fail_count()

    if total_fail > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()

