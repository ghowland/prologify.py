# plf/importer.py
# Python function import and builtin registration.
# Registered functions are callable from PLF goals through the engine dispatch.

import sys
import importlib
from prologify.core.types import Term
from prologify.core.enums import TermType
from prologify.engine.vdr_builtins import promote_to_vdr, numeric_value


class RegisteredFunction:
    """One registered Python function available as a PLF builtin."""

    def __init__(self):
        self.plf_name = ""
        self.module_name = ""
        self.function_name = ""
        self.callable_fn = None
        self.args_in = []       # list of {"name", "type", "default"} dicts
        self.args_out = []      # list of {"name", "type"} dicts
        self.is_method = False  # True if first arg is self (call as arg0.fn(arg1,...))
        self.is_filter = False  # True if no output args (row kept/dropped)
        self.is_builtin = False # True for engine-level builtins (abs, neg, floordiv)
        self.category = ""


class FunctionRegistry:
    """Registry of imported Python functions available as PLF builtins."""

    def __init__(self):
        self.functions = {}  # plf_name -> RegisteredFunction

    def register_from_dict(self, entry):
        """Register a function from a stdlib registration dict.
        Returns (plf_name, error_string). Error is empty on success."""
        plf_name = entry.get("plf_name", "")
        if not plf_name:
            return "", "registration missing plf_name"

        rf = RegisteredFunction()
        rf.plf_name = plf_name
        rf.module_name = entry.get("module", "")
        rf.function_name = entry.get("function", "")
        rf.args_in = entry.get("args_in", [])
        rf.args_out = entry.get("args_out", [])
        rf.is_method = entry.get("method", False)
        rf.is_filter = entry.get("filter", False)
        rf.is_builtin = entry.get("builtin", False)
        rf.category = entry.get("category", "")

        # If a pre-resolved callable was provided (from :import), use it
        if "callable" in entry:
            rf.callable_fn = entry["callable"]

        self.functions[plf_name] = rf
        return plf_name, ""

    def register_all(self, entries):
        """Register all entries from a stdlib list.
        Returns (count, errors) where errors is a list of strings."""
        count = 0
        errors = []
        for entry in entries:
            name, err = self.register_from_dict(entry)
            if err:
                errors.append(err)
            else:
                count += 1
        return count, errors

    def lookup(self, plf_name):
        """Find a registered function by PLF name. Returns RegisteredFunction or None."""
        return self.functions.get(plf_name, None)

    def resolve_callable(self, rf):
        """Lazy-resolve the callable for a RegisteredFunction.
        Returns the callable or None on failure."""
        if rf.callable_fn is not None:
            return rf.callable_fn

        if rf.is_builtin:
            fn = _resolve_builtin(rf.function_name)
            if fn is not None:
                rf.callable_fn = fn
            return fn

        try:
            mod = importlib.import_module(rf.module_name)
        except ImportError as e:
            sys.stderr.write("PLF: cannot import %s: %s\n" % (rf.module_name, e))
            return None

        try:
            fn = getattr(mod, rf.function_name)
        except AttributeError:
            sys.stderr.write("PLF: %s has no attribute %s\n" % (rf.module_name, rf.function_name))
            return None

        rf.callable_fn = fn
        return fn


def _resolve_builtin(name):
    """Resolve a builtin function name to a callable.
    These are simple functions that the engine handles directly."""
    if name == "abs":
        return _builtin_abs
    if name == "neg":
        return _builtin_neg
    if name == "floordiv_reduce":
        return _builtin_floordiv
    return None


def _builtin_abs(value):
    """Absolute value for VDR or numeric."""
    if hasattr(value, "__abs__"):
        return abs(value)
    if isinstance(value, (int, float)):
        return abs(value)
    return value


def _builtin_neg(value):
    """Negate a VDR or numeric."""
    if hasattr(value, "__neg__"):
        return -value
    if isinstance(value, (int, float)):
        return -value
    return value


def _builtin_floordiv(value):
    """Floor a VDR quotient to its integer part."""
    if hasattr(value, "to_float"):
        import math
        int_val = int(math.floor(value.to_float()))
        try:
            from vdr import VDR
            return VDR(int_val)
        except ImportError:
            return int_val
    if isinstance(value, float):
        import math
        return float(int(math.floor(value)))
    return value


