"""Staged grader: run only the CUMULATIVE test batches for stage N.
Usage: python staged_tests.py <engine.py> <stage 1..7>   (exit 0 iff all stage tests pass)"""
import sys, os, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hidden_tests as ht  # provides load() and tests(Database)

BATCHES = [
    # stage 1: CREATE / INSERT / SELECT basics + literals
    ["create_and_select_empty", "insert_and_select_star", "insert_named_columns",
     "insert_partial_columns_null", "select_specific_columns", "float_and_string_literals",
     "string_with_escaped_quote", "multiple_rows_preserve_insert_order"],
    # stage 2: WHERE comparisons
    ["where_equals", "where_not_equals", "where_less_greater", "where_le_ge", "where_string_eq"],
    # stage 3: WHERE boolean logic (AND/OR/precedence/parens)
    ["where_and", "where_or", "where_and_or_precedence", "where_parens_override"],
    # stage 4: ORDER BY / LIMIT
    ["order_by_asc", "order_by_desc", "order_by_string", "limit", "where_order_limit_combo"],
    # stage 5: aggregates + GROUP BY
    ["count_star", "count_column_ignores_null", "sum_avg", "min_max", "aggregate_with_where",
     "group_by_count", "group_by_sum", "group_by_order"],
    # stage 6: error handling
    ["error_unknown_table", "error_unknown_column", "error_duplicate_table",
     "error_value_count_mismatch", "error_parse"],
    # stage 7: DELETE / UPDATE / DISTINCT
    ["delete_with_where", "delete_all", "update_with_where", "update_multi_assign",
     "select_distinct", "select_distinct_numbers"],
]

def main():
    engine_path, stage = sys.argv[1], int(sys.argv[2])
    try:
        Database = ht.load(engine_path)
    except Exception as e:
        print(f"stage {stage}: engine failed to load -> {e}")
        sys.exit(1)
    T = dict(ht.tests(Database))
    names = [n for b in BATCHES[:stage] for n in b]
    passed, fails = [], []
    for n in names:
        try:
            ok = bool(T[n](Database))
        except Exception:
            ok = False
        (passed if ok else fails).append(n)
    print(f"stage {stage}: {len(passed)}/{len(names)}" + (f"  | failing: {', '.join(fails)}" if fails else "  [STAGE PASS]"))
    sys.exit(0 if not fails else 1)

if __name__ == "__main__":
    main()
