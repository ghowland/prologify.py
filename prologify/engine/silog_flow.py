# engine/silog_flow.py
# Typed execution pipeline: PrologFlowConfig equivalent.
# Runs a sequence of named items, each performing an operation.

import sys
from prologify.core.types import Term, Fact, Rule, RuleSet, QueryResult, Row
from prologify.core.enums import TermType, PrologOperation
from prologify.engine.silog_query import run_flow_rule_set, search_full
from prologify.programs.program_loader import load_rule_set, load_rule

class FlowItemResult:
    """Result of one flow item execution."""

    def __init__(self):
        self.kind = "none"
        self.name = ""
        self.result = QueryResult()
        self.pass_val = False
        self.number = 0.0
        self.lines = []


def _flow_result_to_query(flow_result):
    """Extract QueryResult from the last sealed ResultSet of a FlowResult."""
    if len(flow_result.results) == 0:
        return QueryResult()
    sealed = flow_result.results[len(flow_result.results) - 1]
    qr = QueryResult()
    qr.columns = sealed.columns
    qr.rows = sealed.rows
    return qr


def resolve_item_result(results, index, name):
    """Find an item result by index first (not -1), then by name (back-to-front).
    Returns FlowItemResult or None."""
    if index != -1:
        if index >= 0:
            if index < len(results):
                return results[index]
            return None
        # Negative index from back: -2 = last, -3 = second-to-last, etc.
        # Map: -2 -> results[-1], -3 -> results[-2]
        py_index = index + 1  # -2 -> -1, -3 -> -2
        abs_index = len(results) + py_index
        if 0 <= abs_index < len(results):
            return results[abs_index]
        return None

    if not name:
        return None
    i = len(results)
    while i > 0:
        i -= 1
        if results[i].name == name:
            return results[i]
    return None


def item_result_bool(item_result):
    """Python-bool truthiness of an item result."""
    if item_result.kind == "none":
        return False
    if item_result.kind == "query":
        return len(item_result.result.rows) > 0
    if item_result.kind == "gate":
        return item_result.pass_val
    if item_result.kind == "operation":
        return item_result.pass_val
    if item_result.kind == "format":
        return len(item_result.lines) > 0
    return False


def _load_item_rule_set(item):
    """Get a RuleSet from an item: inline rule_set dict or file path."""
    rs_data = item.get("rule_set", None)
    if rs_data is not None and isinstance(rs_data, dict):
        rs = RuleSet()
        rs.name = rs_data.get("name", "")
        rules_data = rs_data.get("rules", [])
        rs.rules = [load_rule(r) for r in rules_data]
        return rs

    rs_path = item.get("rule_set_path", "")
    if rs_path:
        try:
            return load_rule_set(rs_path)
        except Exception as e:
            sys.stderr.write("SILOG FLOW: failed to load rule set: %s: %s\n" % (rs_path, e))
            return None

    return None


def _run_item_query(registry, item, results):
    """Execute a SilogQuery item."""
    ir = FlowItemResult()
    ir.kind = "query"

    rs = _load_item_rule_set(item)
    if rs is None:
        return ir

    flow_result = run_flow_rule_set(registry, rs)
    ir.result = _flow_result_to_query(flow_result)

    sort_col = item.get("sort_column", "")
    if sort_col:
        from prologify.engine.silog_helpers import sort_rows
        ascending = item.get("sort_ascending", True)
        sort_rows(ir.result, sort_col, ascending)

    ir.pass_val = len(ir.result.rows) > 0
    ir.number = float(len(ir.result.rows))
    return ir


def _run_item_count(registry, item, results):
    """Execute a SilogCount item."""
    ir = FlowItemResult()
    ir.kind = "operation"

    rs = _load_item_rule_set(item)
    if rs is None:
        return ir

    flow_result = run_flow_rule_set(registry, rs)
    qr = _flow_result_to_query(flow_result)
    ir.number = float(len(qr.rows))
    ir.pass_val = len(qr.rows) > 0
    return ir


def _run_item_ask(registry, item, results):
    """Execute a SilogAsk item."""
    ir = FlowItemResult()
    ir.kind = "operation"

    rs = _load_item_rule_set(item)
    if rs is None:
        return ir

    flow_result = run_flow_rule_set(registry, rs)
    qr = _flow_result_to_query(flow_result)
    exists = len(qr.rows) > 0
    ir.pass_val = exists
    ir.number = 1.0 if exists else 0.0
    return ir


def _run_item_test_bool(item, results, gated_ref):
    """Boolean gate: check a prior result's truthiness."""
    ir = FlowItemResult()
    ir.kind = "gate"

    input_index = item.get("input_index", -1)
    input_name = item.get("input_name", "")
    target = resolve_item_result(results, input_index, input_name)

    if target is None:
        ir.pass_val = False
    else:
        ir.pass_val = item_result_bool(target)

    if not ir.pass_val:
        gated_ref[0] = True

    return ir


# Operation code mapping
_OP_MAP = {
    PrologOperation.SilogQuery: "query",
    PrologOperation.SilogCount: "count",
    PrologOperation.SilogAsk: "ask",
    PrologOperation.TestBool: "test_bool",
}


def execute_flow(registry, flow_config):
    """Execute a flow pipeline.
    flow_config is a dict with keys: name, items, queries.
    Items is a list of item dicts. Each has: name, operation, rule_set, etc.
    Returns a list of FlowItemResult."""
    items = flow_config.get("items", [])
    results = []
    gated = [False]

    for item_index in range(len(items)):
        item = items[item_index]

        if gated[0]:
            ir = FlowItemResult()
            ir.name = item.get("output_name", item.get("name", ""))
            results.append(ir)
            continue

        op = item.get("operation", PrologOperation.NoneOp)
        if isinstance(op, str):
            # Allow string operation names
            op_map_str = {
                "SilogQuery": PrologOperation.SilogQuery,
                "SilogCount": PrologOperation.SilogCount,
                "SilogAsk": PrologOperation.SilogAsk,
                "TestBool": PrologOperation.TestBool,
                "None": PrologOperation.NoneOp,
            }
            op = op_map_str.get(op, PrologOperation.NoneOp)

        if op == PrologOperation.NoneOp:
            ir = FlowItemResult()
        elif op == PrologOperation.SilogQuery:
            ir = _run_item_query(registry, item, results)
        elif op == PrologOperation.SilogCount:
            ir = _run_item_count(registry, item, results)
        elif op == PrologOperation.SilogAsk:
            ir = _run_item_ask(registry, item, results)
        elif op == PrologOperation.TestBool:
            ir = _run_item_test_bool(item, results, gated)
        else:
            ir = FlowItemResult()

        ir.name = item.get("output_name", item.get("name", ""))
        results.append(ir)

    return results
