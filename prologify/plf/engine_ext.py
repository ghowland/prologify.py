# plf/engine_ext.py
# Engine extension: dispatch registered PLF functions through the waterfall.
# This module provides pass_registered() which is called by the engine
# when a goal predicate matches a registered function name.

import sys
from prologify.core.types import Term, Row
from prologify.core.enums import TermType
from prologify.engine.silog_engine import (
    Staged, new_row_from, copy_row, bound_value, arg_value,
)


def pass_registered(state, goal, in_rows, fn_registry):
    """Evaluate a registered function goal.
    fn_registry is a FunctionRegistry instance.
    Returns a list of output rows."""
    col_count = state.columns.count()
    out_rows = []

    rf = fn_registry.lookup(goal.predicate)
    if rf is None:
        # Also try without leading prefix
        rf = fn_registry.lookup(goal.relation_name)
    if rf is None:
        return out_rows

    fn = fn_registry.resolve_callable(rf)
    if fn is None:
        return out_rows

    n_in = len(rf.args_in)
    n_out = len(rf.args_out)
    total_args = n_in + n_out

    for row in in_rows:
        # Collect input arguments from the goal
        input_terms = []
        all_bound = True

        for i in range(min(n_in, len(goal.args))):
            term = arg_value(row, goal, i)
            if term is None:
                # Check for default
                default = rf.args_in[i].get("default", None) if i < len(rf.args_in) else None
                if default is not None:
                    # Create a term from the default
                    if isinstance(default, int):
                        term = Term.init_number(float(default))
                    elif isinstance(default, float):
                        term = Term.init_number(default)
                    else:
                        term = Term.init_atom(str(default))
                else:
                    all_bound = False
                    break
            input_terms.append(term)

        if not all_bound:
            continue

        # Fill in missing args with defaults
        while len(input_terms) < n_in:
            idx = len(input_terms)
            if idx < len(rf.args_in):
                default = rf.args_in[idx].get("default", None)
                if default is not None:
                    if isinstance(default, int):
                        input_terms.append(Term.init_number(float(default)))
                    elif isinstance(default, float):
                        input_terms.append(Term.init_number(default))
                    else:
                        input_terms.append(Term.init_atom(str(default)))
                else:
                    all_bound = False
                    break
            else:
                break

        if not all_bound:
            continue

        # Dispatch the call
        from prologify.plf.importer import dispatch_registered
        result, err = dispatch_registered(rf, fn, input_terms, row, state)

        if err:
            sys.stderr.write("PLF: %s: %s\n" % (rf.plf_name, err))
            continue

        if rf.is_filter:
            # Filter: keep or drop row
            if result:
                out_rows.append(copy_row(col_count, row))
            continue

        if result is None:
            continue

        # Bind the output term to the output argument column
        if n_out > 0 and n_in < len(goal.args):
            out_col = goal.arg_cols[n_in] if n_in < len(goal.arg_cols) else -1
            if out_col != -1:
                # Check if already bound
                existing = bound_value(row, None, out_col)
                if existing is not None:
                    # Bound: test equality
                    from prologify.engine.silog_engine import term_test_equals
                    if term_test_equals(existing, result):
                        out_rows.append(copy_row(col_count, row))
                else:
                    staged = Staged()
                    staged.stage(out_col, result)
                    out_rows.append(new_row_from(col_count, row, staged))
            else:
                out_rows.append(copy_row(col_count, row))
        else:
            out_rows.append(copy_row(col_count, row))

    return out_rows
