#!/usr/bin/python
"""Checks additional rules not covered by the other linters."""

# Each rule is a Rule subclass with a check() which takes a parsed file and yields the line and
# what is wrong with it. Rule also provides the tree walking a rule is likely to want. A line
# which has to break a rule can say so with a comment naming that rule, unless the rule sets
# ALLOWS_EXCEPTIONS to False:
#
#     the_awkward_line()  # orca-rules: the-name-of-the-rule

import ast
import pathlib
import sys
from collections.abc import Iterator
from functools import cache
from itertools import pairwise
from typing import ClassVar, NamedTuple

Assignments = dict[str, list[tuple[int, ast.AST | None]]]
PREDICATE_PREFIXES = ("is_", "has_", "can_", "should_", "supports_")


class Problem(NamedTuple):
    """Something a rule check found."""

    line: int
    rule: str
    description: str

    def __str__(self) -> str:
        return f"{self.line}: {self.rule}: {self.description}"


class Rule:
    """Base class for rules Orca's code is expected to follow."""

    ALLOWS_EXCEPTIONS: ClassVar[bool] = True

    def __init__(self, path: str) -> None:
        self.path = path

    def check(self, tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Yields the line and the description, for each break of this rule."""

        raise NotImplementedError

    @staticmethod
    def type_name(expr: ast.expr | None) -> str:
        """Returns the unqualified name of a type or decorator."""

        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            try:
                expr = ast.parse(expr.value, mode="eval").body
            except SyntaxError:
                return ""
        if isinstance(expr, ast.Subscript):
            expr = expr.value
        if isinstance(expr, ast.Name):
            return expr.id
        if isinstance(expr, ast.Attribute):
            return expr.attr
        if isinstance(expr, ast.Constant) and expr.value is None:
            return "None"
        return ""

    @staticmethod
    def is_lookup(name: str) -> bool:
        """Recognizes lookups by Orca's naming conventions."""

        name = name.removeprefix("_")
        if name.startswith(("get_or_", "get_and_", "find_or_")):
            return False
        return name.startswith(("get_", "find_", *PREDICATE_PREFIXES))

    @staticmethod
    def scopes(tree: ast.Module) -> Iterator[ast.AST]:
        """Yields the module and everything in it which has its own names."""

        yield tree
        for node in ast.walk(tree):
            if Rule.starts_a_scope(node):
                yield node

    @staticmethod
    def starts_a_scope(node: ast.AST) -> bool:
        """Returns True if the names in this node's body are its own."""

        return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef))

    @staticmethod
    def nodes_in(scope: ast.AST) -> Iterator[ast.AST]:
        """Yields the nodes belonging to this scope, without descending into the ones inside it."""

        for child in ast.iter_child_nodes(scope):
            yield child
            if not Rule.starts_a_scope(child):
                yield from Rule.nodes_in(child)

    @staticmethod
    def assignments_in(scope: ast.AST) -> Assignments:  # pylint: disable=too-many-branches
        """Returns the line and the value of everything assigned to each name in this scope."""

        # A name assigned in a way we cannot read, such as a for loop target or unpacking, is
        # recorded with no value, so no rule treats it as known.
        assigned: Assignments = {}
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = scope.args
            for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
                Rule._record(assigned, arg.arg, 0, arg)
            for variadic in (args.vararg, args.kwarg):
                if variadic:
                    Rule._record(assigned, variadic.arg, 0, None)
        for node in Rule.nodes_in(scope):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    Rule._record_target(assigned, target, node.value, node.lineno)
            elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
                Rule._record_target(assigned, node.target, node.value, node.lineno)
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                Rule._record_target(assigned, node.target, None, node.lineno)
            elif isinstance(node, ast.Delete):
                for target in node.targets:
                    Rule._record_target(assigned, target, None, node.lineno)
            elif sys.version_info >= (3, 12) and isinstance(node, ast.TypeAlias):
                Rule._record_target(assigned, node.name, None, node.lineno)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                # The name belongs to another scope for the whole of this one, so we cannot read it.
                for name in node.names:
                    Rule._record(assigned, name, 0, None)
            elif isinstance(node, ast.withitem):
                Rule._record_target(assigned, node.optional_vars, None, node.context_expr.lineno)
            elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                # A comprehension binds its targets before the expression which uses them.
                for clause in node.generators:
                    Rule._record_target(assigned, clause.target, None, node.lineno)
            else:
                for name in Rule._names_bound_by(node):
                    assert isinstance(node, (ast.stmt, ast.alias, ast.pattern, ast.ExceptHandler))
                    Rule._record(assigned, name, node.lineno, None)
        return assigned

    @staticmethod
    def _record(assigned: Assignments, name: str, line: int, value: ast.AST | None) -> None:
        """Records that the name was given the value on this line."""

        assigned.setdefault(name, []).append((line, value))

    @staticmethod
    def _record_target(
        assigned: Assignments, target: ast.AST | None, value: ast.AST | None, line: int
    ) -> None:
        """Records that everything assigned by target was given value on this line."""

        if target is None:
            return
        for node in ast.walk(target):
            if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                # Unpacking gives each name part of the value, and we cannot tell which part.
                whole = value if node is target else None
                Rule._record(assigned, node.id, line, whole)

    @staticmethod
    def _names_bound_by(node: ast.AST) -> list[str]:
        """Returns the names this node binds, whose values we cannot read."""

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return [node.name]
        if isinstance(node, ast.alias):
            return [node.asname or node.name.split(".")[0]]
        if isinstance(node, ast.MatchMapping):
            return [node.rest] if node.rest else []
        if isinstance(node, (ast.MatchAs, ast.MatchStar, ast.ExceptHandler)):
            return [node.name] if node.name else []
        return []

    @staticmethod
    def values_above(name: ast.Name, assigned: Assignments, line: int) -> list[ast.AST | None]:
        """Returns everything assigned to the name above this line."""

        return [value for at, value in assigned.get(name.id, []) if at <= line]

    @staticmethod
    def is_literal_string(
        node: ast.AST | None,
        assigned: Assignments,
        line: int,
        seen: frozenset[str] = frozenset(),
    ) -> bool:
        """Returns True if this is a string written out in the source."""

        literal = Rule.is_literal_string
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str)
        if isinstance(node, ast.JoinedStr):
            return not any(isinstance(part, ast.FormattedValue) for part in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return literal(node.left, assigned, line, seen) and literal(
                node.right, assigned, line, seen
            )
        if isinstance(node, ast.Name) and node.id not in seen:
            values = Rule.values_above(node, assigned, line)
            return bool(values) and all(
                literal(value, assigned, line, seen | {node.id}) for value in values
            )
        return False

    @staticmethod
    def calls(node: ast.AST, name: str, arguments: int) -> bool:
        """Returns True if this is a call to name() with at least that many arguments."""

        return (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == name
            and len(node.args) >= arguments
        )


class PrintMessageArguments(Rule):
    """Requires the message given to debug.print_message() to be a simple string."""

    # We want to limit print_message() to simple messages and use print_tokens() for everything
    # else. This prevents performance issues resulting from stringification which might be unused
    # due to the debug level. It will also make it possible to perform additional processing based
    # on the type of object, both during and post capture.

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports each print_message() whose message should make it a print_tokens() call."""

        for scope in Rule.scopes(tree):
            assigned = Rule.assignments_in(scope)
            for node in Rule.nodes_in(scope):
                if not isinstance(node, ast.Call) or not Rule.calls(node, "print_message", 2):
                    continue
                problem = PrintMessageArguments._problem_description(node, assigned)
                if problem:
                    yield node.lineno, problem

    @staticmethod
    def _problem_description(call: ast.Call, assigned: Assignments) -> str:
        """Returns what is wrong with the call's message, or an empty string if nothing is."""

        message = call.args[1]
        if Rule.is_literal_string(message, assigned, call.lineno):
            return ""
        if not isinstance(message, ast.Name):
            return "the message is not a literal string; use debug.print_tokens()"
        if not Rule.values_above(message, assigned, call.lineno):
            return (
                f"cannot tell what {message.id} holds here; "
                f"assign a literal string to it, or use debug.print_tokens()"
            )
        return (
            f"{message.id} is not always a literal string; give the message its own name, "
            f"or use debug.print_tokens()"
        )


class PrintTokensItems(Rule):
    """Requires each item of a debug.print_tokens() token list to be text or a value, not both."""

    # Only the items visible at the call are checked. A list built in another function is not.

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports each token item which mixes text with a value."""

        for scope in Rule.scopes(tree):
            assigned = Rule.assignments_in(scope)
            added = PrintTokensItems._items_added_in(scope)
            for node in Rule.nodes_in(scope):
                if isinstance(node, ast.Call) and Rule.calls(node, "print_tokens", 2):
                    yield from PrintTokensItems._problems_at(node, assigned, added)

    @staticmethod
    def _items_added_in(scope: ast.AST) -> dict[str, list[tuple[int, ast.expr]]]:
        """Returns the line and the item for each item added to a list in this scope."""

        added: dict[str, list[tuple[int, ast.expr]]] = {}
        for node in Rule.nodes_in(scope):
            for name, item in PrintTokensItems._items_added_by(node):
                assert isinstance(node, (ast.Call, ast.stmt))
                added.setdefault(name, []).append((node.lineno, item))
        return added

    @staticmethod
    def _items_added_by(node: ast.AST) -> list[tuple[str, ast.expr]]:
        """Returns the list's name and the item, for each item this node adds to a list."""

        if isinstance(node, ast.Call):
            return PrintTokensItems._items_added_by_call(node)
        if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add):
            if isinstance(node.target, ast.Name):
                name = node.target.id
                return [(name, item) for item in PrintTokensItems._items_of(node.value)]
            return []
        if isinstance(node, ast.AnnAssign):
            if node.value is None:
                return []
            targets: list[ast.AST] = [node.target]
            value: ast.expr = node.value
        elif isinstance(node, ast.Assign):
            targets = list(node.targets)
            value = node.value
        else:
            return []
        found = []
        for target in targets:
            if not isinstance(target, ast.Subscript) or not isinstance(target.value, ast.Name):
                continue
            if isinstance(target.slice, ast.Slice):
                name = target.value.id
                found += [(name, item) for item in PrintTokensItems._items_of(value)]
            else:
                found.append((target.value.id, value))
        return found

    @staticmethod
    def _items_added_by_call(call: ast.Call) -> list[tuple[str, ast.expr]]:
        """Returns the list's name and the item, for each item this call adds to a list."""

        if not isinstance(call.func, ast.Attribute) or not isinstance(call.func.value, ast.Name):
            return []
        name, arguments = call.func.value.id, call.args
        if call.func.attr == "append" and len(arguments) == 1:
            return [(name, arguments[0])]
        if call.func.attr == "insert" and len(arguments) == 2:
            return [(name, arguments[1])]
        if call.func.attr == "extend" and len(arguments) == 1:
            return [(name, item) for item in PrintTokensItems._items_of(arguments[0])]
        return []

    @staticmethod
    def _items_of(values: ast.AST | None) -> list[ast.expr]:
        """Returns the items of a list written in place, or nothing if it is not one."""

        if isinstance(values, (ast.List, ast.Tuple)):
            return list(values.elts)
        return []

    @staticmethod
    def _problems_at(
        call: ast.Call, assigned: Assignments, added: dict[str, list[tuple[int, ast.expr]]]
    ) -> Iterator[tuple[int, str]]:
        """Reports the items of this call's token list which mix text with a value."""

        tokens = call.args[1]
        if isinstance(tokens, (ast.List, ast.Tuple)):
            for item in tokens.elts:
                yield from PrintTokensItems._problem_with(item)
            return
        if not isinstance(tokens, ast.Name):
            return
        for value in Rule.values_above(tokens, assigned, call.lineno):
            for item in PrintTokensItems._items_of(value):
                yield from PrintTokensItems._problem_with(item)
        for at, item in added.get(tokens.id, []):
            if at <= call.lineno:
                yield from PrintTokensItems._problem_with(item)

    @staticmethod
    def _problem_with(item: ast.expr) -> Iterator[tuple[int, str]]:
        """Reports this item, or the items unpacked into it, if it mixes text with a value."""

        if isinstance(item, ast.Starred):
            for spread in PrintTokensItems._items_of(item.value):
                yield from PrintTokensItems._problem_with(spread)
            return
        if PrintTokensItems._mixes_text_and_value(item):
            yield (
                item.lineno,
                "this token mixes text with a value; give the text and the value their own items",
            )

    @staticmethod
    def _mixes_text_and_value(item: ast.AST) -> bool:
        """Returns True if this item is text with a value built into it."""

        text = PrintTokensItems._is_text
        if isinstance(item, ast.JoinedStr):
            return any(isinstance(part, ast.FormattedValue) for part in item.values)
        if isinstance(item, ast.Call):
            if isinstance(item.func, ast.Attribute):
                return item.func.attr == "format"
            return isinstance(item.func, ast.Name) and item.func.id in ("str", "repr", "format")
        if isinstance(item, ast.BinOp) and isinstance(item.op, ast.Mod):
            return text(item.left)
        if isinstance(item, ast.BinOp) and isinstance(item.op, ast.Add):
            mixes = PrintTokensItems._mixes_text_and_value
            return mixes(item.left) or mixes(item.right) or text(item.left) != text(item.right)
        return False

    @staticmethod
    def _is_text(node: ast.AST) -> bool:
        """Returns True if this is a string written in place, rather than a value."""

        if isinstance(node, ast.Constant):
            return isinstance(node.value, str)
        if isinstance(node, ast.JoinedStr):
            return not any(isinstance(part, ast.FormattedValue) for part in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return PrintTokensItems._is_text(node.left) and PrintTokensItems._is_text(node.right)
        return False


class FunctionImports(Rule):
    """Requires Orca functions to be accessed through their modules."""

    ALLOWS_EXCEPTIONS = False

    @staticmethod
    @cache
    def _functions(module: pathlib.Path) -> set[str]:
        """Returns the functions defined by a module without importing it."""

        for path in (
            module.with_suffix(".py"),
            module / "__init__.py",
            module.with_suffix(".py.in"),
            module.with_suffix(".pyi"),
        ):
            if path.is_file():
                tree = ast.parse(path.read_text(encoding="utf-8"))
                return {
                    node.name
                    for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                }
        return set()

    def check(self, tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports direct imports of Orca functions other than translation helpers."""

        source = pathlib.Path(self.path).absolute()
        for node in Rule.nodes_in(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            parts = node.module.split(".") if node.module else []
            if node.level:
                root = source.parents[node.level - 1]
            elif parts and parts[0] == "orca":
                root = pathlib.Path(__file__).parents[1] / "src"
            else:
                continue
            module = root.joinpath(*parts)
            for alias in node.names:
                if module.name == "orca_i18n" and alias.name in ("_", "C_", "ngettext"):
                    continue
                if alias.name in self._functions(module):
                    yield alias.lineno, f"import the module instead of the function {alias.name}"


class ImportsOutsideTopLevel(Rule):
    """Requires every import to be at the top level of the module."""

    ALLOWS_EXCEPTIONS = False

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports each import inside a function or class."""

        for scope in Rule.scopes(tree):
            if scope is tree:
                continue
            for node in Rule.nodes_in(scope):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    yield node.lineno, "import inside a function or class; move it to the top"


class TypeCheckingImports(Rule):
    """Keeps type-only imports with the other imports."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports type-only imports after module assignments or definitions."""

        seen_definition = False
        for node in tree.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)) or Rule.starts_a_scope(node):
                seen_definition = True
            elif seen_definition and isinstance(node, ast.If):
                if Rule.type_name(node.test) != "TYPE_CHECKING":
                    continue
                if any(isinstance(item, (ast.Import, ast.ImportFrom)) for item in node.body):
                    yield (
                        node.lineno,
                        "move TYPE_CHECKING imports above constants, functions and classes",
                    )


