# experiment/runner.py
# Experiment runner: load, resolve imports, execute, write output.
# Handles Python experiments (experiment.py) and PLF experiments (experiment.plf).
# Provenance tracking through TrackingDict.

import json
import os
import sys
import time
import hashlib
import importlib
import importlib.util


class TrackingDict(dict):
    """Dict subclass that records which keys were accessed."""

    def __init__(self, *args, **kwargs):
        dict.__init__(self, *args, **kwargs)
        self._accessed = set()

    def __getitem__(self, key):
        self._accessed.add(key)
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        if key in self:
            self._accessed.add(key)
            return dict.__getitem__(self, key)
        return default

    def accessed_keys(self):
        """Return the set of keys that were read."""
        return set(self._accessed)


class RunResult:
    """Output of running one experiment."""

    def __init__(self):
        self.name = ""
        self.success = False
        self.error = ""
        self.results = {}
        self.report_lines = []
        self.duration_ms = 0
        self.provenance = {}


def _vdr_dict_to_obj(vdr_dict):
    """Convert a VDR dict to a VDR object. Returns VDR or None."""
    try:
        from vdr import VDR
        v = vdr_dict.get("v", 0)
        d = vdr_dict.get("d", 1)
        r = vdr_dict.get("r", 0)
        return VDR(v, d, r)
    except ImportError:
        return None


def _vdr_obj_to_dict(vdr_obj):
    """Convert a VDR object to a serialisable dict."""
    return {"v": vdr_obj.v, "d": vdr_obj.d, "r": 0}


def _parse_value_field(raw):
    """Convert a value field to a VDR object.
    Accepts VDR dict, raw int, raw float, string decimal.
    Returns a VDR object or None."""
    from prologify.mount.experiment_mount import parse_value_field
    vdr_dict = parse_value_field(raw)
    if vdr_dict is None:
        return None
    return _vdr_dict_to_obj(vdr_dict)


def _load_input(exp_dir):
    """Load input.json from an experiment directory.
    Returns the parsed dict or None."""
    input_path = os.path.join(exp_dir, "input.json")
    if not os.path.isfile(input_path):
        return None
    try:
        with open(input_path, "r") as f:
            return json.load(f)
    except (IOError, ValueError) as e:
        sys.stderr.write("Runner: failed to load %s: %s\n" % (input_path, e))
        return None


def _load_output(exp_dir):
    """Load output.json from an experiment directory.
    Returns the parsed dict or None."""
    output_path = os.path.join(exp_dir, "output.json")
    if not os.path.isfile(output_path):
        return None
    try:
        with open(output_path, "r") as f:
            return json.load(f)
    except (IOError, ValueError) as e:
        return None


