# tests/test_experiments.py
# Tests for the experiment system: mount, runner, provenance, path fallback.

import json
import os
import sys
import shutil
import tempfile

_pkg_dir = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(os.path.dirname(_pkg_dir))
if _root not in sys.path:
    sys.path.insert(0, _root)


def _make_temp_experiments():
    """Create a temporary experiments directory with test data."""
    tmp = tempfile.mkdtemp(prefix="prologify_test_exp_")
    
    # Experiment 1: simple arithmetic
    exp1_dir = os.path.join(tmp, "simple_add")
    os.makedirs(exp1_dir)
    
    input1 = {
        "metadata": {
            "name": "simple_add",
            "description": "Add two values",
            "dependencies": [],
        },
        "data": {
            "a": {"value": {"v": 1, "d": 3, "r": 0}, "unit": "dimensionless", "source": "test"},
            "b": {"value": {"v": 1, "d": 6, "r": 0}, "unit": "dimensionless", "source": "test"},
        },
        "import": {},
    }
    with open(os.path.join(exp1_dir, "input.json"), "w") as f:
        json.dump(input1, f)
    
    with open(os.path.join(exp1_dir, "experiment.py"), "w") as f:
        f.write("""from vdr import VDR
class SimpleAdd:
    def run(self, ctx):
        return {"sum": ctx["a"] + ctx["b"]}
    def report(self, results):
        return ["  sum = %s" % results["sum"].bracket()]
""")

    # Experiment 2: depends on experiment 1
    exp2_dir = os.path.join(tmp, "double_sum")
    os.makedirs(exp2_dir)
    
    input2 = {
        "metadata": {
            "name": "double_sum",
            "description": "Double the sum from simple_add",
            "dependencies": ["simple_add"],
        },
        "data": {},
        "import": {
            "the_sum": {"experiment": "simple_add", "key": "sum"},
        },
    }
    with open(os.path.join(exp2_dir, "input.json"), "w") as f:
        json.dump(input2, f)
    
    with open(os.path.join(exp2_dir, "experiment.py"), "w") as f:
        f.write("""from vdr import VDR
class DoubleSum:
    def run(self, ctx):
        return {"doubled": ctx["the_sum"] * VDR(2)}
    def report(self, results):
        return ["  doubled = %s" % results["doubled"].bracket()]
""")

    # Experiment 3: PLF-based
    exp3_dir = os.path.join(tmp, "plf_add")
    os.makedirs(exp3_dir)
    
    input3 = {
        "metadata": {
            "name": "plf_add",
            "description": "PLF experiment adding two values",
            "dependencies": [],
        },
        "data": {
            "x": {"value": {"v": 2, "d": 3, "r": 0}, "unit": "dimensionless", "source": "test"},
            "y": {"value": {"v": 1, "d": 4, "r": 0}, "unit": "dimensionless", "source": "test"},
        },
        "import": {},
    }
    with open(os.path.join(exp3_dir, "input.json"), "w") as f:
        json.dump(input3, f)
    
    with open(os.path.join(exp3_dir, "experiment.plf"), "w") as f:
        f.write('?- input.x(X), input.y(Y), Sum = X + Y.\n')
        f.write(':output total Sum "x + y"\n')

    # Experiment 4: has register() method
    exp4_dir = os.path.join(tmp, "with_functions")
    os.makedirs(exp4_dir)
    
    input4 = {
        "metadata": {
            "name": "with_functions",
            "description": "Experiment that registers functions",
            "dependencies": [],
        },
        "data": {
            "base": {"value": 10, "unit": "dimensionless", "source": "test"},
        },
        "import": {},
    }
    with open(os.path.join(exp4_dir, "input.json"), "w") as f:
        json.dump(input4, f)
    
    with open(os.path.join(exp4_dir, "experiment.py"), "w") as f:
        f.write("""from vdr import VDR
class WithFunctions:
    def run(self, ctx):
        return {"result": ctx["base"] * VDR(2)}
    def report(self, results):
        return ["  result = %s" % results["result"].bracket()]
    def register(self):
        return {
            "triple": {
                "function": self._triple,
                "args_in": [{"name": "val", "type": "vdr"}],
                "args_out": [{"name": "result", "type": "vdr"}],
            },
        }
    def _triple(self, val):
        return val * VDR(3)
""")

    # Experiment 5: value format variants
    exp5_dir = os.path.join(tmp, "value_formats")
    os.makedirs(exp5_dir)
    
    input5 = {
        "metadata": {
            "name": "value_formats",
            "description": "Test all value input formats",
            "dependencies": [],
        },
        "data": {
            "vdr_dict": {"value": {"v": 7, "d": 11, "r": 0}, "unit": "dimensionless", "source": "test"},
            "raw_int": {"value": 42, "unit": "dimensionless", "source": "test"},
            "raw_float": {"value": 3.14, "unit": "dimensionless", "source": "test"},
            "string_decimal": {"value": "0.938272081", "unit": "GeV", "source": "CODATA"},
        },
        "import": {},
    }
    with open(os.path.join(exp5_dir, "input.json"), "w") as f:
        json.dump(input5, f)
    
    with open(os.path.join(exp5_dir, "experiment.py"), "w") as f:
        f.write("""from vdr import VDR
class ValueFormats:
    def run(self, ctx):
        return {
            "from_vdr": ctx["vdr_dict"],
            "from_int": ctx["raw_int"],
            "from_float": ctx["raw_float"],
            "from_string": ctx["string_decimal"],
        }
    def report(self, results):
        lines = []
        for k in sorted(results.keys()):
            v = results[k]
            lines.append("  %s = %s" % (k, v.bracket()))
        return lines
""")

    return tmp


