"""Prologify: Prolog reasoning as pure data structures."""

__version__ = "0.4.4"

from prologify.core.types import Term, Fact, Rule, RuleSet, PathNotFound, Row, QueryResult, ResultSet
from prologify.core.enums import TermType, GoalClass, BuiltinOp, ComparisonType

from prologify.mount.json_file_mount import JsonFileMount
from prologify.mount.json_dir_mount import JsonDirMount
from prologify.mount.class_mount import ClassMount
from prologify.mount.mount_registry import MountRegistry

from prologify.engine.silog_query import search, search_full, ask, count, query, run_flow, run_flow_rule_set
from prologify.engine.silog_helpers import v, atom, num, vdr_term, goal

from prologify.programs.program_loader import load_rule_set, save_rule_set

from prologify.mount.mount_proxy import mount_as_object
from prologify.mount.experiment_mount import ExperimentMount
from prologify.mount.vdr_data_mount import VdrDataMount
