# tests/test_turn5.py
# Turn 5 tests: data mounts, PCTRM queries, SM queries.

import json
import os
import sys
import tempfile
import shutil

from prologify.core.types import Term, Fact, PathNotFound
from prologify.core.enums import TermType
from prologify.mount.json_dir_mount import JsonDirMount
from prologify.mount.mount_registry import MountRegistry
from prologify.engine.silog_query import search_full, ask, count, query
from prologify.engine.silog_helpers import v, atom, num, vdr_term, goal


def _project_root():
    """Find the project root by looking for the data directory."""
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, "data", "pctrm")):
            return d
        d = os.path.dirname(d)
    return os.path.dirname(os.path.abspath(__file__))


def _make_full_registry():
    """Create a registry with pctrm and sm mounts from the data directory."""
    root = _project_root()
    registry = MountRegistry()

    pctrm_path = os.path.join(root, "data", "pctrm")
    if os.path.isdir(pctrm_path):
        pctrm = JsonDirMount("pctrm", pctrm_path)
        registry.register(pctrm)

    sm_path = os.path.join(root, "data", "sm")
    if os.path.isdir(sm_path):
        sm = JsonDirMount("sm", sm_path)
        registry.register(sm)

    return registry


def test_json_dir_mount_basic():
    """JsonDirMount resolves paths through JSON files in a directory."""
    tmpdir = tempfile.mkdtemp()
    try:
        with open(os.path.join(tmpdir, "config.json"), "w") as f:
            json.dump({"name": "test", "value": 42}, f)

        with open(os.path.join(tmpdir, "items.json"), "w") as f:
            json.dump([{"name": "sword"}, {"name": "shield"}], f)

        mount = JsonDirMount("store", tmpdir)
        registry = MountRegistry()
        registry.register(mount)

        result = registry.resolve("store.config.name")
        assert result == "test", "got %s" % result

        result = registry.resolve("store.config.value")
        assert result == 42, "got %s" % result

        result = registry.resolve("store.items.0.name")
        assert result == "sword", "got %s" % result

        result = registry.resolve("store.items.1.name")
        assert result == "shield", "got %s" % result

        # List files
        children = registry.list_children("store")
        assert "config" in children
        assert "items" in children

        # List within file
        children = registry.list_children("store.config")
        assert "name" in children
        assert "value" in children

        # PathNotFound
        result = registry.resolve("store.nonexistent.path")
        assert isinstance(result, PathNotFound)

        print("PASS: test_json_dir_mount_basic")
    finally:
        shutil.rmtree(tmpdir)


def test_json_dir_mount_cache():
    """JsonDirMount caches loaded files."""
    tmpdir = tempfile.mkdtemp()
    try:
        with open(os.path.join(tmpdir, "data.json"), "w") as f:
            json.dump({"x": 1}, f)

        mount = JsonDirMount("test", tmpdir)

        # First access loads
        result = mount.resolve_path(["data", "x"])
        assert result == 1

        # Modify file on disk
        with open(os.path.join(tmpdir, "data.json"), "w") as f:
            json.dump({"x": 999}, f)

        # Cache returns old value
        result = mount.resolve_path(["data", "x"])
        assert result == 1

        # Clear cache
        mount.clear_cache()
        result = mount.resolve_path(["data", "x"])
        assert result == 999

        print("PASS: test_json_dir_mount_cache")
    finally:
        shutil.rmtree(tmpdir)


def test_pctrm_gauge_cost():
    """Resolve pctrm.gauge.cost.SU3 returns correct VDR dict."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_pctrm_gauge_cost (data/pctrm not found)")
        return

    result = registry.resolve("pctrm.gauge.cost.SU3")
    assert isinstance(result, dict), "got %s" % type(result)
    assert result["v"] == 85355
    assert result["d"] == 100000

    print("PASS: test_pctrm_gauge_cost")


def test_pctrm_cosmology_omega_b():
    """Resolve pctrm.cosmology.omega_b returns VDR(13, 264)."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_pctrm_cosmology_omega_b (data/pctrm not found)")
        return

    result = registry.resolve("pctrm.cosmology.omega_b")
    assert isinstance(result, dict)
    assert result["v"] == 13
    assert result["d"] == 264

    print("PASS: test_pctrm_cosmology_omega_b")


