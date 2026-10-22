# Mini SQL database — build plan (frontier-architected, Flint-implemented)

Goal: a working in-memory SQL engine, built **module by module** in Pendant with Flint, each module
implemented + unit-tested to green before the next. Final `Database.execute(sql)` is graded by the
hidden 41-test suite at `agent-stack/bench-ladder/scale/hidden_tests.py`.

**Features:** `CREATE TABLE`, `INSERT` (positional + named, NULL defaults), `SELECT` (`*`/columns,
`WHERE` with comparisons + `AND`/`OR`/`NOT`/parens, `ORDER BY`, `LIMIT`, `DISTINCT`, aggregates
`COUNT/SUM/AVG/MIN/MAX`, `GROUP BY`), `DELETE`, `UPDATE`. Keywords case-insensitive; identifiers
case-sensitive. Any error → raise `ValueError`.

All files live in `agent-stack/sqldb/`.

## Build order (each a separate Pendant task)

| # | Module | Depends on | Public contract |
|---|---|---|---|
| 1 | `lexer.py` | — | `tokenize(sql) -> list[Token]` |
| 2 | `nodes.py` | — | AST dataclasses (data only, no logic) |
| 3 | `parser.py` | lexer, nodes | `parse(sql) -> Statement` |
| 4 | `storage.py` | — | `Storage`, `Table` |
| 5 | `executor.py` | nodes, storage | `execute(stmt, storage) -> list[dict] or None` |
| 6 | `database.py` | parser, executor, storage | `Database.execute(sql) -> list[dict] or None` (integration) |

Build 1→6 in order (a module may import the ones above it). After #6, grade with the hidden suite.

## Shared contracts (fixed — every module must match these exactly)

### Token (lexer output)
`Token` = dataclass with `kind: str` and `value`. `tokenize(sql)` returns a list ending in one `EOF` token.
- `KEYWORD` — value = the keyword **upper-cased** (`SELECT`, `FROM`, `WHERE`, `AND`, `OR`, `NOT`, `NULL`, `TRUE`, `FALSE`, `CREATE`, `TABLE`, `INSERT`, `INTO`, `VALUES`, `DELETE`, `UPDATE`, `SET`, `ORDER`, `BY`, `GROUP`, `LIMIT`, `DISTINCT`, `ASC`, `DESC`, `FROM`, `AS`, aggregate names `COUNT/SUM/AVG/MIN/MAX`).
- `IDENT` — identifier, value = original case.
- `NUMBER` — value = `int` or `float`.
- `STRING` — value = unquoted string; `''` inside becomes a single `'`.
- `OP` — value one of `= != <> < <= > >= + - * /` (note: `*` is `STAR` only when it's the select-all / COUNT(*) star; as multiply it's `OP '*'` — keep it simple: emit `STAR` for `*`, let the parser decide).
- `COMMA` `(` `)` → `COMMA`, `LPAREN`, `RPAREN` (value = the char).
- `STAR` — value = `'*'`.
- `EOF` — end marker.

### AST nodes (`nodes.py`) — dataclasses, no methods
- `CreateTable(name: str, columns: list[str])`
- `Insert(table: str, columns: list[str] | None, values: list["Expr"])`  (columns None = positional)
- `Select(items: list, table: str, where, group_by: list[str], order_by, limit, distinct: bool)`
  - `items`: list where each is `Star()`, `ColumnRef(name)`, or `Aggregate(func: str, arg: str | None, star: bool, text: str)` (`text` = the literal call text used as the output column key, e.g. `"COUNT(*)"`).
  - `order_by`: `None` or `OrderBy(column: str, desc: bool)`
  - `limit`: `None` or `int`
- `Delete(table: str, where)`
- `Update(table: str, assignments: list[tuple[str, "Expr"]], where)`
- Expr types (for WHERE and INSERT/UPDATE values): `Literal(value)`, `ColumnRef(name)`, `BinaryOp(op: str, left, right)` (op in `= != <> < <= > >= AND OR`), `Not(operand)`.

### Storage (`storage.py`)
- `class Table: columns: list[str]; rows: list[dict]; insert(self, row: dict) -> None`
- `class Storage:`
  - `create_table(self, name, columns)` — `ValueError` if table exists
  - `get_table(self, name) -> Table` — `ValueError` if missing
  - `drop_table(self, name)` (optional)

### Executor (`executor.py`)
- `execute(stmt, storage) -> list[dict] | None` — `SELECT` returns a list of row dicts (output-column → value, result order); everything else returns `None`. Raise `ValueError` on unknown table/column, arity mismatch, etc.
- Internal helper `eval_expr(expr, row) -> value` for WHERE/values.

### Database (`database.py`)
- `class Database: def execute(self, sql: str) -> list[dict] | None` — `parse(sql)` then `execute(stmt, self._storage)`. This is the public API the hidden grader uses.

## Testing
- Each module ships its own `test_<module>.py` (pytest), run with `uv run python -m pytest`.
- Final grade (after `database.py`): `uv run python agent-stack/bench-ladder/scale/hidden_tests.py agent-stack/sqldb/database.py` → prints `N/41`.

## Pendant settings for each task
`thinkingLevel: minimal`, `FLINT_CTX=65536`, one module per fresh chat, bounded prompt that says
"write tests, run `uv run python -m pytest`, fix to green, stop."

---

## Workflow template (reusable for any local large-codebase build)

**Division of labour — frontier plans + verifies, local develops.** Keep frontier (paid) tokens
minimal; push all the token-heavy generation to the local model on the 8 GB box.

1. **Frontier (Claude) — plan + tests, once.** Produce: module breakdown, exact interfaces/contracts,
   build order, and the **objective test suite / hidden grader**. Token-light (design, not generation).
2. **Local model — develop.** One module per bounded Pendant task: implement + unit-test to green.
   **Pick the model by how complete the spec is:**
   - Complete spec (no design decisions left) → the **fastest** model (Spark ~57 t/s, Bonsai-9B ~85 t/s).
   - Design judgement still needed → **Flint** (quality, ~20–26 t/s).
   Settings: `thinkingLevel` minimal/off, `FLINT_CTX` 32–64k, prompt ends "write tests, iterate to green, stop".
3. **Frontier — verify.** Run the objective grader → a number. Pass = done; fail = a one-line fix hint.
   Token-light (read pass/fail, not the whole codebase). *The more objective the test, the cheaper this is.*

## Token accounting (report after every build)

**Metric: frontier tokens saved = (local tokens generated) − (frontier tokens spent on plan + verify).**
- *local generated* ≈ Σ(Pendant `Done · Xm Ys` time × `N tok/s`), or Σ of the server log's `eval … / N tokens`.
- *frontier spent* = plan + module prompts + verification reads.

**This build (mini SQL engine, 691 LOC, 41/41 hidden tests):**

| | tokens |
|---|---|
| Local generated (6 modules) | **~61K** (est. from reported times × ~22 t/s) |
| Frontier spent (plan + verify) | **~7K** |
| **Frontier tokens saved** | **~54K — ~88% offloaded to local** |

Standard report line to close each build:
> **Token split:** local generated ~XK · frontier spent ~YK · **saved ~ZK (W% offloaded).**

**Optimization target:** push offload toward **95%+** by (a) spec completeness → a *faster* local model
can do it, and (b) front-loading objective tests → frontier verify cost → near-zero (just a pass/fail read).
