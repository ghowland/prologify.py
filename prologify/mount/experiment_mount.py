# mount/experiment_mount.py
# Data mount for the experiment system.
# Each experiment is a directory with input.json, experiment.py/plf, output.json.
# Supports resolve, list_children, set_value.

import json
import os
import sys
import hashlib

from prologify.core.types import PathNotFound
from prologify.mount.data_mount import DataMount


def parse_value_field(raw):
    """Convert a value field from input.json to a VDR dict.
    Accepts: VDR dict, raw int, raw float, string decimal.
    Returns a VDR dict {"v": int, "d": int, "r": int} or None."""
    if isinstance(raw, dict) and "v" in raw and "d" in raw:
        r = raw.get("r", 0)
        return {"v": raw["v"], "d": raw["d"], "r": r}

    if isinstance(raw, int):
        return {"v": raw, "d": 1, "r": 0}

    if isinstance(raw, float):
        text = str(raw)
        pair = _parse_decimal_to_vdr_pair(text)
        if pair is not None:
            return {"v": pair[0], "d": pair[1], "r": 0}
        return None

    if isinstance(raw, str):
        pair = _parse_decimal_to_vdr_pair(raw)
        if pair is not None:
            return {"v": pair[0], "d": pair[1], "r": 0}
        return None

    return None


def _parse_decimal_to_vdr_pair(text):
    """Convert a decimal string to (v, d) integers.
    Returns (v_int, d_int) or None."""
    try:
        from prologify.plf.tokenizer import parse_decimal_to_vdr
        return parse_decimal_to_vdr(text)
    except ImportError:
        return None