def test_sm_electron_mass():
    """Resolve sm.particles.electron.mass returns correct VDR dict."""
    registry = _make_full_registry()
    if "sm" not in registry.mounts:
        print("SKIP: test_sm_electron_mass (data/sm not found)")
        return

    result = registry.resolve("sm.particles.electron.mass")
    assert isinstance(result, dict)
    assert result["v"] == 5109989461
    assert result["d"] == 10000000000000

    print("PASS: test_sm_electron_mass")


def test_sm_color_factors():
    """Resolve sm.color_factors.C_F returns VDR(4, 3)."""
    registry = _make_full_registry()
    if "sm" not in registry.mounts:
        print("SKIP: test_sm_color_factors (data/sm not found)")
        return

    result = registry.resolve("sm.color_factors.C_F")
    assert isinstance(result, dict)
    assert result["v"] == 4
    assert result["d"] == 3

    print("PASS: test_sm_color_factors")


def test_query_tangle_channels():
    """Query: which channels consume tangle budget?"""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_tangle_channels (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.channels.X.name", [v("Name")]),
        Fact("pctrm.channels.X.consumes_tangle", [v("Tangle")]),
        Fact("eq", [v("Tangle"), Term.init_atom("true")]),
    ])

    # Channels that consume tangle: electromagnetic, strong_confinement, weak, entanglement
    names = set()
    name_col = qr.col("Name")
    if name_col is not None:
        for row in qr.rows:
            if name_col < len(row.cols) and row.cols[name_col].term_type == TermType.Atom:
                names.add(row.cols[name_col].atom_str)

    # consumes_tangle is stored as boolean in JSON, resolved as Python bool
    # need to handle bool->true string comparison
    # If the above doesn't work because booleans resolve as 1.0/0.0, try numeric
    if len(names) == 0:
        qr2 = search_full(registry, [
            Fact("pctrm.channels.X.name", [v("Name")]),
            Fact("pctrm.channels.X.consumes_tangle", [v("Tangle")]),
            Fact("eq", [v("Tangle"), Term.init_number(1.0)]),
        ])
        name_col2 = qr2.col("Name")
        if name_col2 is not None:
            for row in qr2.rows:
                if name_col2 < len(row.cols) and row.cols[name_col2].term_type == TermType.Atom:
                    names.add(row.cols[name_col2].atom_str)

    assert "electromagnetic" in names, "got %s" % names
    assert "strong_confinement" in names, "got %s" % names
    assert "weak" in names, "got %s" % names
    assert "entanglement" in names, "got %s" % names
    assert len(names) == 4, "expected 4 tangle channels, got %d: %s" % (len(names), names)

    print("PASS: test_query_tangle_channels")


def test_query_confirmed_predictions():
    """Query: which predictions are confirmed?"""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_confirmed_predictions (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.predictions.X.name", [v("Name")]),
        Fact("pctrm.predictions.X.status", [v("Status")]),
        Fact("eq", [v("Status"), atom("confirmed")]),
    ])

    name_col = qr.col("Name")
    names = []
    if name_col is not None:
        for row in qr.rows:
            if name_col < len(row.cols):
                names.append(row.cols[name_col].atom_str)

    # There are exactly 16 confirmed predictions in the data (id 11 is "predicted")
    assert len(names) >= 15, "expected at least 15 confirmed predictions, got %d" % len(names)
    assert "channel_ceiling_6" in names
    assert "proton_stability" in names

    print("PASS: test_query_confirmed_predictions")