class GSettingsKeys(Rule):
    """Requires settings key constants in registry calls."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports hardcoded keys in settings lookups and runtime overrides."""

        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                continue
            if call.func.attr not in ("layered_lookup", "set_runtime_value", "get_runtime_value"):
                continue
            key = next((kw.value for kw in call.keywords if kw.arg == "key"), None)
            if len(call.args) > 1:
                key = call.args[1]
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                yield key.lineno, f"use the settings key constant for {key.value!r}"


class DynamicAttributes(Rule):
    """Discourages dynamic attribute access."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports calls to getattr, hasattr, and setattr."""

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            match node.func:
                case ast.Name(id=name) | ast.Attribute(value=ast.Name(id="builtins"), attr=name):
                    if name in ("getattr", "hasattr", "setattr"):
                        yield node.lineno, f"avoid {name}()"


class PrivateFields(Rule):
    """Requires private storage for the state of ordinary classes."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports the first assignment to each public field in a class."""

        for class_def in ast.walk(tree):
            if not isinstance(class_def, ast.ClassDef):
                continue
            if any(
                Rule.type_name(d.func if isinstance(d, ast.Call) else d) == "dataclass"
                for d in class_def.decorator_list
            ):
                continue
            seen: set[str] = set()
            for line, name in PrivateFields._fields(class_def):
                if not name.startswith("_") and name not in seen:
                    seen.add(name)
                    yield line, f"{class_def.name}.{name} should be private"

    @staticmethod
    def _fields(class_def: ast.ClassDef) -> Iterator[tuple[int, str]]:
        """Yields class data and attributes written on self."""

        for statement in class_def.body:
            if isinstance(statement, (ast.Assign, ast.AnnAssign)) and statement.value is not None:
                targets = (
                    statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                )
                for target in targets:
                    if isinstance(target, ast.Name) and not target.id.isupper():
                        yield target.lineno, target.id
            elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for node in Rule.nodes_in(statement):
                    match node:
                        case ast.Attribute(value=ast.Name(id="self"), attr=name, ctx=ast.Store()):
                            yield node.lineno, name


