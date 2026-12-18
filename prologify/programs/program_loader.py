# programs/program_loader.py
# Load and save RuleSet programs as JSON.
# No text parsing. JSON structure directly encodes Term/Fact/Rule.

import json
from prologify.core.enums import TermType
from prologify.core.types import Term, Fact, Rule, RuleSet

# Term type name to TermType int mapping
_TERM_TYPE_MAP = {
    "atom": TermType.Atom,
    "variable": TermType.Variable,
    "number": TermType.Number,
    "list": TermType.List,
    "vdr": TermType.Vdr,
    "vdr_vec": TermType.VdrVec,
    "vdr_mat": TermType.VdrMat,
}


def load_term(d):
    """Construct a Term from a JSON dict.
    The 'type' field selects which Term constructor to use.
    Returns a Term. Raises ValueError on invalid type."""
    if not isinstance(d, dict):
        raise ValueError("load_term: expected dict, got %s" % type(d).__name__)

    type_name = d.get("type", "")
    if type_name not in _TERM_TYPE_MAP:
        raise ValueError("load_term: unknown type '%s'. Valid types: %s" % (
            type_name, ", ".join(sorted(_TERM_TYPE_MAP.keys()))
        ))

    term_type = _TERM_TYPE_MAP[type_name]

    if term_type == TermType.Atom:
        return Term.init_atom(d.get("atom", ""))

    if term_type == TermType.Variable:
        return Term.init_variable(d.get("variable", ""))

    if term_type == TermType.Number:
        return Term.init_number(d.get("number", 0))

    if term_type == TermType.List:
        items_data = d.get("items", [])
        items = [load_term(item) for item in items_data]
        return Term.init_list(items)

    if term_type == TermType.Vdr:
        v = d.get("v", 0)
        d_val = d.get("d", 1)
        r = d.get("r", 0)
        return Term.init_vdr(v, d_val, r)

    if term_type == TermType.VdrVec:
        try:
            from vdr.linalg import Vec
            from vdr import VDR
        except ImportError:
            raise ImportError("vdr-math package required for VDR vec terms")
        elements_data = d.get("elements", [])
        elements = []
        for elem in elements_data:
            elements.append(VDR(elem.get("v", 0), elem.get("d", 1), elem.get("r", 0)))
        return Term.init_vdr_vec(Vec(elements))

    if term_type == TermType.VdrMat:
        try:
            from vdr.linalg import Mat
            from vdr import VDR
        except ImportError:
            raise ImportError("vdr-math package required for VDR mat terms")
        rows_data = d.get("rows", [])
        rows = []
        for row_data in rows_data:
            row = []
            for elem in row_data:
                row.append(VDR(elem.get("v", 0), elem.get("d", 1), elem.get("r", 0)))
            rows.append(row)
        return Term.init_vdr_mat(Mat(rows))

    raise ValueError("load_term: unhandled type '%s'" % type_name)


def load_fact(d):
    """Construct a Fact from a JSON dict."""
    if not isinstance(d, dict):
        raise ValueError("load_fact: expected dict, got %s" % type(d).__name__)

    predicate = d.get("predicate", "")
    args_data = d.get("args", [])
    args = [load_term(a) for a in args_data]
    return Fact(predicate, args)


def load_rule(d):
    """Construct a Rule from a JSON dict."""
    if not isinstance(d, dict):
        raise ValueError("load_rule: expected dict, got %s" % type(d).__name__)

    rule = Rule()
    rule.head = d.get("head", "")

    head_fact_data = d.get("head_fact", None)
    if head_fact_data is not None:
        rule.head_fact = load_fact(head_fact_data)
    else:
        rule.head_fact = Fact()

    body_data = d.get("body", [])
    rule.body = [load_fact(f) for f in body_data]

    return rule


def load_rule_set(file_path):
    """Load a RuleSet from a JSON file. Returns a RuleSet.
    Raises IOError on file error, ValueError on parse error."""
    with open(file_path, "r") as f:
        data = json.load(f)

    rule_set = RuleSet()
    rule_set.name = data.get("name", "")
    rules_data = data.get("rules", [])
    rule_set.rules = [load_rule(r) for r in rules_data]

    return rule_set