def dispatch_registered(rf, fn, goal_args, row, state):
    """Call a registered function with arguments from the current row.
    goal_args is the list of Term arguments from the goal.
    Returns (output_term, error_string) or (None, error_string).
    For filter functions, returns (True/False, "")."""
    # Resolve input arguments
    input_values = []
    arg_specs = rf.args_in
    goal_offset = 0

    for i in range(len(arg_specs)):
        spec = arg_specs[i]
        expected_type = spec.get("type", "vdr")
        default = spec.get("default", None)

        if goal_offset < len(goal_args):
            term = goal_args[goal_offset]
            goal_offset += 1

            # Resolve term value
            val = _term_to_python(term, expected_type)
            if val is None:
                if default is not None:
                    val = default
                else:
                    return None, "argument %d (%s) is unbound" % (i, spec.get("name", "?"))
            input_values.append(val)
        elif default is not None:
            input_values.append(default)
        else:
            return None, "not enough arguments for %s" % rf.plf_name

    # Call the function
    try:
        if rf.is_method and len(input_values) > 0:
            obj = input_values[0]
            method = getattr(obj, rf.function_name, None)
            if method is None:
                return None, "%s has no method %s" % (type(obj).__name__, rf.function_name)
            result = method(*input_values[1:])
        else:
            result = fn(*input_values)
    except Exception as e:
        return None, "call failed: %s" % str(e)

    # Handle filter functions
    if rf.is_filter:
        if isinstance(result, bool):
            return result, ""
        # Property access returns the value itself; treat truthy as pass
        return bool(result), ""

    # Convert result to Term
    if len(rf.args_out) == 0:
        return True, ""

    out_type = rf.args_out[0].get("type", "vdr")
    out_term = _python_to_term(result, out_type)
    if out_term is None:
        return None, "cannot convert result to term"
    return out_term, ""


def _term_to_python(term, expected_type):
    """Convert a Term to a Python value based on expected type."""
    if term.term_type == TermType.Variable:
        return None  # unbound

    if expected_type == "int":
        if term.term_type == TermType.Number:
            return int(term.number_value)
        if term.term_type == TermType.Vdr and term.vdr_value is not None:
            return int(term.vdr_value.to_float())
        return None

    if expected_type == "number":
        if term.term_type == TermType.Number:
            return term.number_value
        if term.term_type == TermType.Vdr and term.vdr_value is not None:
            return term.vdr_value.to_float()
        return None

    if expected_type == "vdr":
        vdr_obj = promote_to_vdr(term)
        return vdr_obj

    if expected_type == "vdr_vec":
        if term.term_type == TermType.VdrVec:
            return term.vdr_vec_value
        return None

    if expected_type == "vdr_mat":
        if term.term_type == TermType.VdrMat:
            return term.vdr_mat_value
        return None

    if expected_type == "atom":
        if term.term_type == TermType.Atom:
            return term.atom_str
        return str(term.to_text())

    # Default: try numeric
    val = numeric_value(term)
    if val is not None:
        return val
    if term.term_type == TermType.Atom:
        return term.atom_str
    return None


def _python_to_term(value, out_type):
    """Convert a Python value to a Term based on output type."""
    if value is None:
        return None

    if out_type == "vdr":
        if hasattr(value, "v") and hasattr(value, "d"):
            return Term.init_vdr_from_obj(value)
        if isinstance(value, (int, float)):
            try:
                from vdr import VDR
                if isinstance(value, int):
                    return Term.init_vdr_from_obj(VDR(value))
                scale = 10 ** 15
                return Term.init_vdr_from_obj(VDR(int(round(value * scale)), scale))
            except ImportError:
                return Term.init_number(float(value))
        return None

    if out_type == "number":
        if isinstance(value, (int, float)):
            return Term.init_number(float(value))
        if hasattr(value, "to_float"):
            return Term.init_number(value.to_float())
        return None

    if out_type == "int":
        if isinstance(value, int):
            return Term.init_number(float(value))
        if isinstance(value, float):
            return Term.init_number(float(int(value)))
        return None

    if out_type == "atom":
        return Term.init_atom(str(value))

    if out_type == "vdr_vec":
        if hasattr(value, "__len__"):
            return Term.init_vdr_vec(value)
        return None

    if out_type == "vdr_mat":
        if hasattr(value, "nrows"):
            return Term.init_vdr_mat(value)
        return None

    # Fallback: try VDR, then number, then atom
    if hasattr(value, "v") and hasattr(value, "d"):
        return Term.init_vdr_from_obj(value)
    if isinstance(value, (int, float)):
        return Term.init_number(float(value))
    if isinstance(value, str):
        return Term.init_atom(value)
    if isinstance(value, bool):
        return Term.init_number(1.0 if value else 0.0)
    return Term.init_atom(str(value))