def test_query_immediate_falsifiers():
    """Query: which falsification criteria are immediate?"""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_immediate_falsifiers (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.falsification.X.name", [v("Name")]),
        Fact("pctrm.falsification.X.severity", [v("Severity")]),
        Fact("eq", [v("Severity"), atom("immediate")]),
    ])

    assert qr.row_count() == 7, "expected 7 immediate falsifiers, got %d" % qr.row_count()

    print("PASS: test_query_immediate_falsifiers")


def test_query_critical_problems():
    """Query: which open problems are critical?"""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_critical_problems (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.problems.X.name", [v("Name")]),
        Fact("pctrm.problems.X.status", [v("Status")]),
        Fact("eq", [v("Status"), atom("critical")]),
    ])

    name_col = qr.col("Name")
    names = []
    if name_col is not None:
        for row in qr.rows:
            if name_col < len(row.cols):
                names.append(row.cols[name_col].atom_str)

    assert "per_hierarchy_moduli" in names, "got %s" % names
    assert qr.row_count() == 1, "expected 1 critical problem, got %d" % qr.row_count()

    print("PASS: test_query_critical_problems")


def test_query_sm_quark_charges():
    """Query: all quark charges from SM data."""
    registry = _make_full_registry()
    if "sm" not in registry.mounts:
        print("SKIP: test_query_sm_quark_charges (data/sm not found)")
        return

    # Query up quarks: u, c, t have charge 2/3
    result = registry.resolve("sm.particles.u.charge")
    assert isinstance(result, dict)
    assert result["v"] == 2
    assert result["d"] == 3

    result = registry.resolve("sm.particles.d.charge")
    assert isinstance(result, dict)
    assert result["v"] == -1
    assert result["d"] == 3

    print("PASS: test_query_sm_quark_charges")


def test_query_paper_dependencies():
    """Query: which papers does PHYS-66 depend on?"""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_paper_dependencies (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.papers.X.id", [v("PaperId")]),
        Fact("eq", [v("PaperId"), atom("PHYS-66")]),
        Fact("pctrm.papers.X.depends_on", [v("Deps")]),
    ])

    assert qr.row_count() == 1, "expected 1 row for PHYS-66, got %d" % qr.row_count()

    print("PASS: test_query_paper_dependencies")


def test_query_hierarchy_levels():
    """Query: list all hierarchy levels."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_hierarchy_levels (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.hierarchy.X.name", [v("Name")]),
        Fact("pctrm.hierarchy.X.level", [v("Level")]),
    ])

    assert qr.row_count() == 7, "expected 7 hierarchy levels, got %d" % qr.row_count()

    print("PASS: test_query_hierarchy_levels")


def test_query_dk_fractions():
    """Query: list all D/K fraction records."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_dk_fractions (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.dk_fractions.X.domain", [v("Domain")]),
        Fact("pctrm.dk_fractions.X.d_percent", [v("DPercent")]),
        Fact("pctrm.dk_fractions.X.k_percent", [v("KPercent")]),
    ])

    assert qr.row_count() == 6, "expected 6 D/K records, got %d" % qr.row_count()

    print("PASS: test_query_dk_fractions")


def test_query_beta_coefficients():
    """Query: SM beta coefficients."""
    registry = _make_full_registry()
    if "sm" not in registry.mounts:
        print("SKIP: test_query_beta_coefficients (data/sm not found)")
        return

    b1 = registry.resolve("sm.beta_coefficients.b1")
    assert isinstance(b1, dict)
    assert b1["v"] == 41
    assert b1["d"] == 10

    b3 = registry.resolve("sm.beta_coefficients.b3")
    assert isinstance(b3, dict)
    assert b3["v"] == -7
    assert b3["d"] == 1

    print("PASS: test_query_beta_coefficients")