def _compute_input_hash(exp_dir):
    """Compute SHA-256 hash of the input.json file."""
    input_path = os.path.join(exp_dir, "input.json")
    try:
        with open(input_path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except IOError:
        return ""


def _resolve_imports(input_data, experiments_root_dirs):
    """Resolve import section of input.json.
    Returns a dict of local_name -> VDR object, and a dict of
    local_name -> provenance info."""
    import_section = input_data.get("import", {})
    imported = {}
    import_provenance = {}

    for local_name, spec in import_section.items():
        if "source" in spec and spec["source"] == "vdr":
            # Import from vdr-math dataset
            canonical = spec.get("key", "")
            vdr_obj = _import_from_vdr(canonical)
            if vdr_obj is not None:
                imported[local_name] = vdr_obj
                # Find the module name for provenance
                mod_name = _find_vdr_module(canonical)
                import_provenance[local_name] = {
                    "key": local_name,
                    "source": "vdr-math/%s" % mod_name if mod_name else "vdr-math",
                    "citation": "vdr-math dataset",
                }
            else:
                sys.stderr.write("Runner: vdr import failed for '%s'\n" % canonical)

        elif "experiment" in spec:
            # Import from another experiment's output
            source_exp = spec["experiment"]
            source_key = spec.get("key", "")
            vdr_obj = _import_from_experiment(source_exp, source_key, experiments_root_dirs)
            if vdr_obj is not None:
                imported[local_name] = vdr_obj
                import_provenance[local_name] = {
                    "key": local_name,
                    "source": "experiment/%s" % source_exp,
                    "citation": "computed",
                }
            else:
                sys.stderr.write("Runner: experiment import failed: %s.%s\n" % (source_exp, source_key))

    return imported, import_provenance


def _import_from_vdr(canonical):
    """Import a value from the vdr-math dataset by canonical name.
    Returns a VDR object or None."""
    try:
        from vdr.data import v
        return v(canonical)
    except ImportError:
        sys.stderr.write("Runner: vdr-math not installed\n")
        return None
    except Exception as e:
        sys.stderr.write("Runner: vdr lookup failed for '%s': %s\n" % (canonical, e))
        return None


def _find_vdr_module(canonical):
    """Find which vdr-math module contains a canonical name.
    Returns the module name string or empty string."""
    try:
        from vdr.data import node
        n = node(canonical)
        if n is not None:
            topic = getattr(n, "topic", "")
            if topic:
                return topic
            # Fall back to key prefix
            key = getattr(n, "key", "")
            if "_" in key:
                return key.split("_")[0]
        return ""
    except Exception:
        return ""


def _import_from_experiment(exp_name, output_key, root_dirs):
    """Import a value from another experiment's output.json.
    Returns a VDR object or None."""
    for root in root_dirs:
        exp_dir = os.path.join(root, exp_name)
        output_data = _load_output(exp_dir)
        if output_data is not None:
            results = output_data.get("results", {})
            if output_key in results:
                entry = results[output_key]
                raw = entry.get("value", None)
                if raw is not None:
                    return _vdr_dict_to_obj(raw)
    return None


def _build_ctx(input_data, imported):
    """Build the context dict from local data and imports.
    Returns a TrackingDict of name -> VDR object."""
    ctx = TrackingDict()
    data_section = input_data.get("data", {})

    for key, entry in data_section.items():
        raw = entry.get("value", None)
        if raw is not None:
            vdr_obj = _parse_value_field(raw)
            if vdr_obj is not None:
                ctx[key] = vdr_obj

    # Imports override local data if names collide
    for key, vdr_obj in imported.items():
        ctx[key] = vdr_obj

    return ctx


def _build_provenance(ctx, input_data, import_provenance):
    """Compute provenance for each accessed key.
    Returns a dict of key -> provenance entry."""
    accessed = ctx.accessed_keys()
    data_section = input_data.get("data", {})
    provenance = {}

    for key in accessed:
        if key in import_provenance:
            provenance[key] = import_provenance[key]
        elif key in data_section:
            entry = data_section[key]
            provenance[key] = {
                "key": key,
                "source": "local",
                "citation": entry.get("source", "user"),
            }
        else:
            provenance[key] = {
                "key": key,
                "source": "unknown",
                "citation": "",
            }

    return provenance


def _load_experiment_class(exp_dir, exp_name):
    """Load experiment.py and find the class with run and report methods.
    Returns (class_instance, error_string)."""
    py_path = os.path.join(exp_dir, "experiment.py")
    if not os.path.isfile(py_path):
        return None, "experiment.py not found in %s" % exp_dir

    module_name = "_experiment_%s" % exp_name
    try:
        spec = importlib.util.spec_from_file_location(module_name, py_path)
        if spec is None:
            return None, "cannot load %s" % py_path
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        return None, "failed to load %s: %s" % (py_path, e)

    # Find the first class with run and report methods
    for attr_name in dir(mod):
        obj = getattr(mod, attr_name)
        if isinstance(obj, type):
            if hasattr(obj, "run") and hasattr(obj, "report"):
                try:
                    instance = obj()
                    return instance, ""
                except Exception as e:
                    return None, "failed to instantiate %s: %s" % (attr_name, e)

    return None, "no class with run() and report() found in %s" % py_path


def _process_results(raw_results):
    """Process the results dict from run().
    Each value is either a VDR object or a dict with 'value' and 'notes'.
    Returns (clean_results, notes_map) where clean_results maps name -> VDR
    and notes_map maps name -> string or None."""
    clean = {}
    notes = {}

    for key, val in raw_results.items():
        if isinstance(val, dict) and "value" in val:
            clean[key] = val["value"]
            notes[key] = val.get("notes", None)
        else:
            clean[key] = val
            notes[key] = None

    return clean, notes


def _write_output(exp_dir, exp_name, clean_results, notes_map, provenance, input_hash, duration_ms):
    """Write output.json to the experiment directory."""
    import datetime
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

    results_section = {}
    for key, vdr_obj in clean_results.items():
        entry = {}
        if hasattr(vdr_obj, "v") and hasattr(vdr_obj, "d"):
            entry["value"] = _vdr_obj_to_dict(vdr_obj)
        elif isinstance(vdr_obj, (int, float)):
            try:
                from vdr import VDR
                if isinstance(vdr_obj, int):
                    v_obj = VDR(vdr_obj)
                else:
                    scale = 10 ** 15
                    v_obj = VDR(int(round(vdr_obj * scale)), scale)
                entry["value"] = _vdr_obj_to_dict(v_obj)
            except ImportError:
                entry["value"] = {"v": int(vdr_obj), "d": 1, "r": 0}
        else:
            entry["value"] = {"v": 0, "d": 1, "r": 0}

        # Provenance for this output key: all accessed input keys
        prov_list = []
        for prov_key, prov_entry in provenance.items():
            prov_list.append(prov_entry)
        entry["provenance"] = prov_list

        entry["notes"] = notes_map.get(key, None)
        results_section[key] = entry

    output = {
        "metadata": {
            "name": exp_name,
            "ran_at": now,
            "duration_ms": duration_ms,
            "input_hash": input_hash,
        },
        "results": results_section,
    }

    output_path = os.path.join(exp_dir, "output.json")
    try:
        with open(output_path, "w") as f:
            json.dump(output, f, indent=2)
        return True
    except IOError as e:
        sys.stderr.write("Runner: failed to write %s: %s\n" % (output_path, e))
        return False


def _find_experiment_dir(exp_name, root_dirs):
    """Find the experiment directory across root dirs."""
    for root in root_dirs:
        candidate = os.path.join(root, exp_name)
        if os.path.isdir(candidate):
            input_path = os.path.join(candidate, "input.json")
            if os.path.isfile(input_path):
                return candidate
    return None


def run_once(experiment_path, input_path=None, output_path=None):
    """Run an experiment file directly without a directory structure.
    experiment_path: path to experiment.json, experiment.plf, or experiment.py.
    input_path: optional path to input.json. If None, no input data is mounted.
    output_path: optional path for output.json. If None, results print to stdout only.
    Returns a RunResult."""
    import time
    import os

    start_ms = int(time.time() * 1000)
    exp_name = os.path.splitext(os.path.basename(experiment_path))[0]

    if not os.path.isfile(experiment_path):
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "File not found: %s" % experiment_path
        return r

    # Load input data if provided
    input_data = {}
    if input_path is not None:
        if not os.path.isfile(input_path):
            r = RunResult()
            r.name = exp_name
            r.success = False
            r.error = "Input file not found: %s" % input_path
            return r
        try:
            with open(input_path, "r") as f:
                raw_input = json.load(f)
            input_data = raw_input.get("data", {})
        except (IOError, ValueError) as e:
            r = RunResult()
            r.name = exp_name
            r.success = False
            r.error = "Failed to load input: %s" % e
            return r

    # Build a fresh registry with stdlib
    from prologify.mount.mount_registry import MountRegistry
    registry = MountRegistry()

    # Resolve input values to VDR and mount as 'input'
    from prologify.mount.experiment_mount import parse_value_field
    resolved_input = {}
    for key, entry in input_data.items():
        if isinstance(entry, dict) and "value" in entry:
            resolved_input[key] = parse_value_field(entry["value"])
        else:
            resolved_input[key] = entry

    if len(resolved_input) > 0:
        from prologify.mount.json_file_mount import JsonFileMount
        import tempfile
        tmp_dir = tempfile.mkdtemp()
        tmp_input_path = os.path.join(tmp_dir, "input_data.json")
        with open(tmp_input_path, "w") as f:
            json.dump(resolved_input, f)
        input_mount = JsonFileMount("input", tmp_input_path)
        input_mount.load()
        registry.register(input_mount)

    # Resolve imports from input.json if present
    if input_path is not None:
        try:
            with open(input_path, "r") as f:
                raw_input = json.load(f)
            imports = raw_input.get("import", {})
            for imp_name, imp_spec in imports.items():
                if imp_spec.get("source") == "vdr":
                    vdr_key = imp_spec.get("key", "")
                    if vdr_key:
                        from prologify.mount.vdr_data_mount import VdrDataMount
                        vdr_mount = VdrDataMount("vdr_data")
                        val = vdr_mount.resolve_path(["vdr_data", vdr_key])
                        if not isinstance(val, dict):
                            from prologify.core.types import PathNotFound
                            if not isinstance(val, PathNotFound):
                                resolved_input[imp_name] = val
                        else:
                            resolved_input[imp_name] = val
                        # Re-write the temp file with the import added
                        if len(resolved_input) > 0:
                            with open(tmp_input_path, "w") as f:
                                json.dump(resolved_input, f)
                            input_mount.load()
        except (IOError, ValueError):
            pass

    # Detect experiment type by extension
    ext = os.path.splitext(experiment_path)[1].lower()

    if ext == ".json":
        return _run_once_json(experiment_path, exp_name, registry, resolved_input, output_path, start_ms)
    elif ext == ".plf":
        return _run_once_plf(experiment_path, exp_name, registry, resolved_input, output_path, start_ms)
    elif ext == ".py":
        return _run_once_py(experiment_path, exp_name, registry, resolved_input, output_path, start_ms)
    else:
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "Unknown experiment file type: %s" % ext
        return r


def _run_once_json(experiment_path, exp_name, registry, resolved_input, output_path, start_ms):
    """Run a JSON experiment file."""
    import time
    from prologify.programs.program_loader import load_experiment_json

    try:
        rule_set, outputs, directives = load_experiment_json(experiment_path)
    except (IOError, ValueError) as e:
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "Failed to load experiment JSON: %s" % e
        return r

    # Process directives (mount, import, etc.)
    _apply_directives(registry, directives)

    # Execute the rule set
    from prologify.engine.silog_query import run_flow_rule_set
    try:
        flow_result = run_flow_rule_set(registry, rule_set)
    except Exception as e:
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "Execution failed: %s" % e
        return r

    # Extract output variables from the last result set
    results = {}
    report_lines = []
    report_lines.append("  %s" % exp_name)

    if len(flow_result.results) > 0 and len(outputs) > 0:
        last_rs = flow_result.results[-1]
        for out_spec in outputs:
            out_name = out_spec.get("name", "")
            out_var = out_spec.get("variable", "")
            out_desc = out_spec.get("description", "")
            col_idx = last_rs.col(out_var)
            if col_idx is not None and len(last_rs.rows) > 0:
                term = last_rs.rows[0].cols[col_idx]
                results[out_name] = term
                report_lines.append("  %-12s = %s" % (out_name, term.to_text()))
            else:
                report_lines.append("  %-12s = (not found: variable '%s')" % (out_name, out_var))
    elif len(flow_result.results) > 0:
        # No outputs declared, print last result
        last_rs = flow_result.results[-1]
        from prologify.display import format_query_result
        report_lines.append(format_query_result(last_rs))

    duration_ms = int(time.time() * 1000) - start_ms

    # Write output.json if requested
    if output_path is not None:
        _write_run_once_output(output_path, results, duration_ms)

    r = RunResult()
    r.name = exp_name
    r.success = True
    r.results = results
    r.report_lines = report_lines
    r.duration_ms = duration_ms
    return r


def _run_once_plf(experiment_path, exp_name, registry, resolved_input, output_path, start_ms):
    """Run a PLF experiment file."""
    import time

    from prologify.plf.runner import run_plf_file
    state = run_plf_file(experiment_path, registry=registry)

    results = {}
    report_lines = []
    report_lines.append("  %s" % exp_name)

    if state is not None and state.last_result is not None:
        from prologify.display import format_query_result
        report_lines.append(format_query_result(state.last_result))

    duration_ms = int(time.time() * 1000) - start_ms

    if output_path is not None:
        _write_run_once_output(output_path, results, duration_ms)

    r = RunResult()
    r.name = exp_name
    r.success = True
    r.results = results
    r.report_lines = report_lines
    r.duration_ms = duration_ms
    return r


def _run_once_py(experiment_path, exp_name, registry, resolved_input, output_path, start_ms):
    """Run a Python experiment file."""
    import time
    import importlib.util

    try:
        spec = importlib.util.spec_from_file_location(exp_name, experiment_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception as e:
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "Failed to load Python module: %s" % e
        return r

    # Find the experiment class
    exp_class = None
    for attr_name in dir(mod):
        obj = getattr(mod, attr_name)
        if isinstance(obj, type) and hasattr(obj, "compute"):
            exp_class = obj
            break

    if exp_class is None:
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "No class with compute() method found in %s" % experiment_path
        return r

    # Convert VDR dicts to VDR objects for the Python experiment
    vdr_input = {}
    for key, val in resolved_input.items():
        if isinstance(val, dict) and "v" in val and "d" in val:
            vdr_obj = _vdr_dict_to_obj(val)
            if vdr_obj is not None:
                vdr_input[key] = vdr_obj
            else:
                vdr_input[key] = val
        else:
            vdr_input[key] = val

    tracking = TrackingDict(vdr_input)
    try:
        instance = exp_class()
        raw_results = instance.compute(tracking)
    except Exception as e:
        r = RunResult()
        r.name = exp_name
        r.success = False
        r.error = "compute() failed: %s" % e
        return r

    results = {}
    report_lines = []
    report_lines.append("  %s" % exp_name)
    if isinstance(raw_results, dict):
        for key, val in raw_results.items():
            results[key] = val
            report_lines.append("  %-12s = %s" % (key, val))

    duration_ms = int(time.time() * 1000) - start_ms

    if output_path is not None:
        _write_run_once_output(output_path, results, duration_ms)

    r = RunResult()
    r.name = exp_name
    r.success = True
    r.results = results
    r.report_lines = report_lines
    r.duration_ms = duration_ms
    return r


def _apply_directives(registry, directives):
    """Apply a list of directive dicts to a registry.
    Each directive has 'type' and 'args' fields."""
    import os
    for directive in directives:
        d_type = directive.get("type", "")
        d_args = directive.get("args", [])

        if d_type == "mount" and len(d_args) >= 2:
            mount_name = d_args[0]
            mount_path = d_args[1]
            from prologify.mount.path_fallback import resolve_mount_path
            resolved, _tried = resolve_mount_path(mount_path)
            if resolved is not None:
                mount_path = resolved
            if os.path.isdir(mount_path):
                from prologify.mount.json_dir_mount import JsonDirMount
                mount = JsonDirMount(mount_name, mount_path)
                registry.register(mount)
            elif os.path.isfile(mount_path):
                from prologify.mount.json_file_mount import JsonFileMount
                mount = JsonFileMount(mount_name, mount_path)
                mount.load()
                registry.register(mount)

        elif d_type == "vdr_constants":
            from prologify.mount.vdr_constants_mount import VdrConstantMount
            mount_name = d_args[0] if len(d_args) > 0 else "vdr_constants"
            registry.register(VdrConstantMount(mount_name))

        elif d_type == "vdr_data":
            from prologify.mount.vdr_data_mount import VdrDataMount
            mount_name = d_args[0] if len(d_args) > 0 else "vdr_data"
            registry.register(VdrDataMount(mount_name))


def _write_run_once_output(output_path, results, duration_ms):
    """Write output.json for a run-once execution."""
    from prologify.core.enums import TermType
    output_data = {"duration_ms": duration_ms, "results": {}}
    for key, val in results.items():
        if hasattr(val, "term_type"):
            if val.term_type == TermType.Vdr and val.vdr_value is not None:
                output_data["results"][key] = {
                    "v": val.vdr_value.v,
                    "d": val.vdr_value.d,
                    "r": 0,
                    "float": val.vdr_value.to_float(),
                }
            elif val.term_type == TermType.Number:
                output_data["results"][key] = val.number_value
            elif val.term_type == TermType.Atom:
                output_data["results"][key] = val.atom_str
            else:
                output_data["results"][key] = val.to_text()
        else:
            output_data["results"][key] = val
    with open(output_path, "w") as f:
        json.dump(output_data, f, indent=2)


def run_experiment(exp_name, root_dirs, experiment_mount=None):
    """Run one experiment by name.
    root_dirs is a list of experiment root directory paths.
    Returns a RunResult."""
    result = RunResult()
    result.name = exp_name

    exp_dir = _find_experiment_dir(exp_name, root_dirs)
    if exp_dir is None:
        result.error = "experiment '%s' not found" % exp_name
        sys.stderr.write("Runner: %s\n" % result.error)
        return result

    # Load input
    input_data = _load_input(exp_dir)
    if input_data is None:
        result.error = "failed to load input.json for '%s'" % exp_name
        return result

    # Resolve imports
    imported, import_provenance = _resolve_imports(input_data, root_dirs)

    # Build context
    ctx = _build_ctx(input_data, imported)

    # Check for PLF experiment
    plf_path = os.path.join(exp_dir, "experiment.plf")
    py_path = os.path.join(exp_dir, "experiment.py")
    has_py = os.path.isfile(py_path)
    has_plf = os.path.isfile(plf_path)

    if not has_py and not has_plf:
        result.error = "no experiment.py or experiment.plf in '%s'" % exp_dir
        sys.stderr.write("Runner: %s\n" % result.error)
        return result

    # Python experiment takes precedence
    if has_py:
        result = _run_python_experiment(exp_name, exp_dir, input_data, ctx, import_provenance, experiment_mount)
    else:
        result = _run_plf_experiment(exp_name, exp_dir, input_data, ctx, import_provenance, experiment_mount)

    return result


def _run_python_experiment(exp_name, exp_dir, input_data, ctx, import_provenance, experiment_mount):
    """Run a Python-based experiment."""
    result = RunResult()
    result.name = exp_name

    # Load the experiment class
    instance, err = _load_experiment_class(exp_dir, exp_name)
    if instance is None:
        result.error = err
        sys.stderr.write("Runner: %s\n" % err)
        return result

    # Run
    start = time.time()
    try:
        raw_results = instance.run(ctx)
    except Exception as e:
        result.error = "run() failed: %s" % str(e)
        sys.stderr.write("Runner: %s: %s\n" % (exp_name, result.error))
        return result
    elapsed_ms = int((time.time() - start) * 1000)
    result.duration_ms = elapsed_ms

    if raw_results is None:
        raw_results = {}

    # Process results
    clean_results, notes_map = _process_results(raw_results)
    result.results = clean_results

    # Compute provenance
    provenance = _build_provenance(ctx, input_data, import_provenance)
    result.provenance = provenance

    # Compute input hash
    input_hash = _compute_input_hash(exp_dir)

    # Write output
    ok = _write_output(exp_dir, exp_name, clean_results, notes_map, provenance, input_hash, elapsed_ms)
    if not ok:
        result.error = "failed to write output.json"
        return result

    # Register functions if available
    if hasattr(instance, "register"):
        try:
            fn_map = instance.register()
            if fn_map and isinstance(fn_map, dict):
                result._registered_functions = fn_map
        except Exception as e:
            sys.stderr.write("Runner: %s.register() failed: %s\n" % (exp_name, e))

    # Report
    try:
        report_lines = instance.report(clean_results)
        if report_lines is None:
            report_lines = []
        result.report_lines = report_lines
    except Exception as e:
        sys.stderr.write("Runner: %s.report() failed: %s\n" % (exp_name, e))
        result.report_lines = []

    result.success = True

    # Invalidate mount cache
    if experiment_mount is not None:
        experiment_mount.invalidate(exp_name)

    return result


def _run_plf_experiment(exp_name, exp_dir, input_data, ctx, import_provenance, experiment_mount):
    """Run a PLF-based experiment.
    Creates a temporary 'input' mount from ctx, executes the PLF file,
    collects :output directives, writes output.json."""
    result = RunResult()
    result.name = exp_name

    plf_path = os.path.join(exp_dir, "experiment.plf")
    try:
        with open(plf_path, "r") as f:
            source = f.read()
    except IOError as e:
        result.error = "failed to read %s: %s" % (plf_path, e)
        sys.stderr.write("Runner: %s\n" % result.error)
        return result

    # Build the temporary input mount from ctx
    from prologify.mount.data_mount import DataMount
    from prologify.core.types import PathNotFound as PNF

    class _InputMount(DataMount):
        def __init__(self, ctx_dict):
            DataMount.__init__(self, "input")
            self._ctx = ctx_dict
            self._meta = {}
            # Build metadata from input_data
            data_section = input_data.get("data", {})
            for key in ctx_dict:
                if key in data_section:
                    self._meta[key] = data_section[key]

        def resolve_path(self, segments):
            if len(segments) == 0:
                return PNF("input", 0, "input", "")
            key = segments[0]
            if key not in self._ctx:
                return PNF("input." + ".".join(segments), 0, "input", key)
            if len(segments) == 1:
                vdr_obj = self._ctx[key]
                if hasattr(vdr_obj, "v") and hasattr(vdr_obj, "d"):
                    return {"v": vdr_obj.v, "d": vdr_obj.d, "r": 0}
                return vdr_obj
            field = segments[1]
            if key in self._meta:
                entry = self._meta[key]
                if field == "unit":
                    return entry.get("unit", "dimensionless")
                if field == "source":
                    return entry.get("source", "user")
                if field == "notes":
                    n = entry.get("notes", None)
                    if n is None:
                        return PNF("input." + ".".join(segments), 1, "input." + key, field)
                    return n
                if field == "digits":
                    d = entry.get("digits", None)
                    if d is None:
                        return PNF("input." + ".".join(segments), 1, "input." + key, field)
                    return d
            return PNF("input." + ".".join(segments), 1, "input." + key, field)

        def list_children(self, segments):
            if len(segments) == 0:
                return sorted(self._ctx.keys())
            key = segments[0]
            if key in self._ctx and len(segments) == 1:
                return ["unit", "source", "notes", "digits"]
            return []

    input_mount = _InputMount(dict(ctx))

    # Set up a PLF session
    from prologify.plf.repl import ReplState, _execute_source
    state = ReplState()
    if experiment_mount is not None:
        state.registry = experiment_mount._get_registry_copy()
    state.registry.register(input_mount)

    # Load built-in stdlib
    try:
        from prologify.plf.stdlib_loader import load_builtin_stdlib
        entries = load_builtin_stdlib()
        for entry in entries:
            plf_name = entry.get("plf_name", "")
            if plf_name:
                state.imports[plf_name] = entry
    except ImportError:
        pass

    # Track :output directives
    state._plf_outputs = {}
    state._plf_output_notes = {}

    start = time.time()
    _execute_plf_experiment_source(state, source, exp_name)
    elapsed_ms = int((time.time() - start) * 1000)
    result.duration_ms = elapsed_ms

    # Remove temp mount
    state.registry.unregister("input")

    # Collect outputs
    clean_results = {}
    notes_map = {}
    for key, vdr_dict in state._plf_outputs.items():
        vdr_obj = _vdr_dict_to_obj(vdr_dict) if isinstance(vdr_dict, dict) else None
        if vdr_obj is not None:
            clean_results[key] = vdr_obj
        notes_map[key] = state._plf_output_notes.get(key, None)

    if len(clean_results) == 0:
        result.error = "PLF experiment produced no outputs"
        sys.stderr.write("Runner: %s: %s\n" % (exp_name, result.error))
        return result

    result.results = clean_results

    # Compute provenance from accessed keys in ctx
    provenance = _build_provenance(ctx, input_data, import_provenance)
    result.provenance = provenance

    # Write output
    input_hash = _compute_input_hash(exp_dir)
    ok = _write_output(exp_dir, exp_name, clean_results, notes_map, provenance, input_hash, elapsed_ms)
    if not ok:
        result.error = "failed to write output.json"
        return result

    # Auto-generate report
    report_lines = []
    report_lines.append("  %s (PLF experiment)" % exp_name)
    max_key = 0
    for key in clean_results:
        if len(key) > max_key:
            max_key = len(key)
    for key in sorted(clean_results.keys()):
        vdr_obj = clean_results[key]
        if hasattr(vdr_obj, "bracket"):
            line = "  %-*s = %s  (%s)" % (max_key, key, vdr_obj.bracket(), vdr_obj.to_float())
        else:
            line = "  %-*s = %s" % (max_key, key, vdr_obj)
        note = notes_map.get(key, None)
        if note:
            line += "    %s" % note
        report_lines.append(line)
    result.report_lines = report_lines

    result.success = True

    if experiment_mount is not None:
        experiment_mount.invalidate(exp_name)

    return result


def _execute_plf_experiment_source(state, source, label):
    """Parse and execute PLF source for an experiment.
    Handles :output directives by storing values in state._plf_outputs."""
    from prologify.plf.parser import parse_text
    from prologify.plf.tokens import TT
    from prologify.plf.repl import _process_directive, _term_to_plf

    result = parse_text(source)

    for err in result.errors:
        sys.stderr.write("Parse error: L%d:%d: %s\n" % (err.line, err.col, err.message))
    if len(result.errors) > 0:
        return

    # Process directives except :output (collect those)
    output_directives = []
    for dir_type, args in result.directives:
        if dir_type == TT.DIR_OUTPUT:
            output_directives.append(args)
        else:
            _process_directive(state, dir_type, args)

    # Register headed rules
    for rule in result.rules:
        from prologify.engine.silog_saturation import run_saturation
        state.rule_count += 1
        source_label = "%s.rule.%d" % (label, state.rule_count)
        state.headed_rules.append((rule, source_label))
        state.saturated = False

    # Saturate
    if not state.saturated and len(state.headed_rules) > 0:
        state.relations = run_saturation(
            state.registry, state.headed_rules, state.relations
        )
        state.saturated = True

    # Execute queries and collect column bindings
    last_qr = None
    for query_rule in result.queries:
        from prologify.plf.repl import _execute_query
        _execute_query(state, query_rule)
        last_qr = state.last_result

    # Process :output directives against the last query result
    if last_qr is not None and len(output_directives) > 0:
        _process_output_directives(state, output_directives, last_qr)


def _process_output_directives(state, output_directives, qr):
    """Process collected :output directives against query results.
    Each directive is a list of (type, value) arg tuples.
    Format: :output key_name variable_name ["notes string"]"""
    from prologify.core.enums import TermType

    if len(qr.rows) == 0:
        return

    for args in output_directives:
        if len(args) < 2:
            sys.stderr.write("Output: need at least key and variable\n")
            continue

        key_name = str(args[0][1])
        var_name = str(args[1][1])
        notes = None
        if len(args) >= 3:
            notes = str(args[2][1])

        # Find the column index for the variable
        col_idx = None
        for ci in range(len(qr.columns)):
            if qr.columns[ci] == var_name:
                col_idx = ci
                break

        if col_idx is None:
            sys.stderr.write("Output: variable '%s' not found in columns %s\n" % (var_name, qr.columns))
            continue

        # Take the value from the first row
        row = qr.rows[0]
        if col_idx >= len(row.cols):
            sys.stderr.write("Output: column %d out of range\n" % col_idx)
            continue

        term = row.cols[col_idx]
        if term.term_type == TermType.Vdr and term.vdr_value is not None:
            vdr_dict = {"v": term.vdr_value.v, "d": term.vdr_value.d, "r": 0}
        elif term.term_type == TermType.Number:
            int_val = int(term.number_value)
            if float(int_val) == term.number_value:
                vdr_dict = {"v": int_val, "d": 1, "r": 0}
            else:
                # Convert float to VDR
                try:
                    from prologify.plf.tokenizer import parse_decimal_to_vdr
                    pair = parse_decimal_to_vdr(str(term.number_value))
                    if pair is not None:
                        vdr_dict = {"v": pair[0], "d": pair[1], "r": 0}
                    else:
                        vdr_dict = {"v": int_val, "d": 1, "r": 0}
                except ImportError:
                    vdr_dict = {"v": int_val, "d": 1, "r": 0}
        elif term.term_type == TermType.Atom:
            # Boolean-like: check for equality result
            if term.atom_str in ("true", "1"):
                vdr_dict = {"v": 1, "d": 1, "r": 0}
            else:
                vdr_dict = {"v": 0, "d": 1, "r": 0}
        else:
            sys.stderr.write("Output: cannot convert '%s' to VDR\n" % var_name)
            continue

        state._plf_outputs[key_name] = vdr_dict
        if notes is not None:
            state._plf_output_notes[key_name] = notes


def load_experiment(exp_name, root_dirs):
    """Load an experiment module and return its class instance.
    Does not run the experiment.
    Returns (instance, error_string)."""
    exp_dir = _find_experiment_dir(exp_name, root_dirs)
    if exp_dir is None:
        return None, "experiment '%s' not found" % exp_name
    return _load_experiment_class(exp_dir, exp_name)


def register_experiment_functions(exp_name, instance, fn_registry):
    """Register an experiment's functions into a FunctionRegistry.
    Prefixes each function name with '{exp_name}.'."""
    if not hasattr(instance, "register"):
        return 0

    try:
        fn_map = instance.register()
    except Exception as e:
        sys.stderr.write("Runner: %s.register() failed: %s\n" % (exp_name, e))
        return 0

    if fn_map is None or not isinstance(fn_map, dict):
        return 0

    count = 0
    for local_name, descriptor in fn_map.items():
        plf_name = "%s.%s" % (exp_name, local_name)
        fn = descriptor.get("function", None)
        if fn is None:
            continue

        entry = {
            "plf_name": plf_name,
            "module": "",
            "function": local_name,
            "callable": fn,
            "args_in": descriptor.get("args_in", []),
            "args_out": descriptor.get("args_out", []),
            "method": False,
            "filter": False,
            "category": "experiment.%s" % exp_name,
        }
        name, err = fn_registry.register_from_dict(entry)
        if err:
            sys.stderr.write("Runner: register %s failed: %s\n" % (plf_name, err))
        else:
            count += 1

    return count


def _build_dependency_order(root_dirs):
    """Build a topological sort of all experiments by dependencies.
    Returns (ordered_list, error_string).
    error_string is non-empty if a cycle is detected."""
    all_names = set()
    deps = {}

    for root in root_dirs:
        if not os.path.isdir(root):
            continue
        for entry in os.listdir(root):
            entry_path = os.path.join(root, entry)
            if not os.path.isdir(entry_path):
                continue
            input_path = os.path.join(entry_path, "input.json")
            if not os.path.isfile(input_path):
                continue
            all_names.add(entry)
            try:
                with open(input_path, "r") as f:
                    data = json.load(f)
                meta = data.get("metadata", {})
                dep_list = meta.get("dependencies", [])
                # Also infer dependencies from import section
                import_section = data.get("import", {})
                for imp_spec in import_section.values():
                    if "experiment" in imp_spec:
                        exp_dep = imp_spec["experiment"]
                        if exp_dep not in dep_list:
                            dep_list.append(exp_dep)
                deps[entry] = dep_list
            except (IOError, ValueError):
                deps[entry] = []

    # Topological sort (Kahn's algorithm)
    in_degree = {}
    for name in all_names:
        in_degree[name] = 0
    for name in all_names:
        for dep in deps.get(name, []):
            if dep in all_names:
                in_degree[name] = in_degree.get(name, 0) + 1

    # Recompute in_degree correctly
    in_degree = {name: 0 for name in all_names}
    for name in all_names:
        for dep in deps.get(name, []):
            if dep in all_names:
                in_degree[name] += 1

    queue = []
    for name in sorted(all_names):
        if in_degree[name] == 0:
            queue.append(name)

    ordered = []
    while len(queue) > 0:
        current = queue.pop(0)
        ordered.append(current)
        # Find all names that depend on current
        for name in sorted(all_names):
            if current in deps.get(name, []):
                in_degree[name] -= 1
                if in_degree[name] == 0:
                    queue.append(name)

    if len(ordered) != len(all_names):
        remaining = all_names - set(ordered)
        cycle_names = ", ".join(sorted(remaining))
        return ordered, "dependency cycle detected: %s" % cycle_names

    return ordered, ""


def run_all(root_dirs, experiment_mount=None):
    """Run all experiments in dependency order.
    Returns a list of RunResult."""
    ordered, err = _build_dependency_order(root_dirs)
    if err:
        sys.stderr.write("Runner: %s\n" % err)

    results = []
    for exp_name in ordered:
        print("Running: %s" % exp_name)
        r = run_experiment(exp_name, root_dirs, experiment_mount)
        results.append(r)
        if r.success:
            for line in r.report_lines:
                print(line)
            print("")
        else:
            sys.stderr.write("  FAILED: %s\n" % r.error)
            print("")

    return results


def run_program(program_path, root_dirs, experiment_mount=None):
    """Run a program file (ordered list of experiments).
    Returns a list of RunResult."""
    try:
        with open(program_path, "r") as f:
            program = json.load(f)
    except (IOError, ValueError) as e:
        sys.stderr.write("Runner: failed to load program %s: %s\n" % (program_path, e))
        return []

    name = program.get("name", program_path)
    exp_list = program.get("experiments", [])
    print("Program: %s (%d experiments)" % (name, len(exp_list)))

    results = []
    for exp_name in exp_list:
        print("Running: %s" % exp_name)
        r = run_experiment(exp_name, root_dirs, experiment_mount)
        results.append(r)
        if r.success:
            for line in r.report_lines:
                print(line)
            print("")
        else:
            sys.stderr.write("  FAILED: %s\n" % r.error)
            print("")

    return results


def print_report(result):
    """Print a RunResult report."""
    if not result.success:
        print("  %s: FAILED — %s" % (result.name, result.error))
        return
    print("  %s (%d ms)" % (result.name, result.duration_ms))
    for line in result.report_lines:
        print(line)


def print_auto_report(exp_name, exp_dir):
    """Print an auto-generated report from output.json.
    Used for PLF experiments and for :experiment report."""
    output_data = _load_output(exp_dir)
    if output_data is None:
        print("  %s: no output (not run)" % exp_name)
        return

    results = output_data.get("results", {})
    if len(results) == 0:
        print("  %s: empty output" % exp_name)
        return

    # Find max key length for alignment
    max_key = 0
    for key in results:
        if len(key) > max_key:
            max_key = len(key)

    print("  %s" % exp_name)
    for key in sorted(results.keys()):
        entry = results[key]
        val = entry.get("value", {})
        v_str = "[%s, %s, %s]" % (val.get("v", 0), val.get("d", 1), val.get("r", 0))
        # Compute float for display
        d = val.get("d", 1)
        if d == 0:
            d = 1
        f_val = val.get("v", 0) / d
        notes = entry.get("notes", None)
        line = "  %-*s = %s  (%s)" % (max_key, key, v_str, f_val)
        if notes:
            line += "    %s" % notes
        print(line)