def compute_input_hash(input_path):
    """Compute a SHA-256 hash of the input.json file contents."""
    try:
        with open(input_path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except IOError:
        return ""


class ExperimentMount(DataMount):
    """Data mount for the experiment system.
    Root directory contains experiment subdirectories.
    Merges local and package experiment directories."""

    def __init__(self, mount_name="experiment", root_dirs=None):
        DataMount.__init__(self, mount_name)
        if root_dirs is None:
            root_dirs = []
        self.root_dirs = root_dirs
        self._input_cache = {}
        self._output_cache = {}

    def _list_experiments(self):
        """List all experiment directory names across all root dirs.
        Local directories take precedence (listed first)."""
        seen = set()
        names = []
        for root in self.root_dirs:
            if not os.path.isdir(root):
                continue
            for entry in sorted(os.listdir(root)):
                entry_path = os.path.join(root, entry)
                if os.path.isdir(entry_path) and entry not in seen:
                    input_path = os.path.join(entry_path, "input.json")
                    if os.path.isfile(input_path):
                        seen.add(entry)
                        names.append(entry)
        return names

    def _find_experiment_dir(self, name):
        """Find the directory for an experiment. Local takes precedence."""
        for root in self.root_dirs:
            candidate = os.path.join(root, name)
            if os.path.isdir(candidate):
                input_path = os.path.join(candidate, "input.json")
                if os.path.isfile(input_path):
                    return candidate
        return None

    def _load_input(self, name):
        """Load and cache input.json for an experiment."""
        if name in self._input_cache:
            return self._input_cache[name]
        exp_dir = self._find_experiment_dir(name)
        if exp_dir is None:
            return None
        input_path = os.path.join(exp_dir, "input.json")
        try:
            with open(input_path, "r") as f:
                data = json.load(f)
            self._input_cache[name] = data
            return data
        except (IOError, ValueError) as e:
            sys.stderr.write("ExperimentMount: failed to load %s: %s\n" % (input_path, e))
            return None

    def _load_output(self, name):
        """Load and cache output.json for an experiment."""
        if name in self._output_cache:
            return self._output_cache[name]
        exp_dir = self._find_experiment_dir(name)
        if exp_dir is None:
            return None
        output_path = os.path.join(exp_dir, "output.json")
        if not os.path.isfile(output_path):
            return None
        try:
            with open(output_path, "r") as f:
                data = json.load(f)
            self._output_cache[name] = data
            return data
        except (IOError, ValueError) as e:
            return None

    def _experiment_status(self, name):
        """Return 'done', 'stale', or 'pending'."""
        exp_dir = self._find_experiment_dir(name)
        if exp_dir is None:
            return "pending"
        output_path = os.path.join(exp_dir, "output.json")
        if not os.path.isfile(output_path):
            return "pending"
        # Check staleness
        output_data = self._load_output(name)
        if output_data is not None:
            stored_hash = output_data.get("metadata", {}).get("input_hash", "")
            if stored_hash:
                input_path = os.path.join(exp_dir, "input.json")
                current_hash = compute_input_hash(input_path)
                if current_hash != stored_hash:
                    return "stale"
        return "done"

    def _resolve_data_entry(self, entry, field):
        """Resolve a field within a data entry dict."""
        if field == "value" or field is None:
            raw = entry.get("value", None)
            if raw is None:
                return PathNotFound(self.mount_name, 0, "", "value")
            return parse_value_field(raw)
        if field in ("unit", "source", "notes"):
            val = entry.get(field, None)
            if val is None:
                defaults = {"unit": "dimensionless", "source": "user", "notes": None}
                val = defaults.get(field, None)
            if val is None:
                return PathNotFound(self.mount_name, 0, "", field)
            return val
        if field == "digits":
            val = entry.get("digits", None)
            if val is None:
                return PathNotFound(self.mount_name, 0, "", field)
            return val
        return PathNotFound(self.mount_name, 0, "", field)

    def _resolve_output_entry(self, entry, field):
        """Resolve a field within an output result entry dict."""
        if field == "value" or field is None:
            raw = entry.get("value", None)
            if raw is None:
                return PathNotFound(self.mount_name, 0, "", "value")
            return raw
        if field == "provenance":
            prov = entry.get("provenance", [])
            return prov
        if field == "notes":
            val = entry.get("notes", None)
            if val is None:
                return PathNotFound(self.mount_name, 0, "", "notes")
            return val
        return PathNotFound(self.mount_name, 0, "", field)

    def resolve_path(self, segments):
        """Resolve a dotted path against experiment data."""
        full_path = self.mount_name + "." + ".".join(segments)

        if len(segments) == 0:
            return PathNotFound(full_path, 0, self.mount_name, "")

        exp_name = segments[0]
        exp_dir = self._find_experiment_dir(exp_name)
        if exp_dir is None:
            return PathNotFound(full_path, 0, self.mount_name, exp_name)

        if len(segments) == 1:
            return {"name": exp_name, "status": self._experiment_status(exp_name)}

        section = segments[1]

        # experiment.{NAME}.status
        if section == "status":
            if len(segments) == 2:
                return self._experiment_status(exp_name)
            return PathNotFound(full_path, 2, self.mount_name + "." + exp_name + ".status", segments[2])

        # experiment.{NAME}.metadata.{field}
        if section == "metadata":
            input_data = self._load_input(exp_name)
            if input_data is None:
                return PathNotFound(full_path, 1, self.mount_name + "." + exp_name, "metadata")
            meta = input_data.get("metadata", {})
            if len(segments) == 2:
                return meta
            field = segments[2]
            if field in meta:
                return meta[field]
            return PathNotFound(full_path, 2, self.mount_name + "." + exp_name + ".metadata", field)

        # experiment.{NAME}.input.{KEY}[.field]
        if section == "input":
            input_data = self._load_input(exp_name)
            if input_data is None:
                return PathNotFound(full_path, 1, self.mount_name + "." + exp_name, "input")
            data_section = input_data.get("data", {})
            if len(segments) == 2:
                return data_section
            key = segments[2]
            if key not in data_section:
                return PathNotFound(full_path, 2, self.mount_name + "." + exp_name + ".input", key)
            entry = data_section[key]
            if len(segments) == 3:
                return self._resolve_data_entry(entry, None)
            if len(segments) == 4:
                return self._resolve_data_entry(entry, segments[3])
            return PathNotFound(full_path, 4, self.mount_name + "." + exp_name + ".input." + key, segments[4])

        # experiment.{NAME}.output.{KEY}[.field]
        if section == "output":
            output_data = self._load_output(exp_name)
            if output_data is None:
                return PathNotFound(full_path, 1, self.mount_name + "." + exp_name, "output")
            results = output_data.get("results", {})
            if len(segments) == 2:
                return results
            key = segments[2]
            if key not in results:
                return PathNotFound(full_path, 2, self.mount_name + "." + exp_name + ".output", key)
            entry = results[key]
            if len(segments) == 3:
                return self._resolve_output_entry(entry, None)
            if len(segments) == 4:
                return self._resolve_output_entry(entry, segments[3])
            return PathNotFound(full_path, 4, self.mount_name + "." + exp_name + ".output." + key, segments[4])

        # experiment.{NAME}.import.{KEY}[.field]
        if section == "import":
            input_data = self._load_input(exp_name)
            if input_data is None:
                return PathNotFound(full_path, 1, self.mount_name + "." + exp_name, "import")
            import_section = input_data.get("import", {})
            if len(segments) == 2:
                return import_section
            key = segments[2]
            if key not in import_section:
                return PathNotFound(full_path, 2, self.mount_name + "." + exp_name + ".import", key)
            imp = import_section[key]
            if len(segments) == 3:
                return imp
            if len(segments) == 4:
                field = segments[3]
                if field in imp:
                    return imp[field]
                return PathNotFound(full_path, 3, self.mount_name + "." + exp_name + ".import." + key, field)
            return PathNotFound(full_path, 4, "", segments[4])

        return PathNotFound(full_path, 1, self.mount_name + "." + exp_name, section)

    def list_children(self, segments):
        """List children at a path."""
        if len(segments) == 0:
            return self._list_experiments()

        exp_name = segments[0]
        exp_dir = self._find_experiment_dir(exp_name)
        if exp_dir is None:
            return []

        if len(segments) == 1:
            return ["input", "output", "metadata", "status", "import"]

        section = segments[1]

        if section == "input":
            input_data = self._load_input(exp_name)
            if input_data is None:
                return []
            data_section = input_data.get("data", {})
            if len(segments) == 2:
                return sorted(data_section.keys())
            key = segments[2]
            if key in data_section:
                if len(segments) == 3:
                    return ["value", "unit", "source", "digits", "notes"]
            return []

        if section == "output":
            output_data = self._load_output(exp_name)
            if output_data is None:
                return []
            results = output_data.get("results", {})
            if len(segments) == 2:
                return sorted(results.keys())
            key = segments[2]
            if key in results:
                if len(segments) == 3:
                    return ["value", "provenance", "notes"]
            return []

        if section == "metadata":
            input_data = self._load_input(exp_name)
            if input_data is None:
                return []
            meta = input_data.get("metadata", {})
            if len(segments) == 2:
                return sorted(meta.keys())
            return []

        if section == "import":
            input_data = self._load_input(exp_name)
            if input_data is None:
                return []
            import_section = input_data.get("import", {})
            if len(segments) == 2:
                return sorted(import_section.keys())
            key = segments[2]
            if key in import_section:
                if len(segments) == 3:
                    return sorted(import_section[key].keys())
            return []

        return []

    def set_value(self, segments, value):
        """Set a value in an experiment's input.json.
        Only input data fields are writable."""
        if len(segments) < 3:
            return False

        exp_name = segments[0]
        section = segments[1]

        if section != "input":
            return False

        exp_dir = self._find_experiment_dir(exp_name)
        if exp_dir is None:
            return False

        input_data = self._load_input(exp_name)
        if input_data is None:
            return False

        data_section = input_data.get("data", None)
        if data_section is None:
            data_section = {}
            input_data["data"] = data_section

        key = segments[2]

        # Create new entry if key does not exist
        if key not in data_section:
            data_section[key] = {
                "value": {"v": 0, "d": 1, "r": 0},
                "unit": "dimensionless",
                "source": "user",
                "digits": None,
                "notes": None,
            }

        entry = data_section[key]

        if len(segments) == 3:
            # Setting the value directly: experiment.{NAME}.input.{KEY}
            vdr_dict = parse_value_field(value)
            if vdr_dict is not None:
                entry["value"] = vdr_dict
            else:
                entry["value"] = value
        elif len(segments) == 4:
            field = segments[3]
            if field == "value":
                vdr_dict = parse_value_field(value)
                if vdr_dict is not None:
                    entry["value"] = vdr_dict
                else:
                    entry["value"] = value
            elif field in ("unit", "source", "notes"):
                entry[field] = value
            elif field == "digits":
                entry["digits"] = value
            else:
                return False
        else:
            return False

        # Write back to disk
        input_path = os.path.join(exp_dir, "input.json")
        try:
            with open(input_path, "w") as f:
                json.dump(input_data, f, indent=2)
        except IOError as e:
            sys.stderr.write("ExperimentMount: failed to write %s: %s\n" % (input_path, e))
            return False

        # Invalidate caches
        if exp_name in self._input_cache:
            del self._input_cache[exp_name]
        if exp_name in self._output_cache:
            del self._output_cache[exp_name]

        return True

    def invalidate(self, exp_name):
        """Invalidate cached data for an experiment after a run."""
        if exp_name in self._input_cache:
            del self._input_cache[exp_name]
        if exp_name in self._output_cache:
            del self._output_cache[exp_name]

    def _get_registry_copy(self):
        """Return a fresh MountRegistry with the same mounts.
        Used by PLF experiment runner to create a scoped session."""
        from prologify.mount.mount_registry import MountRegistry
        reg = MountRegistry()
        for name, mount in self._get_parent_registry_mounts().items():
            reg.register(mount)
        return reg

    def _get_parent_registry_mounts(self):
        """Return dict of mounts from the registry that contains this mount.
        Override or set _parent_registry to provide access."""
        if hasattr(self, "_parent_registry") and self._parent_registry is not None:
            return dict(self._parent_registry.mounts)
        return {self.mount_name: self}

    def create_experiment(self, exp_name):
        """Create a new experiment directory with template files.
        Creates in the first root_dir.
        Returns the experiment directory path or None."""
        if len(self.root_dirs) == 0:
            sys.stderr.write("ExperimentMount: no root directory configured\n")
            return None

        root = self.root_dirs[0]
        if not os.path.isdir(root):
            try:
                os.makedirs(root)
            except OSError as e:
                sys.stderr.write("ExperimentMount: cannot create %s: %s\n" % (root, e))
                return None

        exp_dir = os.path.join(root, exp_name)
        if os.path.exists(exp_dir):
            sys.stderr.write("ExperimentMount: experiment '%s' already exists\n" % exp_name)
            return None

        try:
            os.makedirs(exp_dir)
        except OSError as e:
            sys.stderr.write("ExperimentMount: cannot create %s: %s\n" % (exp_dir, e))
            return None

        # Write template input.json
        import datetime
        today = datetime.date.today().isoformat()
        template_input = {
            "metadata": {
                "name": exp_name,
                "description": "",
                "author": "user",
                "date": today,
                "dependencies": [],
            },
            "data": {},
            "import": {},
        }
        input_path = os.path.join(exp_dir, "input.json")
        try:
            with open(input_path, "w") as f:
                json.dump(template_input, f, indent=2)
        except IOError as e:
            sys.stderr.write("ExperimentMount: cannot write %s: %s\n" % (input_path, e))
            return None

        # Write template experiment.py
        class_name = "".join(word.capitalize() for word in exp_name.split("_"))
        if not class_name:
            class_name = "Experiment"
        template_py = '''"""
%s — description.
"""

from vdr import VDR


class %s:

    def run(self, ctx):
        # ctx contains all input data values and imports as VDR objects.
        # Return a dict of output name -> VDR value.
        return {}

    def report(self, results):
        # results is the dict returned by run().
        # Return a list of display strings.
        lines = []
        for key in sorted(results.keys()):
            val = results[key]
            if hasattr(val, "bracket"):
                lines.append("  %%s = %%s" %% (key, val.bracket()))
            else:
                lines.append("  %%s = %%s" %% (key, val))
        return lines
''' % (exp_name, class_name)

        py_path = os.path.join(exp_dir, "experiment.py")
        try:
            with open(py_path, "w") as f:
                f.write(template_py)
        except IOError as e:
            sys.stderr.write("ExperimentMount: cannot write %s: %s\n" % (py_path, e))
            return None

        return exp_dir
    