def _cleanup(tmp):
    shutil.rmtree(tmp, ignore_errors=True)


# --- Test: parse_value_field ---

def test_parse_value_field():
    from prologify.mount.experiment_mount import parse_value_field
    
    # VDR dict
    r = parse_value_field({"v": 1, "d": 3, "r": 0})
    assert r == {"v": 1, "d": 3, "r": 0}, "vdr dict: %s" % r
    
    # Raw int
    r = parse_value_field(42)
    assert r == {"v": 42, "d": 1, "r": 0}, "raw int: %s" % r
    
    # Raw float
    r = parse_value_field(3.14)
    assert r is not None, "raw float returned None"
    assert r["d"] > 1, "raw float denominator: %s" % r
    
    # String decimal
    r = parse_value_field("0.5")
    assert r == {"v": 1, "d": 2, "r": 0}, "string decimal: %s" % r
    
    # None input
    r = parse_value_field(None)
    assert r is None, "None should return None"
    
    print("  PASS  parse_value_field")


# --- Test: ExperimentMount resolve and list ---

def test_experiment_mount_resolve():
    from prologify.mount.experiment_mount import ExperimentMount
    from prologify.core.types import PathNotFound
    
    tmp = _make_temp_experiments()
    try:
        em = ExperimentMount("experiment", [tmp])
        
        # List experiments
        names = em._list_experiments()
        assert "simple_add" in names, "simple_add not listed: %s" % names
        assert "double_sum" in names, "double_sum not listed"
        assert "plf_add" in names, "plf_add not listed"
        
        # List children at root
        children = em.list_children([])
        assert "simple_add" in children, "simple_add not in children"
        
        # List children of experiment
        children = em.list_children(["simple_add"])
        assert "input" in children, "input not in children: %s" % children
        assert "output" in children, "output not in children"
        assert "status" in children, "status not in children"
        
        # List input keys
        children = em.list_children(["simple_add", "input"])
        assert "a" in children, "a not in input children: %s" % children
        assert "b" in children, "b not in input children"
        
        # Resolve input value
        val = em.resolve_path(["simple_add", "input", "a"])
        assert isinstance(val, dict), "input value not dict: %s" % type(val)
        assert val.get("v") == 1, "v != 1: %s" % val
        assert val.get("d") == 3, "d != 3: %s" % val
        
        # Resolve input field
        unit = em.resolve_path(["simple_add", "input", "a", "unit"])
        assert unit == "dimensionless", "unit: %s" % unit
        
        # Status before run
        status = em.resolve_path(["simple_add", "status"])
        assert status == "pending", "status before run: %s" % status
        
        # Metadata
        name = em.resolve_path(["simple_add", "metadata", "name"])
        assert name == "simple_add", "metadata name: %s" % name
        
        # Nonexistent experiment
        val = em.resolve_path(["nonexistent", "status"])
        assert isinstance(val, PathNotFound), "nonexistent should be PathNotFound"
        
        print("  PASS  experiment_mount_resolve")
    finally:
        _cleanup(tmp)


# --- Test: ExperimentMount set_value ---

