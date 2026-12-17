# core/types.py
# Fat struct classes for the prologify type system.
# Each class is a data container with helper methods.
# No inheritance hierarchy. No decorators.

from prologify.core.enums import TermType


class Term:
    """A single term in a fact, rule, or query.
    One field is active based on term_type."""

    def __init__(self):
        self.term_type = TermType.Atom
        self.atom_str = ""
        self.variable_name = ""
        self.number_value = 0.0
        self.list_items = []
        self.vdr_value = None
        self.vdr_vec_value = None
        self.vdr_mat_value = None

    @staticmethod
    def init_atom(s):
        t = Term()
        t.term_type = TermType.Atom
        t.atom_str = s
        return t

    @staticmethod
    def init_variable(name):
        t = Term()
        t.term_type = TermType.Variable
        t.variable_name = name
        return t

    @staticmethod
    def init_number(n):
        t = Term()
        t.term_type = TermType.Number
        t.number_value = float(n)
        return t

    @staticmethod
    def init_list(items):
        t = Term()
        t.term_type = TermType.List
        t.list_items = list(items)
        return t

    @staticmethod
    def init_vdr(v, d, r=0):
        try:
            from vdr import VDR
        except ImportError:
            raise ImportError("vdr-math package required for VDR terms: pip install vdr-math")
        t = Term()
        t.term_type = TermType.Vdr
        t.vdr_value = VDR(v, d, r)
        return t

    @staticmethod
    def init_vdr_from_obj(vdr_obj):
        t = Term()
        t.term_type = TermType.Vdr
        t.vdr_value = vdr_obj
        return t

    @staticmethod
    def init_vdr_vec(vec_obj):
        t = Term()
        t.term_type = TermType.VdrVec
        t.vdr_vec_value = vec_obj
        return t

    @staticmethod
    def init_vdr_mat(mat_obj):
        t = Term()
        t.term_type = TermType.VdrMat
        t.vdr_mat_value = mat_obj
        return t

    def is_unbound(self):
        """The unbound sentinel is a Variable-typed Term.
        Bindings are always ground, so no bound cell is ever Variable."""
        return self.term_type == TermType.Variable

    def to_vdr(self):
        """Auto-promote a Number term to VDR. Returns VDR object or None."""
        if self.term_type == TermType.Vdr:
            return self.vdr_value
        if self.term_type == TermType.Number:
            try:
                from vdr import VDR
            except ImportError:
                return None
            int_val = int(self.number_value)
            if float(int_val) == self.number_value:
                return VDR(int_val)
            else:
                # Approximate as rational: multiply by large power of 10
                scale = 10 ** 15
                numerator = int(round(self.number_value * scale))
                return VDR(numerator, scale)
        return None

    def equals(self, other):
        """Value equality between two terms."""
        if self.term_type != other.term_type:
            return False
        if self.term_type == TermType.Atom:
            return self.atom_str == other.atom_str
        if self.term_type == TermType.Variable:
            return self.variable_name == other.variable_name
        if self.term_type == TermType.Number:
            return self.number_value == other.number_value
        if self.term_type == TermType.Vdr:
            if self.vdr_value is None or other.vdr_value is None:
                return self.vdr_value is other.vdr_value
            return self.vdr_value == other.vdr_value
        if self.term_type == TermType.VdrVec:
            if self.vdr_vec_value is None or other.vdr_vec_value is None:
                return self.vdr_vec_value is other.vdr_vec_value
            return self.vdr_vec_value == other.vdr_vec_value
        if self.term_type == TermType.VdrMat:
            if self.vdr_mat_value is None or other.vdr_mat_value is None:
                return self.vdr_mat_value is other.vdr_mat_value
            return self.vdr_mat_value == other.vdr_mat_value
        if self.term_type == TermType.List:
            if len(self.list_items) != len(other.list_items):
                return False
            for i in range(len(self.list_items)):
                if not self.list_items[i].equals(other.list_items[i]):
                    return False
            return True
        return False

    def to_text(self):
        """Human-readable string representation."""
        if self.term_type == TermType.Atom:
            return "Atom: %s" % self.atom_str
        if self.term_type == TermType.Variable:
            return "Var: %s" % self.variable_name
        if self.term_type == TermType.Number:
            int_val = int(self.number_value)
            if float(int_val) == self.number_value:
                return "Num: %d" % int_val
            return "Num: %s" % self.number_value
        if self.term_type == TermType.Vdr:
            if self.vdr_value is not None:
                return "VDR: %s  (%s)" % (self.vdr_value.bracket(), self.vdr_value.to_float())
            return "VDR: None"
        if self.term_type == TermType.VdrVec:
            return "VdrVec: %d elements" % (len(self.vdr_vec_value) if self.vdr_vec_value else 0)
        if self.term_type == TermType.VdrMat:
            if self.vdr_mat_value is not None:
                return "VdrMat: %dx%d" % (self.vdr_mat_value.nrows, self.vdr_mat_value.ncols)
            return "VdrMat: None"
        if self.term_type == TermType.List:
            return "List: %d items" % len(self.list_items)
        return "Term: unknown type %d" % self.term_type

    def to_float(self):
        """Lossy float export. Returns float or None."""
        if self.term_type == TermType.Number:
            return self.number_value
        if self.term_type == TermType.Vdr and self.vdr_value is not None:
            return self.vdr_value.to_float()
        return None


