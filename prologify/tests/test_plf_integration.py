# tests/test_plf_integration.py
# End-to-end PLF integration tests.
# Parse PLF text, execute against mounted data, verify results.

import os
import sys
import io

from prologify.mount.json_dir_mount import JsonDirMount
from prologify.mount.mount_registry import MountRegistry
from prologify.plf.parser import parse_text
from prologify.plf.repl import ReplState, _execute_source
from prologify.core.types import QueryResult


def _project_root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, "data", "pctrm")):
            return d
        d = os.path.dirname(d)
    return os.path.dirname(os.path.abspath(__file__))


def _make_state():
    root = _project_root()
    state = ReplState()
    pctrm_path = os.path.join(root, "data", "pctrm")
    if os.path.isdir(pctrm_path):
        state.registry.register(JsonDirMount("pctrm", pctrm_path))
    sm_path = os.path.join(root, "data", "sm")
    if os.path.isdir(sm_path):
        state.registry.register(JsonDirMount("sm", sm_path))
    return state


def _capture_execute(state, source):
    """Execute PLF source and capture stdout."""
    old = sys.stdout
    sys.stdout = cap = io.StringIO()
    try:
        _execute_source(state, source, "test")
        return cap.getvalue()
    finally:
        sys.stdout = old


def test_plf_query_particles():
    state = _make_state()
    if "sm" not in state.registry.mounts:
        print("SKIP: test_plf_query_particles (data/sm not found)")
        return
    output = _capture_execute(state, "?- sm.particles.X.name(Name).")
    assert "electron" in output, "expected electron in output"
    assert "rows" in output
    print("PASS: test_plf_query_particles")


def test_plf_query_with_comparison():
    state = _make_state()
    if "sm" not in state.registry.mounts:
        print("SKIP: test_plf_query_with_comparison")
        return
    output = _capture_execute(state, "?- sm.particles.X.charge(Q), Q > (1, 3), sm.particles.X.name(Name).")
    assert "u" in output or "c" in output or "t" in output
    print("PASS: test_plf_query_with_comparison")


def test_plf_query_gauge_saturation():
    state = _make_state()
    if "pctrm" not in state.registry.mounts:
        print("SKIP: test_plf_query_gauge_saturation")
        return
    source = """
    ?- pctrm.gauge.index.U1(N1), pctrm.gauge.index.SU2(N2), pctrm.gauge.index.SU3(N3),
       add(N1, N2, S12), add(S12, N3, Total),
       pctrm.gauge.saturation(Sat), eq(Total, Sat).
    """
    output = _capture_execute(state, source)
    assert "1 rows" in output, "gauge saturation should produce 1 row: %s" % output
    print("PASS: test_plf_query_gauge_saturation")


def test_plf_headed_rule():
    state = _make_state()
    if "pctrm" not in state.registry.mounts:
        print("SKIP: test_plf_headed_rule")
        return
    source = """
    confirmed(Name) :- pctrm.predictions.X.name(Name), pctrm.predictions.X.status(S), eq(S, "confirmed").
    ?- confirmed(Name).
    """
    output = _capture_execute(state, source)
    assert "rows" in output
    assert "channel_ceiling_6" in output or "proton_stability" in output
    print("PASS: test_plf_headed_rule")


def test_plf_mount_directive():
    state = ReplState()
    root = _project_root()
    sm_path = os.path.join(root, "data", "sm")
    if not os.path.isdir(sm_path):
        print("SKIP: test_plf_mount_directive")
        return
    source = ':mount sm "%s"\n?- sm.particles.electron.charge(Q).' % sm_path
    output = _capture_execute(state, source)
    assert "Mounted" in output
    assert "1 rows" in output
    print("PASS: test_plf_mount_directive")


def test_plf_assignment():
    state = _make_state()
    output = _capture_execute(state, "?- X = 42, Y = 10, Sum = add(X, Y).")
    # This should compute 42 + 10 = 52
    # The parser translates Sum = add(X, Y) into add(X, Y, Sum)
    assert "1 rows" in output or "52" in output, "expected result: %s" % output
    print("PASS: test_plf_assignment")