def save_term(term):
    """Serialise a Term to a JSON-compatible dict."""
    if term.term_type == TermType.Atom:
        return {"type": "atom", "atom": term.atom_str}

    if term.term_type == TermType.Variable:
        return {"type": "variable", "variable": term.variable_name}

    if term.term_type == TermType.Number:
        return {"type": "number", "number": term.number_value}

    if term.term_type == TermType.List:
        return {"type": "list", "items": [save_term(item) for item in term.list_items]}

    if term.term_type == TermType.Vdr:
        if term.vdr_value is not None:
            d = {"type": "vdr", "v": term.vdr_value.v, "d": term.vdr_value.d}
            if hasattr(term.vdr_value, "r") and term.vdr_value.r is not None:
                r_obj = term.vdr_value.r
                if hasattr(r_obj, "base"):
                    d["r"] = _save_remainder(r_obj)
                else:
                    d["r"] = int(r_obj) if r_obj else 0
            else:
                d["r"] = 0
            return d
        return {"type": "vdr", "v": 0, "d": 1, "r": 0}

    if term.term_type == TermType.VdrVec:
        if term.vdr_vec_value is not None:
            elements = []
            for i in range(len(term.vdr_vec_value)):
                elem = term.vdr_vec_value[i]
                elements.append({"v": elem.v, "d": elem.d, "r": 0})
            return {"type": "vdr_vec", "elements": elements}
        return {"type": "vdr_vec", "elements": []}

    if term.term_type == TermType.VdrMat:
        if term.vdr_mat_value is not None:
            rows = []
            for i in range(term.vdr_mat_value.nrows):
                row = []
                for j in range(term.vdr_mat_value.ncols):
                    elem = term.vdr_mat_value[i, j]
                    row.append({"v": elem.v, "d": elem.d, "r": 0})
                rows.append(row)
            return {"type": "vdr_mat", "rows": rows}
        return {"type": "vdr_mat", "rows": []}

    return {"type": "atom", "atom": ""}


def _save_remainder(r_obj):
    """Serialise a Remainder object to a dict."""
    if hasattr(r_obj, "is_zero") and r_obj.is_zero:
        return 0
    result = {"base": getattr(r_obj, "base", 0)}
    children = getattr(r_obj, "children", [])
    if children:
        result["children"] = [{"v": c.v, "d": c.d, "r": 0} for c in children]
    else:
        result["children"] = []
    return result


def save_fact(fact):
    """Serialise a Fact to a JSON-compatible dict."""
    return {
        "predicate": fact.predicate,
        "args": [save_term(a) for a in fact.args]
    }


def save_rule(rule):
    """Serialise a Rule to a JSON-compatible dict."""
    return {
        "head": rule.head,
        "head_fact": save_fact(rule.head_fact),
        "body": [save_fact(f) for f in rule.body]
    }


def load_experiment_json(file_path):
    """Load an experiment JSON file. Returns (rule_set, outputs_list, directives_list).
    The outputs list contains dicts with 'name', 'variable', and 'description' fields.
    The directives list contains dicts with 'type' and 'args' fields for mount/import directives.
    Raises IOError on file error, ValueError on parse error."""
    with open(file_path, "r") as f:
        data = json.load(f)

    rule_set = RuleSet()
    rule_set.name = data.get("name", "")
    rules_data = data.get("rules", [])
    rule_set.rules = [load_rule(r) for r in rules_data]

    outputs = data.get("outputs", [])
    directives = data.get("directives", [])

    return rule_set, outputs, directives


def save_rule_set(file_path, rule_set):
    """Save a RuleSet to a JSON file."""
    data = {
        "name": rule_set.name,
        "rules": [save_rule(r) for r in rule_set.rules]
    }
    with open(file_path, "w") as f:
        json.dump(data, f, indent=2)
        