def test_experiment_mount_set_value():
    from prologify.mount.experiment_mount import ExperimentMount
    
    tmp = _make_temp_experiments()
    try:
        em = ExperimentMount("experiment", [tmp])
        
        # Update existing value
        ok = em.set_value(["simple_add", "input", "a", "value"], {"v": 5, "d": 7, "r": 0})
        assert ok, "set_value failed"
        
        # Verify the change
        em.invalidate("simple_add")
        val = em.resolve_path(["simple_add", "input", "a"])
        assert val.get("v") == 5, "v after set: %s" % val
        assert val.get("d") == 7, "d after set: %s" % val
        
        # Create new entry
        ok = em.set_value(["simple_add", "input", "c", "value"], {"v": 99, "d": 1, "r": 0})
        assert ok, "create new entry failed"
        
        em.invalidate("simple_add")
        val = em.resolve_path(["simple_add", "input", "c"])
        assert val.get("v") == 99, "new entry v: %s" % val
        
        # Update unit
        ok = em.set_value(["simple_add", "input", "c", "unit"], "MeV")
        assert ok, "set unit failed"
        
        em.invalidate("simple_add")
        unit = em.resolve_path(["simple_add", "input", "c", "unit"])
        assert unit == "MeV", "unit after set: %s" % unit
        
        # Cannot write to output
        ok = em.set_value(["simple_add", "output", "sum", "value"], {"v": 0, "d": 1, "r": 0})
        assert not ok, "should not write to output"
        
        print("  PASS  experiment_mount_set_value")
    finally:
        _cleanup(tmp)


# --- Test: run Python experiment ---

def test_run_python_experiment():
    from prologify.experiment.runner import run_experiment
    
    tmp = _make_temp_experiments()
    try:
        r = run_experiment("simple_add", [tmp])
        assert r.success, "run failed: %s" % r.error
        assert "sum" in r.results, "sum not in results"
        
        sum_val = r.results["sum"]
        # 1/3 + 1/6 = 1/2
        assert sum_val.v == 1, "sum v: %s" % sum_val.v
        assert sum_val.d == 2, "sum d: %s" % sum_val.d
        
        assert len(r.report_lines) > 0, "no report lines"
        
        # Check output.json was written
        output_path = os.path.join(tmp, "simple_add", "output.json")
        assert os.path.isfile(output_path), "output.json not written"
        
        with open(output_path, "r") as f:
            output = json.load(f)
        assert "results" in output, "no results in output.json"
        assert "sum" in output["results"], "sum not in output results"
        assert output["results"]["sum"]["value"]["v"] == 1, "output v"
        assert output["results"]["sum"]["value"]["d"] == 2, "output d"
        assert output["metadata"]["input_hash"] != "", "no input hash"
        
        print("  PASS  run_python_experiment")
    finally:
        _cleanup(tmp)


# --- Test: provenance tracking ---

def test_provenance_tracking():
    from prologify.experiment.runner import run_experiment
    
    tmp = _make_temp_experiments()
    try:
        r = run_experiment("simple_add", [tmp])
        assert r.success, "run failed: %s" % r.error
        
        # Both a and b should be in provenance
        assert "a" in r.provenance, "a not in provenance"
        assert "b" in r.provenance, "b not in provenance"
        assert r.provenance["a"]["source"] == "local", "a source: %s" % r.provenance["a"]["source"]
        assert r.provenance["a"]["citation"] == "test", "a citation: %s" % r.provenance["a"]["citation"]
        
        print("  PASS  provenance_tracking")
    finally:
        _cleanup(tmp)


# --- Test: cross-experiment import ---

def test_cross_experiment_import():
    from prologify.experiment.runner import run_experiment
    
    tmp = _make_temp_experiments()
    try:
        # Run dependency first
        r1 = run_experiment("simple_add", [tmp])
        assert r1.success, "simple_add failed: %s" % r1.error
        
        # Run dependent experiment
        r2 = run_experiment("double_sum", [tmp])
        assert r2.success, "double_sum failed: %s" % r2.error
        assert "doubled" in r2.results, "doubled not in results"
        
        doubled = r2.results["doubled"]
        # (1/2) * 2 = 1
        assert doubled.v == 1, "doubled v: %s" % doubled.v
        assert doubled.d == 1, "doubled d: %s" % doubled.d
        
        # Provenance should show the import
        assert "the_sum" in r2.provenance, "the_sum not in provenance"
        assert "experiment/simple_add" in r2.provenance["the_sum"]["source"], \
            "import source: %s" % r2.provenance["the_sum"]["source"]
        
        print("  PASS  cross_experiment_import")
    finally:
        _cleanup(tmp)


# --- Test: dependency ordering ---