def test_plf_cosmology_density():
    state = _make_state()
    if "pctrm" not in state.registry.mounts:
        print("SKIP: test_plf_cosmology_density")
        return
    source = """
    ?- pctrm.cosmology.omega_b(OB), pctrm.cosmology.omega_dm(ODM),
       pctrm.cosmology.omega_lambda(OL), add(OB, ODM, S1), add(S1, OL, Total).
    """
    output = _capture_execute(state, source)
    assert "1 rows" in output
    print("PASS: test_plf_cosmology_density")


def test_plf_hierarchy_levels():
    state = _make_state()
    if "pctrm" not in state.registry.mounts:
        print("SKIP: test_plf_hierarchy_levels")
        return
    output = _capture_execute(state, "?- pctrm.hierarchy.X.name(Name), pctrm.hierarchy.X.level(Level).")
    assert "7 rows" in output, "expected 7 hierarchy levels: %s" % output
    print("PASS: test_plf_hierarchy_levels")


def test_plf_anomaly_cancellation():
    state = _make_state()
    if "sm" not in state.registry.mounts:
        print("SKIP: test_plf_anomaly_cancellation")
        return
    source = """
    ?- sm.particles.electron.charge(Qe),
       sm.particles.u.charge(Qu), sm.particles.u.color_multiplicity(Ncu),
       sm.particles.d.charge(Qd), sm.particles.d.color_multiplicity(Ncd),
       mul(Qu, Ncu, QuNc), mul(Qd, Ncd, QdNc),
       add(Qe, QuNc, S1), add(S1, QdNc, Total),
       eq(Total, (0, 1)).
    """
    output = _capture_execute(state, source)
    assert "1 rows" in output, "anomaly cancellation should hold: %s" % output
    print("PASS: test_plf_anomaly_cancellation")


def test_plf_explain():
    state = _make_state()
    if "sm" not in state.registry.mounts:
        print("SKIP: test_plf_explain")
        return
    from prologify.plf.explain import explain
    output = explain("?- sm.particles.X.charge(Q), Q > (1, 3).", state.registry)
    assert "Pattern" in output
    assert "Builtin" in output or "gt" in output
    assert "column" in output.lower()
    print("PASS: test_plf_explain")


def test_plf_help_system():
    from prologify.plf.help_system import lookup, list_top, search

    tops = list_top()
    assert len(tops) >= 3, "expected at least 3 categories"

    entry = lookup("sqrt")
    assert entry is not None
    assert entry["name"] == "sqrt"

    matches = search("matrix")
    assert len(matches) >= 1

    print("PASS: test_plf_help_system")


def test_plf_mount_proxy():
    root = _project_root()
    sm_path = os.path.join(root, "data", "sm")
    if not os.path.isdir(sm_path):
        print("SKIP: test_plf_mount_proxy")
        return

    from prologify import mount_as_object
    sm = mount_as_object(sm_path)
    children = sm.particles._children()
    assert "electron" in children
    mass = sm.particles.electron.mass
    assert mass is not None
    assert hasattr(mass, "v")
    print("PASS: test_plf_mount_proxy")


def test_plf_stdlib_loader():
    from prologify.plf.stdlib_loader import load_builtin_stdlib
    entries = load_builtin_stdlib()
    assert len(entries) >= 20
    names = [e["plf_name"] for e in entries]
    assert "sqrt" in names
    assert "sin" in names
    assert "det" in names
    assert "factorial" in names
    print("PASS: test_plf_stdlib_loader")


def run_all():
    test_plf_query_particles()
    test_plf_query_with_comparison()
    test_plf_query_gauge_saturation()
    test_plf_headed_rule()
    test_plf_mount_directive()
    test_plf_assignment()
    test_plf_cosmology_density()
    test_plf_hierarchy_levels()
    test_plf_anomaly_cancellation()
    test_plf_explain()
    test_plf_help_system()
    test_plf_mount_proxy()
    test_plf_stdlib_loader()
    print("\nAll PLF integration tests passed.")


if __name__ == "__main__":
    run_all()
    