class Fact:
    """A fact: predicate with arguments."""

    def __init__(self, predicate="", args=None):
        self.predicate = predicate
        self.args = args if args is not None else []

    def to_text(self):
        parts = [a.to_text() for a in self.args]
        return "Fact: %s(%s)" % (self.predicate, ", ".join(parts))


class Rule:
    """A rule: head :- body.
    head is a string (relation name, empty for unheaded).
    head_fact carries args for projection when head is non-empty.
    body is a list of Fact (the goal list)."""

    def __init__(self):
        self.head = ""
        self.head_fact = Fact()
        self.body = []


class FactSet:
    """Named collection of facts."""

    def __init__(self, name="", facts=None):
        self.name = name
        self.facts = facts if facts is not None else []


class RuleSet:
    """Named collection of rules."""

    def __init__(self, name="", rules=None):
        self.name = name
        self.rules = rules if rules is not None else []


class KnowledgeBase:
    """Composites a FactSet and RuleSet."""

    def __init__(self):
        self.name = ""
        self.fact_set = FactSet()
        self.rule_set = RuleSet()
        self.source_id = ""


class PathNotFound:
    """Sentinel for failed path resolution.
    Carries diagnostic information about where resolution failed."""

    def __init__(self, requested_path="", resolved_depth=0, resolved_path="", failed_segment=""):
        self.requested_path = requested_path
        self.resolved_depth = resolved_depth
        self.resolved_path = resolved_path
        self.failed_segment = failed_segment

    def to_text(self):
        return "PathNotFound: '%s' failed at segment '%s' (depth %d, resolved: '%s')" % (
            self.requested_path, self.failed_segment, self.resolved_depth, self.resolved_path
        )


class Row:
    """One row of column bindings in a query result."""

    def __init__(self, cols=None):
        self.cols = cols if cols is not None else []


class PatternTemplate:
    """Template for reconstructing grounded paths from query results."""

    def __init__(self):
        self.segments = []
        self.hole_columns = []
        self.leaf_column = -1


class QueryResult:
    """Engine-truth columns and rows from a query."""

    def __init__(self):
        self.columns = []
        self.rows = []

    def col(self, name):
        """Returns column index for a name, or None."""
        for i in range(len(self.columns)):
            if self.columns[i] == name:
                return i
        return None

    def row_count(self):
        return len(self.rows)

    def number_at(self, row_index, col_name):
        """Returns float value at (row, col) or None."""
        col_index = self.col(col_name)
        if col_index is None:
            return None
        if row_index >= len(self.rows):
            return None
        term = self.rows[row_index].cols[col_index]
        if term.term_type != TermType.Number:
            return None
        return term.number_value

    def text_at(self, row_index, col_name):
        """Returns string value at (row, col) or None."""
        col_index = self.col(col_name)
        if col_index is None:
            return None
        if row_index >= len(self.rows):
            return None
        term = self.rows[row_index].cols[col_index]
        if term.term_type != TermType.Atom:
            return None
        return term.atom_str

    def vdr_at(self, row_index, col_name):
        """Returns VDR object at (row, col) or None."""
        col_index = self.col(col_name)
        if col_index is None:
            return None
        if row_index >= len(self.rows):
            return None
        term = self.rows[row_index].cols[col_index]
        if term.term_type != TermType.Vdr:
            return None
        return term.vdr_value


class ResultSet:
    """Sealed output of one unheaded statement in a flow."""

    def __init__(self):
        self.columns = []
        self.rows = []
        self.patterns = []
        self.statement_index = -1

    def col(self, name):
        for i in range(len(self.columns)):
            if self.columns[i] == name:
                return i
        return None

    def get(self, row_index, col_name):
        """Returns Term at (row, col) or None."""
        col_index = self.col(col_name)
        if col_index is None:
            return None
        if row_index >= len(self.rows):
            return None
        return self.rows[row_index].cols[col_index]

    def path_of(self, row_index, template_index):
        """Grounded path from template with row values substituted.
        Returns string or None."""
        if template_index >= len(self.patterns):
            return None
        if row_index >= len(self.rows):
            return None
        template = self.patterns[template_index]
        row = self.rows[row_index]
        parts = []
        for seg_i in range(len(template.segments)):
            hole_col = template.hole_columns[seg_i]
            if hole_col != -1:
                if hole_col >= len(row.cols):
                    return None
                bound = row.cols[hole_col]
                if bound.is_unbound():
                    return None
                if bound.term_type == TermType.Number:
                    int_val = int(bound.number_value)
                    parts.append(str(int_val))
                elif bound.term_type == TermType.Vdr and bound.vdr_value is not None:
                    int_val = int(bound.vdr_value.to_float())
                    parts.append(str(int_val))
                elif bound.term_type == TermType.Atom:
                    parts.append(bound.atom_str)
                else:
                    return None
            else:
                parts.append(template.segments[seg_i])
        return ".".join(parts)
    