class KeywordOnlyParameters(Rule):
    """Requires named boolean options and named optional parameters after the third."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports the first parameter that should follow a star."""

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            args = node.args
            positional = [*args.posonlyargs, *args.args]
            if positional and positional[0].arg in ("self", "cls"):
                positional.pop(0)
            if len(positional) == 1 and not args.defaults:
                continue

            first_default = len(positional) - len(args.defaults)
            for i, arg in enumerate(positional):
                default = args.defaults[i - first_default] if i >= first_default else None
                if (
                    (i >= 3 and default is not None)
                    or KeywordOnlyParameters._is_boolean(arg.annotation)
                    or (isinstance(default, ast.Constant) and isinstance(default.value, bool))
                ):
                    yield node.lineno, f"make {arg.arg} keyword-only in {node.name}()"
                    break

    @staticmethod
    def _is_boolean(annotation: ast.expr | None) -> bool:
        """Checks for bool and bool | None."""

        if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
            if isinstance(annotation.right, ast.Constant) and annotation.right.value is None:
                annotation = annotation.left
            elif isinstance(annotation.left, ast.Constant) and annotation.left.value is None:
                annotation = annotation.right
        return isinstance(annotation, ast.Name) and annotation.id == "bool"


class BooleanArguments(Rule):
    """Requires boolean options to be named and rejects positional booleans in AX calls."""

    # One-based positions for stored values and defaults, and for external APIs.
    _POSITIONS: ClassVar[dict[str, tuple[int, ...]]] = {
        "get": (2,),
        "put": (2,),
        "getattr": (3,),
        "get_for_object": (3,),
        "set_for_object": (3,),
        "get_value": (3,),
        "set_value": (3,),
        "set_runtime_value": (3,),
        "set_boolean": (2,),
        "set_property": (2,),
        "Variant": (2,),
        "create_mark": (3,),
        "get_matches": (5,),
        "intern": (2,),
        "lookup": (2,),
        "new": (9,),
        "notify_state_change": (2,),
        "pack_end": (2, 3),
        "pack_start": (2, 3),
        "setParameter": (3,),
    }

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports unexpected positional boolean arguments."""

        for scope in Rule.scopes(tree):
            assigned = None
            for node in Rule.nodes_in(scope):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                is_ax = (
                    isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id.startswith("AX")
                )
                if not is_ax and len(node.args) == 1:
                    continue
                name = Rule.type_name(node.func) or ast.unparse(node.func)
                allowed = () if is_ax else BooleanArguments._POSITIONS.get(name, ())
                for position, arg in enumerate(node.args, 1):
                    if position in allowed:
                        continue
                    if isinstance(arg, ast.Name):
                        if assigned is None:
                            assigned = Rule.assignments_in(scope)
                        values = Rule.values_above(arg, assigned, node.lineno)
                        if not values or not all(BooleanArguments._is_boolean(v) for v in values):
                            continue
                    elif not BooleanArguments._is_boolean(arg):
                        continue
                    message = f"unexpected boolean {ast.unparse(arg)} as argument {position}"
                    yield arg.lineno, f"{message} of {name}(). Check the value or use a keyword"

    @staticmethod
    def _is_boolean(value: ast.AST | None) -> bool:
        """Checks for boolean parameters, expressions and calls to predicates."""

        if isinstance(value, ast.arg):
            return isinstance(value.annotation, ast.Name) and value.annotation.id == "bool"
        if isinstance(value, ast.Compare):
            return True
        if isinstance(value, ast.UnaryOp):
            return isinstance(value.op, ast.Not)
        if isinstance(value, ast.Constant):
            return isinstance(value.value, bool)
        if isinstance(value, ast.Call):
            name = Rule.type_name(value.func).removeprefix("_")
            return name == "bool" or name.startswith(PREDICATE_PREFIXES)
        return False


class SubprocessCalls(Rule):
    """Checks for missing timeouts and discarded exit statuses."""

    @staticmethod
    def _imports(tree: ast.Module) -> tuple[set[str], dict[str, str]]:
        """Returns local names for subprocess and its imported functions."""

        modules: set[str] = set()
        functions: dict[str, str] = {}
        for node in Rule.nodes_in(tree):
            match node:
                case ast.Import(names=names):
                    modules.update(a.asname or a.name for a in names if a.name == "subprocess")
                case ast.ImportFrom(module="subprocess", level=0, names=names):
                    functions.update((a.asname or a.name, a.name) for a in names)
        return modules, functions

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports calls that can wait indefinitely or silently ignore failure."""

        modules, functions = SubprocessCalls._imports(tree)
        if not modules and not functions:
            return

        discarded = {node.value for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        calls = (node for node in ast.walk(tree) if isinstance(node, ast.Call))
        for call in calls:
            match call.func:
                case ast.Name(id=key):
                    name = functions.get(key)
                case ast.Attribute(value=ast.Name(id=key), attr=attr) if key in modules:
                    name = attr
                case _:
                    continue
            if name not in ("run", "call", "check_call", "check_output"):
                continue

            options = {kw.arg: kw.value for kw in call.keywords}
            timeout = options.get("timeout")
            if timeout is None or (isinstance(timeout, ast.Constant) and timeout.value is None):
                yield call.lineno, f"set a timeout for subprocess.{name}()"
            if call in discarded and name in ("run", "call"):
                check = options.get("check")
                if not isinstance(check, ast.Constant) or check.value is not True:
                    yield call.lineno, "use subprocess.run() with check=True or inspect the result"


class TypeAnnotations(Rule):
    """Requires annotated functions and a specific type in place of Any."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Checks function signatures and explicit uses of Any."""

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.returns is None:
                    yield node.lineno, f"missing return type for {node.name}"
                args = node.args
                positional = [*args.posonlyargs, *args.args]
                if positional and positional[0].arg in ("self", "cls"):
                    positional.pop(0)
                for arg in [*positional, *args.kwonlyargs, args.vararg, args.kwarg]:
                    if arg and arg.annotation is None:
                        yield arg.lineno, f"missing type for {arg.arg}"
            elif isinstance(node, ast.alias) and node.name == "Any" and node.asname:
                yield node.lineno, "do not alias Any"
            if isinstance(node, (ast.expr, ast.stmt, ast.arg)) and TypeAnnotations._uses_any(node):
                yield node.lineno, "use a specific type instead of Any"

    @staticmethod
    def _uses_any(node: ast.AST) -> bool:
        """Checks names and quoted type expressions."""

        if isinstance(node, ast.Name):
            return node.id == "Any"
        if isinstance(node, ast.Attribute):
            return node.attr == "Any"
        if isinstance(node, (ast.arg, ast.AnnAssign)):
            annotation = node.annotation
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            annotation = node.returns
        elif (
            isinstance(node, ast.Call)
            and len(node.args) == 2
            and (
                (isinstance(node.func, ast.Name) and node.func.id == "cast")
                or Rule.calls(node, "cast", 2)
            )
        ):
            annotation = node.args[0]
        else:
            return False
        if not isinstance(annotation, ast.Constant) or not isinstance(annotation.value, str):
            return False
        if "Any" not in annotation.value:
            return False
        try:
            expression = ast.parse(annotation.value, mode="eval")
        except SyntaxError:
            return False
        return any(TypeAnnotations._uses_any(part) for part in ast.walk(expression))


class FunctionNames(Rule):
    """Checks names against the return type and simple attribute access."""

    _ITERATORS = ("Iterator", "Generator", "AsyncIterator", "AsyncGenerator")

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports functions whose names disagree with their signatures or bodies."""

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("__") or node.returns is None:
                continue
            problem = FunctionNames._problem(node)
            if problem:
                yield node.lineno, f"{node.name} {problem}"

    @staticmethod
    def _problem(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
        """Returns the naming problem, if any."""

        name = node.name.removeprefix("_")
        result = Rule.type_name(node.returns)
        if name.startswith(PREDICATE_PREFIXES):
            if result not in ("bool", "TypeGuard", "TypeIs"):
                return "should return a boolean"
            return ""

        if name.startswith("get_") and result == "None":
            return "should return a value"
        if name.startswith("iter_") and result not in FunctionNames._ITERATORS:
            return "should return an iterator"
        if result in FunctionNames._ITERATORS and not name.startswith("iter_"):
            if not any(
                Rule.type_name(d) in ("contextmanager", "asynccontextmanager")
                for d in node.decorator_list
            ):
                return "should start with iter_ or _iter_"

        if node.decorator_list:
            return ""
        body = node.body[1:] if ast.get_docstring(node) is not None else node.body
        if len(body) != 1:
            return ""
        statement = body[0]
        if (
            isinstance(statement, ast.Return)
            and result != "bool"
            and not name.startswith("get_")
            and FunctionNames._is_private_field(statement.value)
        ):
            return "should start with get_ or _get_"
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            if (
                not name.startswith(("set_", "update_"))
                and FunctionNames._is_private_field(statement.targets[0])
                and isinstance(statement.value, ast.Name)
                and any(
                    arg.arg == statement.value.id
                    for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)
                )
            ):
                return "should start with set_ or _set_"
        return ""

    @staticmethod
    def _is_private_field(expr: ast.expr | None) -> bool:
        """Returns True for a reference to a private instance variable."""

        return (
            isinstance(expr, ast.Attribute)
            and isinstance(expr.value, ast.Name)
            and expr.value.id == "self"
            and expr.attr.startswith("_")
            and not expr.attr.startswith("__")
        )


class LookupBeforeReturn(Rule):
    """Checks for lookups immediately before an early return that doesn't need them."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports lookups that could follow the early return."""

        for scope in Rule.scopes(tree):
            if not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for assignment, guard in pairwise(scope.body):
                if not isinstance(assignment, ast.Assign) or len(assignment.targets) != 1:
                    continue
                if not isinstance(guard, ast.If) or guard.orelse:
                    continue
                if not isinstance(guard.body[-1], ast.Return):
                    continue
                if not isinstance(assignment.value, ast.Call):
                    continue
                target = assignment.targets[0]
                targets = target.elts if isinstance(target, ast.Tuple) else [target]
                names = {t.id for t in targets if isinstance(t, ast.Name)}
                if len(names) != len(targets) or "_" in names:
                    continue
                if any(isinstance(n, ast.Name) and n.id in names for n in ast.walk(guard)):
                    continue
                # Moving a lookup past a command could change the result.
                if not LookupBeforeReturn._only_lookups(assignment.value, guard.test):
                    continue
                name = ast.unparse(assignment.value.func)
                msg = f"consider moving {name}() below the if on line {guard.lineno}"
                yield assignment.lineno, msg

    @staticmethod
    def _only_lookups(*expressions: ast.expr) -> bool:
        """Returns True if all calls look like getters, searches or predicates."""

        for expression in expressions:
            for node in ast.walk(expression):
                if isinstance(node, (ast.NamedExpr, ast.Await)):
                    return False
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
                    return False
                owner = func.value.id
                if not owner.startswith("AX") and owner not in ("Atspi", "self"):
                    return False
                if not Rule.is_lookup(func.attr):
                    return False
        return True


class UnusedReturnValue(Rule):
    """Checks for discarded lookups and collections."""

    @staticmethod
    def check(tree: ast.Module) -> Iterator[tuple[int, str]]:
        """Reports standalone calls to local helpers and AX lookups."""

        results: dict[tuple[str, str], str] = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                results["", node.name] = Rule.type_name(node.returns)
            elif isinstance(node, ast.ClassDef):
                for member in node.body:
                    if isinstance(member, ast.FunctionDef):
                        results[node.name, member.name] = Rule.type_name(member.returns)

        for statement in tree.body:
            owner = statement.name if isinstance(statement, ast.ClassDef) else ""
            for expr in ast.walk(statement):
                if not isinstance(expr, ast.Expr) or not isinstance(expr.value, ast.Call):
                    continue
                func = expr.value.func
                if isinstance(func, ast.Name):
                    receiver, name = "", func.id
                elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
                    receiver, name = func.value.id, func.attr
                    if receiver in ("self", "cls"):
                        receiver = owner
                else:
                    continue

                result = results.get((receiver, name))
                if result == "None" or (result is None and not receiver.startswith("AX")):
                    continue
                if (
                    result in ("list", "tuple", "dict", "set", "frozenset")
                    or Rule.is_lookup(name)
                    or name.removeprefix("_").startswith("iter_")
                ):
                    yield expr.lineno, f"use the result of {ast.unparse(func)}()"


class Checker:
    """Runs every rule over the files it is given."""

    @staticmethod
    def rules() -> dict[str, type[Rule]]:
        """Returns all the rules to be checked."""

        return {
            "boolean-arguments": BooleanArguments,
            "keyword-only-parameters": KeywordOnlyParameters,
            "dynamic-attributes": DynamicAttributes,
            "function-imports": FunctionImports,
            "function-names": FunctionNames,
            "gsettings-keys": GSettingsKeys,
            "imports-outside-top-level": ImportsOutsideTopLevel,
            "lookup-before-return": LookupBeforeReturn,
            "private-fields": PrivateFields,
            "print-message-arguments": PrintMessageArguments,
            "print-tokens-items": PrintTokensItems,
            "subprocess-calls": SubprocessCalls,
            "type-annotations": TypeAnnotations,
            "type-checking-imports": TypeCheckingImports,
            "unused-return-value": UnusedReturnValue,
        }

    @staticmethod
    def check_file(path: str) -> list[Problem]:
        """Returns the list of Problems found in this file."""

        with open(path, encoding="utf-8") as handle:
            source = handle.read()
        lines = source.splitlines()
        tree = ast.parse(source)
        found = set()
        for name, rule in Checker.rules().items():
            if path.endswith((".py.in", ".pyi")) and rule not in (
                FunctionImports,
                ImportsOutsideTopLevel,
                TypeCheckingImports,
                TypeAnnotations,
                FunctionNames,
                KeywordOnlyParameters,
                DynamicAttributes,
                PrivateFields,
                BooleanArguments,
                SubprocessCalls,
            ):
                continue
            for line, description in rule(path).check(tree):
                if rule.ALLOWS_EXCEPTIONS and Checker._is_allowed(lines, line, name):
                    continue
                found.add(Problem(line, name, description))
        return sorted(found)

    @staticmethod
    def _is_allowed(lines: list[str], line: int, rule: str) -> bool:
        """Checks for an inline exception or a standalone comment on the preceding line."""

        allowed = f"orca-rules: {rule}"
        if allowed in lines[line - 1]:
            return True
        previous = lines[line - 2].lstrip() if line > 1 else ""
        return previous.startswith("#") and allowed in previous

    @staticmethod
    def check_files(paths: list[str]) -> int:
        """Prints the Problems found in each file. Returns the total number of violations."""

        problems = 0
        for path in paths:
            for problem in Checker.check_file(path):
                print(f"{path}:{problem}")  # noqa: T201
                problems += 1
        return problems


def main() -> int:
    """Checks the named files or all Python sources and templates in src/orca."""

    paths = sys.argv[1:] or sorted(
        str(path)
        for path in pathlib.Path("src/orca").rglob("*.py*")
        if path.name.endswith((".py", ".py.in", ".pyi"))
    )
    return 1 if Checker.check_files(paths) else 0


if __name__ == "__main__":
    sys.exit(main())