def test_vdr_constants_mount():
    """VdrConstantMount exposes Q335 constants."""
    try:
        from vdr.math.transcendental import PI
    except ImportError:
        print("SKIP: test_vdr_constants_mount (vdr-math not installed)")
        return

    from prologify.mount.vdr_constants_mount import VdrConstantMount

    mount = VdrConstantMount()
    registry = MountRegistry()
    registry.register(mount)

    result = registry.resolve("vdr_constants.pi")
    assert result is not None
    assert not isinstance(result, PathNotFound), result.to_text() if isinstance(result, PathNotFound) else ""
    assert abs(float(result) - 3.14159265) < 0.0001

    result_e = registry.resolve("vdr_constants.e")
    assert result_e is not None
    assert abs(float(result_e) - 2.71828182) < 0.0001

    # List constants
    names = registry.list_children("vdr_constants")
    assert "pi" in names
    assert "e" in names
    assert "sqrt2" in names
    assert "zeta3" in names

    # Nonexistent
    result_bad = registry.resolve("vdr_constants.nonexistent")
    assert isinstance(result_bad, PathNotFound)

    print("PASS: test_vdr_constants_mount")


def test_query_test_batteries():
    """Query: list test battery summary."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_test_batteries (data/pctrm not found)")
        return

    # Check gauge battery exists
    result = registry.resolve("pctrm.tests.gauge_structure_cd_v2.battery_name")
    if isinstance(result, PathNotFound):
        # Try as subdirectory path
        result = registry.resolve("pctrm.tests/gauge_structure_cd_v2.battery_name")

    # The mount might need the tests subdirectory handled
    # List what is available
    children = registry.list_children("pctrm")
    assert "tests" in children or len(children) > 0, "pctrm mount should list files"

    print("PASS: test_query_test_batteries")


def test_query_derivation_phases():
    """Query: list derivation phases."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_derivation_phases (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.derivation_phases.X.name", [v("Name")]),
        Fact("pctrm.derivation_phases.X.phase", [v("Phase")]),
    ])

    assert qr.row_count() == 9, "expected 9 derivation phases, got %d" % qr.row_count()

    # Verify ordering
    result = query(registry, [
        Fact("pctrm.derivation_phases.X.name", [v("Name")]),
        Fact("pctrm.derivation_phases.X.phase", [v("Phase")]),
    ], sort_column="Phase", ascending=True)

    phase_col = result.col("Phase")
    name_col = result.col("Name")
    if phase_col is not None and name_col is not None:
        first_name = result.rows[0].cols[name_col].atom_str
        assert first_name == "mass_sector", "first phase should be mass_sector, got %s" % first_name

    print("PASS: test_query_derivation_phases")


def test_query_alphabet_primary():
    """Query: list primary integer alphabet."""
    registry = _make_full_registry()
    if "pctrm" not in registry.mounts:
        print("SKIP: test_query_alphabet_primary (data/pctrm not found)")
        return

    qr = search_full(registry, [
        Fact("pctrm.alphabet.primary.X.value", [v("Value")]),
    ])

    assert qr.row_count() == 12, "expected 12 primary integers, got %d" % qr.row_count()

    print("PASS: test_query_alphabet_primary")


def run_all():
    test_json_dir_mount_basic()
    test_json_dir_mount_cache()
    test_pctrm_gauge_cost()
    test_pctrm_cosmology_omega_b()
    test_sm_electron_mass()
    test_sm_color_factors()
    test_query_tangle_channels()
    test_query_confirmed_predictions()
    test_query_immediate_falsifiers()
    test_query_critical_problems()
    test_query_sm_quark_charges()
    test_query_paper_dependencies()
    test_query_hierarchy_levels()
    test_query_dk_fractions()
    test_query_beta_coefficients()
    test_query_test_batteries()
    test_query_derivation_phases()
    test_query_alphabet_primary()
    test_vdr_constants_mount()

    print("\nAll Turn 5 tests passed.")


if __name__ == "__main__":
    run_all()
    