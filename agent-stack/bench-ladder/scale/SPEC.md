# Mini-SQL engine — specification

Implement a class `Database` in `engine.py` with one public method:

    db.execute(sql: str)

- For `SELECT`, it returns a **list of rows**, where each row is a **dict** mapping output
  column name -> value, in result order.
- For `CREATE TABLE`, `INSERT`, `DELETE`, `UPDATE`, it returns `None`.
- On any error (parse error, unknown table/column, duplicate table, arity mismatch), raise
  `ValueError`.

Tables are in-memory, columns are untyped (store any value). Keywords are case-insensitive;
identifiers (table/column names) are case-sensitive.

## Statements

**CREATE TABLE** `CREATE TABLE name (col1, col2, ...)` — creates an empty table. Error if the
table already exists.

**INSERT**
- `INSERT INTO name VALUES (v1, v2, ...)` — values positional, must match the table's column count.
- `INSERT INTO name (colA, colB) VALUES (v1, v2)` — named columns (any order); unlisted columns
  default to `NULL`. Error if a listed column doesn't exist, or value count != column count.
- Literals: integers (`42`), floats (`3.5`), single-quoted strings (`'hi'`, with `''` as an escaped
  quote), `NULL`, `TRUE`/`FALSE`.

**SELECT** `SELECT [DISTINCT] <items> FROM name [WHERE <cond>] [GROUP BY c1,...] [ORDER BY col [ASC|DESC]] [LIMIT n]`
- Items: `*` (all columns), a comma list of column names, or aggregate calls.
- Output dict keys: column name for plain columns; for aggregates, the literal call text,
  e.g. `COUNT(*)`, `SUM(age)`.
- `DISTINCT` removes duplicate result rows (applied before ORDER BY / LIMIT).
- Rows preserve insertion order unless `ORDER BY` is given.

**WHERE** — boolean expression over: comparisons `=`, `!=` (also `<>`), `<`, `>`, `<=`, `>=`
between a column and a literal (or two literals); combined with `AND`, `OR`, and parentheses.
`AND` binds tighter than `OR`. Any comparison involving `NULL` is false.

**ORDER BY** `ORDER BY col [ASC|DESC]` (default ASC). `LIMIT n` keeps the first n rows (after ORDER BY).

**Aggregates** `COUNT(*)`, `COUNT(col)`, `SUM(col)`, `AVG(col)`, `MIN(col)`, `MAX(col)`.
- `COUNT(*)` counts rows; `COUNT(col)` counts non-NULL values. `SUM/AVG/MIN/MAX` ignore NULLs;
  over an empty set they return `NULL` (except COUNT -> 0).
- With `GROUP BY c1, c2`, aggregates are computed per group; selected non-aggregate columns must
  appear in GROUP BY, and each output row carries the group key + the aggregates. Group output
  order follows first appearance (before any ORDER BY).

**DELETE** `DELETE FROM name [WHERE <cond>]` — removes matching rows (all rows if no WHERE).

**UPDATE** `UPDATE name SET col1 = v1 [, col2 = v2 ...] [WHERE <cond>]` — assigns literals to
columns in matching rows (all rows if no WHERE). Error if an assigned column doesn't exist.

## Checking your work
A complete test suite `tests.py` is provided. Run `python tests.py engine.py` — it prints
`PASSED/TOTAL` and the names of any failing cases. Iterate on `engine.py` until it prints `41/41`.
