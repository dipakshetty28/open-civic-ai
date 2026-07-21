from __future__ import annotations

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    normalized_sql: str | None = None
    referenced_relations: tuple[str, ...] = ()
    reasons: tuple[str, ...] = field(default_factory=tuple)


FORBIDDEN = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Command,
    exp.Copy,
    exp.Merge,
    exp.Transaction,
)


def validate_read_only_sql(
    sql: str,
    *,
    allowed_relations: set[str],
    max_rows: int = 1000,
) -> ValidationResult:
    reasons: list[str] = []
    if "--" in sql or "/*" in sql:
        reasons.append("SQL comments are not allowed")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError as exc:
        return ValidationResult(False, reasons=(f"Parse error: {exc}",))
    if len(statements) != 1:
        reasons.append("Exactly one SQL statement is allowed")
        return ValidationResult(False, reasons=tuple(reasons))
    statement = statements[0]
    if statement is None:
        return ValidationResult(False, reasons=("SQL statement is empty",))
    if not isinstance(statement, (exp.Select, exp.Union, exp.Subquery)):
        reasons.append("Only SELECT queries are allowed")
    if any(statement.find(node_type) is not None for node_type in FORBIDDEN):
        reasons.append("DDL, DML, and administrative commands are forbidden")
    relations = sorted({table.name for table in statement.find_all(exp.Table)})
    unauthorized = [name for name in relations if name not in allowed_relations]
    if unauthorized:
        reasons.append("Unauthorized relations: " + ", ".join(unauthorized))
    joins = list(statement.find_all(exp.Join))
    if len(joins) > 5:
        reasons.append("Too many joins")
    dangerous_functions = {"pg_read_file", "pg_ls_dir", "dblink", "lo_import", "lo_export"}
    functions = {
        func.sql_name().lower()  # type: ignore[no-untyped-call]
        for func in statement.find_all(exp.Func)
        if func.sql_name()  # type: ignore[no-untyped-call]
    }
    found = sorted(functions & dangerous_functions)
    if found:
        reasons.append("Unsafe functions: " + ", ".join(found))
    if reasons or not hasattr(statement, "limit"):
        return ValidationResult(
            False, referenced_relations=tuple(relations), reasons=tuple(reasons)
        )
    limit = statement.args.get("limit")
    if limit is None:
        if isinstance(statement, exp.Subquery):
            statement = exp.select("*").from_(statement.subquery()).limit(max_rows)
        else:
            statement = statement.copy()
            statement.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
    else:
        limit_expr = limit.expression
        if limit_expr is None:
            return ValidationResult(
                False, referenced_relations=tuple(relations), reasons=("LIMIT is empty",)
            )
        try:
            value = int(limit_expr.name)
        except (AttributeError, TypeError, ValueError):
            reasons.append("LIMIT must be a literal integer")
        else:
            if value > max_rows:
                statement.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
    if reasons:
        return ValidationResult(
            False, referenced_relations=tuple(relations), reasons=tuple(reasons)
        )
    return ValidationResult(
        True,
        normalized_sql=statement.sql(dialect="postgres", pretty=False),
        referenced_relations=tuple(relations),
    )