def test_dependency_ordering():
    from prologify.experiment.runner import _build_dependency_order
    
    tmp = _make_temp_experiments()
    try:
        ordered, err = _build_dependency_order([tmp])
        assert err == "", "dependency error: %s" % err
        
        # simple_add must come before double_sum
        idx_simple = ordered.index("simple_add")
        idx_double = ordered.index("double_sum")
        assert idx_simple < idx_double, "simple_add must run before double_sum"
        
        print("  PASS  dependency_ordering")
    finally:
        _cleanup(tmp)


# --- Test: status detection ---

def test_status_detection():
    from prologify.mount.experiment_mount import ExperimentMount
    from prologify.experiment.runner import run_experiment
    
    tmp = _make_temp_experiments()
    try:
        em = ExperimentMount("experiment", [tmp])
        
        # Before run: pending
        assert em._experiment_status("simple_add") == "pending"
        
        # Run
        r = run_experiment("simple_add", [tmp], em)
        assert r.success
        
        # After run: done
        assert em._experiment_status("simple_add") == "done"
        
        # Modify input to make it stale
        em.set_value(["simple_add", "input", "a", "value"], {"v": 99, "d": 1, "r": 0})
        em.invalidate("simple_add")
        
        assert em._experiment_status("simple_add") == "stale"
        
        print("  PASS  status_detection")
    finally:
        _cleanup(tmp)


# --- Test: value format variants ---

def test_value_formats():
    from prologify.experiment.runner import run_experiment
    
    tmp = _make_temp_experiments()
    try:
        r = run_experiment("value_formats", [tmp])
        assert r.success, "run failed: %s" % r.error
        
        # VDR dict input
        assert r.results["from_vdr"].v == 7, "vdr v: %s" % r.results["from_vdr"].v
        assert r.results["from_vdr"].d == 11, "vdr d: %s" % r.results["from_vdr"].d
        
        # Raw int
        assert r.results["from_int"].v == 42, "int v: %s" % r.results["from_int"].v
        assert r.results["from_int"].d == 1, "int d: %s" % r.results["from_int"].d
        
        # Raw float: 3.14 -> VDR(157, 50)
        assert r.results["from_float"].d > 1, "float should have d > 1"
        f_val = r.results["from_float"].to_float()
        assert abs(f_val - 3.14) < 0.001, "float value: %s" % f_val
        
        # String decimal
        f_val = r.results["from_string"].to_float()
        assert abs(f_val - 0.938272081) < 0.0000001, "string value: %s" % f_val
        
        print("  PASS  value_formats")
    finally:
        _cleanup(tmp)


# --- Test: annotated return values ---

def test_annotated_results():
    from prologify.experiment.runner import run_experiment
    
    tmp = _make_temp_experiments()
    try:
        # Use the built-in example_anomaly pattern: create an experiment with annotated output
        exp_dir = os.path.join(tmp, "annotated")
        os.makedirs(exp_dir)
        
        input_data = {
            "metadata": {"name": "annotated", "description": "test", "dependencies": []},
            "data": {"val": {"value": {"v": 1, "d": 1, "r": 0}, "unit": "x", "source": "test"}},
            "import": {},
        }
        with open(os.path.join(exp_dir, "input.json"), "w") as f:
            json.dump(input_data, f)
        
        with open(os.path.join(exp_dir, "experiment.py"), "w") as f:
            f.write("""from vdr import VDR
class Annotated:
    def run(self, ctx):
        return {
            "plain": ctx["val"],
            "noted": {"value": ctx["val"] * VDR(2), "notes": "This has a note."},
        }
    def report(self, results):
        return ["  plain = %s" % results["plain"].bracket()]
""")
        
        r = run_experiment("annotated", [tmp])
        assert r.success, "run failed: %s" % r.error
        
        # Check output.json has notes
        output_path = os.path.join(exp_dir, "output.json")
        with open(output_path, "r") as f:
            output = json.load(f)
        
        assert output["results"]["plain"]["notes"] is None, "plain should have no notes"
        assert output["results"]["noted"]["notes"] == "This has a note.", \
            "noted notes: %s" % output["results"]["noted"]["notes"]
        
        print("  PASS  annotated_results")
    finally:
        _cleanup(tmp)


# --- Test: function registration ---

def test_function_registration():
    from prologify.experiment.runner import load_experiment, register_experiment_functions
    from prologify.plf.importer import FunctionRegistry
    
    tmp = _make_temp_experiments()
    try:
        instance, err = load_experiment("with_functions", [tmp])
        assert instance is not None, "load failed: %s" % err
        
        fn_reg = FunctionRegistry()
        count = register_experiment_functions("with_functions", instance, fn_reg)
        assert count == 1, "expected 1 function, got %d" % count
        
        rf = fn_reg.lookup("with_functions.triple")
        assert rf is not None, "with_functions.triple not registered"
        assert rf.plf_name == "with_functions.triple"
        
        # Call the function
        from vdr import VDR
        fn = fn_reg.resolve_callable(rf)
        result = fn(VDR(5))
        assert result == VDR(15), "triple(5) = %s" % result
        
        print("  PASS  function_registration")
    finally:
        _cleanup(tmp)


