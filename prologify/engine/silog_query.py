# engine/silog_query.py
# Public query API: search, ask, count, query, run_flow.

from prologify.core.types import Rule, Fact, Row, QueryResult, ResultSet, PatternTemplate
from prologify.core.enums import TermType
from prologify.engine.silog_analysis import ColumnMap, analyze_statement
from prologify.engine.silog_engine import (
    EvalState, eval_statement, copy_row, find_relation,
    get_or_create_relation, relation_append,
)
from prologify.engine.silog_saturation import publish_head


class FlowResult:
    """Output of run_flow: a list of sealed ResultSets."""

    def __init__(self):
        self.results = []


def _seal_result(columns, statement_index, rows, templates):
    """Seal a list of rows into a ResultSet with column names and templates."""
    rs = ResultSet()
    rs.statement_index = statement_index
    rs.columns = list(columns.names)
    rs.rows = rows
    rs.patterns = list(templates)
    return rs


def search(registry, goals):
    """Execute a list of goal Facts. Returns list of Row."""
    columns = ColumnMap()
    rule = Rule()
    rule.head = ""
    rule.body = list(goals)
    templates = []
    stmt = analyze_statement(columns, rule, "search", registry, 0, templates)

    state = EvalState()
    state.columns = columns
    state.statement = stmt
    state.registry = registry
    state.relations = []
    state.templates = templates

    return eval_statement(state)


def search_full(registry, goals):
    """Execute goals and return a QueryResult with columns and rows."""
    columns = ColumnMap()
    rule = Rule()
    rule.head = ""
    rule.body = list(goals)
    templates = []
    stmt = analyze_statement(columns, rule, "search_full", registry, 0, templates)

    state = EvalState()
    state.columns = columns
    state.statement = stmt
    state.registry = registry
    state.relations = []
    state.templates = templates

    rows = eval_statement(state)

    qr = QueryResult()
    qr.columns = list(columns.names)
    qr.rows = rows
    return qr


def ask(registry, goals):
    """Returns True if any results exist for the given goals."""
    rows = search(registry, goals)
    return len(rows) > 0


def count(registry, goals):
    """Returns the number of result rows for the given goals."""
    rows = search(registry, goals)
    return len(rows)


def query(registry, goals, sort_column="", ascending=True):
    """Execute goals, optionally sort, return QueryResult."""
    qr = search_full(registry, goals)
    if sort_column:
        from prologify.engine.silog_helpers import sort_rows
        sort_rows(qr, sort_column, ascending)
    return qr


def run_flow(registry, rule_set):
    """Sequential derivation chain: each rule in the set is executed in order.
    Headed rules publish to relations. Unheaded rules seal into ResultSets.
    Later rules can reference columns from earlier rules (uses_prior).
    Returns a FlowResult."""
    flow_result = FlowResult()
    columns = ColumnMap()
    templates = []
    relations = []
    sealed_results = []
    last_seal_rows = None

    for rule_index in range(len(rule_set.rules)):
        rule = rule_set.rules[rule_index]
        prior_columns = columns.count()

        source = "flow.%s.%d" % (rule_set.name, rule_index)
        stmt = analyze_statement(columns, rule, source, registry, prior_columns, templates)

        state = EvalState()
        state.columns = columns
        state.statement = stmt
        state.registry = registry
        state.relations = relations
        state.templates = templates

        start_rows = last_seal_rows if stmt.uses_prior else None
        produced = eval_statement(state, start_rows)

        if stmt.relation_name:
            publish_head(state, relations, produced)
        else:
            sealed = _seal_result(columns, rule_index, produced, templates)
            sealed_results.append(sealed)
            last_seal_rows = sealed.rows

    flow_result.results = sealed_results
    return flow_result


def run_flow_rule_set(registry, rule_set):
    """Entry point taking a RuleSet directly."""
    return run_flow(registry, rule_set)