# --- Test: create experiment ---

def test_create_experiment():
    from prologify.mount.experiment_mount import ExperimentMount
    
    tmp = tempfile.mkdtemp(prefix="prologify_test_create_")
    try:
        em = ExperimentMount("experiment", [tmp])
        exp_dir = em.create_experiment("my_new_exp")
        assert exp_dir is not None, "create returned None"
        assert os.path.isdir(exp_dir), "dir not created"
        assert os.path.isfile(os.path.join(exp_dir, "input.json")), "input.json not created"
        assert os.path.isfile(os.path.join(exp_dir, "experiment.py")), "experiment.py not created"
        
        # Verify input.json is valid
        with open(os.path.join(exp_dir, "input.json"), "r") as f:
            data = json.load(f)
        assert data["metadata"]["name"] == "my_new_exp", "name: %s" % data["metadata"]["name"]
        
        # Cannot create duplicate
        exp_dir2 = em.create_experiment("my_new_exp")
        assert exp_dir2 is None, "duplicate create should fail"
        
        print("  PASS  create_experiment")
    finally:
        _cleanup(tmp)


# --- Test: path fallback ---

def test_path_fallback():
    from prologify.mount.path_fallback import resolve_mount_path
    
    # Existing path in package
    resolved, tried = resolve_mount_path("data/sm")
    # Should find it somewhere
    if resolved is not None:
        assert os.path.isdir(resolved), "resolved not a dir: %s" % resolved
        print("  PASS  path_fallback (found data/sm at %s)" % resolved)
    else:
        # Acceptable if not in CWD — just check tried list
        assert tried is not None, "tried should not be None"
        assert len(tried) == 3, "should try 3 paths: %s" % tried
        print("  PASS  path_fallback (data/sm not found, tried %d paths)" % len(tried))
    
    # Nonexistent path
    resolved, tried = resolve_mount_path("nonexistent_dir_xyz")
    assert resolved is None, "nonexistent should not resolve"
    assert len(tried) == 3, "should try 3 paths"
    
    print("  PASS  path_fallback")


# --- Test: input hash staleness ---

def test_input_hash():
    from prologify.mount.experiment_mount import compute_input_hash
    
    tmp = _make_temp_experiments()
    try:
        input_path = os.path.join(tmp, "simple_add", "input.json")
        
        h1 = compute_input_hash(input_path)
        assert len(h1) == 64, "hash length: %d" % len(h1)
        
        h2 = compute_input_hash(input_path)
        assert h1 == h2, "same file different hash"
        
        # Modify the file
        with open(input_path, "r") as f:
            data = json.load(f)
        data["data"]["a"]["value"]["v"] = 999
        with open(input_path, "w") as f:
            json.dump(data, f)
        
        h3 = compute_input_hash(input_path)
        assert h3 != h1, "modified file should have different hash"
        
        print("  PASS  input_hash")
    finally:
        _cleanup(tmp)


# --- Run all ---

def run_all():
    print("")
    print("Experiment System Tests")
    print("=" * 40)
    
    tests = [
        ("parse_value_field", test_parse_value_field),
        ("experiment_mount_resolve", test_experiment_mount_resolve),
        ("experiment_mount_set_value", test_experiment_mount_set_value),
        ("run_python_experiment", test_run_python_experiment),
        ("provenance_tracking", test_provenance_tracking),
        ("cross_experiment_import", test_cross_experiment_import),
        ("dependency_ordering", test_dependency_ordering),
        ("status_detection", test_status_detection),
        ("value_formats", test_value_formats),
        ("annotated_results", test_annotated_results),
        ("function_registration", test_function_registration),
        ("create_experiment", test_create_experiment),
        ("path_fallback", test_path_fallback),
        ("input_hash", test_input_hash),
    ]
    
    passed = 0
    failed = 0
    
    for name, fn in tests:
        try:
            fn()
            passed += 1
        except Exception as e:
            print("  FAIL  %s: %s" % (name, e))
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("")
    print("Results: %d passed, %d failed, %d total" % (passed, failed, len(tests)))
    print("")
    return failed == 0


if __name__ == "__main__":
    ok = run_all()
    if not ok:
        sys.exit(1)
        