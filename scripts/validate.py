"""End-to-end native MySQL validation in disposable, uniquely named schemas."""

import argparse
import gzip
import hashlib
import json
import secrets
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pymysql

from .db import (
    Config,
    apply_sql,
    connection,
    dump_schema,
    execute,
    identifier,
    place_order,
    query,
    scalar,
)

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
EVENT_QUERY = """SELECT event_id,order_id,occurred_at FROM ops_events
WHERE event_type='FAILED' AND occurred_at >= '2025-02-01'
AND occurred_at < '2025-02-02' ORDER BY event_id"""


def serializable(obj):
    return str(obj)


def write_json(path, data):
    Path(path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False, default=serializable) + "\n",
        encoding="utf-8",
    )


def digest(rows):
    serialized = json.dumps(
        rows, ensure_ascii=False, default=serializable, separators=(",", ":")
    ).encode()
    return hashlib.sha256(serialized).hexdigest()


def expect_error(function, codes):
    try:
        function()
    except pymysql.MySQLError as exc:
        assert exc.args[0] in codes, f"Unexpected MySQL code: {exc.args[0]}"
        return exc.args[0]
    raise AssertionError("Expected MySQL error was not raised")


def events_seed(conn, size=50000):
    start = datetime(2025, 1, 1)
    order_ids = [r[0] for r in query(conn, "SELECT order_id FROM sales_orders ORDER BY order_id")]
    with conn.cursor() as cur:
        for first in range(0, size, 1000):
            rows = [
                (
                    order_ids[i % len(order_ids)],
                    "FAILED" if i % 97 == 0 else ["CREATED", "PAID", "SHIPPED", "DELIVERED"][i % 4],
                    start + timedelta(minutes=i * 2),
                    "synthetic",
                )
                for i in range(first, min(first + 1000, size))
            ]
            cur.executemany(
                "INSERT INTO ops_events(order_id,event_type,occurred_at,source) "
                "VALUES(%s,%s,%s,%s)",
                rows,
            )
    return size


def snapshot(conn):
    tables = [
        r[0]
        for r in query(
            conn,
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema=DATABASE() AND table_type='BASE TABLE' "
            "ORDER BY table_name",
        )
    ]
    result = {}
    for table in tables:
        columns = [
            r[0]
            for r in query(
                conn,
                "SELECT column_name FROM information_schema.key_column_usage "
                "WHERE table_schema=DATABASE() AND table_name=%s "
                "AND constraint_name='PRIMARY' ORDER BY ordinal_position",
                (table,),
            )
        ]
        assert columns
        ordering = ",".join(identifier(c) for c in columns)
        records = query(conn, "SELECT * FROM " + identifier(table) + " ORDER BY " + ordering)
        result[table] = {"count": len(records), "sha256": digest(records)}
    objects = {
        "views": query(
            conn,
            "SELECT table_name FROM information_schema.views WHERE table_schema=DATABASE() ORDER BY table_name",
        ),
        "procedures": query(
            conn,
            "SELECT routine_name FROM information_schema.routines WHERE routine_schema=DATABASE() ORDER BY routine_name",
        ),
        "triggers": query(
            conn,
            "SELECT trigger_name FROM information_schema.triggers WHERE trigger_schema=DATABASE() ORDER BY trigger_name",
        ),
        "indexes": query(
            conn,
            "SELECT table_name,index_name,seq_in_index,column_name "
            "FROM information_schema.statistics WHERE table_schema=DATABASE() "
            "ORDER BY table_name,index_name,seq_in_index",
        ),
        "constraints": query(
            conn,
            "SELECT table_name,constraint_name,constraint_type FROM "
            "information_schema.table_constraints WHERE table_schema=DATABASE() "
            "ORDER BY table_name,constraint_name",
        ),
    }
    return {"tables": result, "objects": objects}


def explain(conn, sql):
    description = query(conn, "EXPLAIN " + sql)
    with conn.cursor() as cursor:
        cursor.execute("EXPLAIN " + sql)
        columns = [c[0] for c in cursor.description]
        plan = [dict(zip(columns, row)) for row in description]
    tree = "\n".join(str(row[0]) for row in query(conn, "EXPLAIN ANALYZE " + sql))
    return {"explain": plan, "explain_analyze": tree}


def concurrency(config, schema):
    # Two simultaneous orders of four against a stock of five; only one can succeed.
    barrier = threading.Barrier(2, timeout=10)

    def worker(idx):
        with connection(config, schema) as conn:
            execute(conn, "SET SESSION innodb_lock_wait_timeout=10")
            barrier.wait()
            try:
                return {
                    "request": idx,
                    "result": "confirmed",
                    "order_id": place_order(conn, 1, "CONCURRENT", 4, f"race-{idx}"),
                }
            except pymysql.MySQLError as exc:
                assert exc.args[0] == 1644 and "insufficient stock" in str(exc)
                return {"request": idx, "result": "insufficient_stock", "mysql_code": exc.args[0]}

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(worker, range(2)))
    return results


def replay_concurrency(config, schema):
    barrier = threading.Barrier(2, timeout=10)

    def worker(_idx):
        with connection(config, schema) as conn:
            execute(conn, "SET SESSION innodb_lock_wait_timeout=10")
            barrier.wait()
            return place_order(conn, 1, "FILTER-A", 2, "parallel-replay")

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(worker, range(2)))
    return results


def isolation(config, schema):
    results = {}
    for mode in ("READ COMMITTED", "REPEATABLE READ"):
        with connection(config, schema) as reader, connection(config, schema) as writer:
            execute(reader, "SET SESSION TRANSACTION ISOLATION LEVEL " + mode)
            execute(reader, "START TRANSACTION")
            before = scalar(reader, "SELECT quantity FROM inventory WHERE product_id=5")
            execute(writer, "UPDATE inventory SET quantity=quantity+1 WHERE product_id=5")
            during = scalar(reader, "SELECT quantity FROM inventory WHERE product_id=5")
            execute(reader, "COMMIT")
            after = scalar(reader, "SELECT quantity FROM inventory WHERE product_id=5")
            execute(writer, "UPDATE inventory SET quantity=quantity-1 WHERE product_id=5")
            results[mode] = {"before": before, "same_transaction": during, "after_commit": after}
    return results


def access_control(admin, config, schema, token):
    username = "parts_read_" + token
    role = "parts_role_" + token
    # Identifiers derive from UUID, not user data. Account host is local to the
    # disposable server; generated password not returned or written.
    user_spec = "'" + username + "'@'%'"
    role_spec = "'" + role + "'@'%'"
    password = secrets.token_urlsafe(36)
    try:
        execute(admin, "CREATE ROLE " + role_spec)
        execute(admin, "CREATE USER %s@%s IDENTIFIED BY %s", (username, "%", password))
        execute(admin, "GRANT SELECT ON " + identifier(schema) + ".v_ops_summary TO " + role_spec)
        execute(admin, "GRANT " + role_spec + " TO " + user_spec)
        execute(admin, "SET DEFAULT ROLE " + role_spec + " TO " + user_spec)
        with connection(config, None, user=username, password=password) as reader:
            count = scalar(
                reader, "SELECT SUM(event_count) FROM " + identifier(schema) + ".v_ops_summary"
            )
            assert count > 0
            base_denied = expect_error(
                lambda: query(reader, "SELECT * FROM " + identifier(schema) + ".customers"), {1142}
            )
            write_denied = expect_error(
                lambda: execute(
                    reader, "UPDATE " + identifier(schema) + ".inventory SET quantity=0"
                ),
                {1142},
            )
            assert role in scalar(reader, "SELECT CURRENT_ROLE()")
        execute(admin, "REVOKE " + role_spec + " FROM " + user_spec)
        with connection(config, None, user=username, password=password) as reader:
            revoked = expect_error(
                lambda: query(reader, "SELECT * FROM " + identifier(schema) + ".v_ops_summary"),
                {1142},
            )
        return {
            "allowed_aggregate_count": count,
            "base_select_denied": base_denied,
            "write_denied": write_denied,
            "role_revoked": revoked,
        }
    finally:
        execute(admin, "DROP USER IF EXISTS " + user_spec)
        execute(admin, "DROP ROLE IF EXISTS " + role_spec)


def run(config, out, size=50000):
    if not 10000 <= size <= 500000:
        raise ValueError("events must be between 10000 and 500000")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    token = uuid4().hex[:12]
    schema, restored = "partsops_" + token, "partsrestore_" + token
    report = {
        "run_at_utc": datetime.now(UTC).isoformat(),
        "dataset": "synthetic",
        "checks": [],
    }

    def check(name, condition, details=None):
        report["checks"].append({"name": name, "passed": bool(condition), "details": details})
        if not condition:
            raise AssertionError(name)

    with connection(config) as admin:
        created = []
        try:
            version = scalar(admin, "SELECT VERSION()")
            comment = scalar(admin, "SELECT @@version_comment")
            report["server"] = {
                "version": version,
                "distribution": comment,
                "default_isolation": scalar(admin, "SELECT @@transaction_isolation"),
                "engine": scalar(admin, "SELECT @@default_storage_engine"),
            }
            check(
                "native_mysql_8",
                version.startswith("8.") and "MariaDB" not in version,
                report["server"],
            )
            execute(
                admin,
                "CREATE DATABASE "
                + identifier(schema)
                + " CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci",
            )
            created.append(schema)
            execute(
                admin,
                "CREATE DATABASE "
                + identifier(restored)
                + " CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci",
            )
            created.append(restored)
            for file in ("01_schema.sql", "02_programmability.sql", "03_seed.sql"):
                apply_sql(config, schema, SQL / file)
            with connection(config, schema) as conn:
                check(
                    "tables_created",
                    scalar(
                        conn,
                        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE'",
                    )
                    == 15,
                )
                check(
                    "all_tables_innodb",
                    scalar(
                        conn,
                        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE' AND engine='InnoDB'",
                    )
                    == 15,
                )
                check(
                    "customers_pf_pj",
                    query(
                        conn,
                        "SELECT customer_type,COUNT(*) FROM customers GROUP BY customer_type ORDER BY customer_type",
                    )
                    == (("PF", 2), ("PJ", 1)),
                )
                check(
                    "foreign_key_enforced",
                    expect_error(
                        lambda: execute(
                            conn,
                            "INSERT INTO vehicles(customer_id,vehicle_code,model_label) VALUES(999,'bad','bad')",
                        ),
                        {1452},
                    )
                    == 1452,
                )
                check(
                    "check_constraint_enforced",
                    expect_error(
                        lambda: execute(
                            conn,
                            "INSERT INTO customers(customer_code,customer_type,display_name,legal_name) VALUES('BAD','PJ','bad',NULL)",
                        ),
                        {3819},
                    )
                    == 3819,
                )
                totals = query(
                    conn,
                    "SELECT COUNT(*),SUM(order_total),SUM(net_paid) FROM v_order_finance WHERE status='CONFIRMED'",
                )[0]
                report["seed_finance"] = {
                    "confirmed_orders": totals[0],
                    "order_total": str(totals[1]),
                    "net_paid": str(totals[2]),
                }
                check(
                    "finance_no_join_multiplication",
                    tuple(map(str, totals)) == ("4", "540.00", "420.00"),
                    report["seed_finance"],
                )
                check(
                    "work_orders_service_total",
                    str(scalar(conn, "SELECT SUM(service_total) FROM v_work_order_cost"))
                    == "570.00",
                )
                check(
                    "initial_stock_and_audit",
                    scalar(conn, "SELECT quantity FROM inventory WHERE product_id=1") == 48
                    and scalar(conn, "SELECT COUNT(*) FROM stock_audit") == 4,
                )
                before = scalar(conn, "SELECT quantity FROM inventory WHERE product_id=1")
                id1 = place_order(conn, 1, "FILTER-A", 1, "replay-demo")
                id2 = place_order(conn, 1, "FILTER-A", 1, "replay-demo")
                check(
                    "procedure_idempotency",
                    id1 == id2
                    and scalar(conn, "SELECT quantity FROM inventory WHERE product_id=1")
                    == before - 1,
                )
                check(
                    "idempotency_conflict",
                    expect_error(lambda: place_order(conn, 1, "FILTER-A", 2, "replay-demo"), {1644})
                    == 1644,
                )
                check(
                    "insufficient_stock_rollback",
                    expect_error(
                        lambda: place_order(conn, 1, "FILTER-A", 1000, "reject-demo"), {1644}
                    )
                    == 1644
                    and scalar(
                        conn, "SELECT COUNT(*) FROM sales_orders WHERE request_key='reject-demo'"
                    )
                    == 0,
                )
                check(
                    "invalid_quantity_rejected",
                    expect_error(
                        lambda: place_order(conn, 1, "FILTER-A", 0, "invalid-demo"), {1644}
                    )
                    == 1644,
                )
                check(
                    "unknown_product_rollback",
                    expect_error(lambda: place_order(conn, 1, "NO-SKU", 1, "unknown-demo"), {1644})
                    == 1644,
                )
                execute(conn, "CALL sp_count_entity('products',@entity_count)")
                check("dynamic_sql_allowlist", scalar(conn, "SELECT @entity_count") == 5)
                check(
                    "dynamic_sql_rejects_unlisted_entity",
                    expect_error(
                        lambda: execute(conn, "CALL sp_count_entity('mysql.user',@entity_count)"),
                        {1644},
                    )
                    == 1644,
                )
                execute(conn, "START TRANSACTION")
                execute(conn, "INSERT INTO suppliers(name) VALUES ('CRUD Synthetic')")
                execute(
                    conn, "UPDATE suppliers SET name='CRUD Updated' WHERE name='CRUD Synthetic'"
                )
                check(
                    "dml_insert_update",
                    scalar(conn, "SELECT COUNT(*) FROM suppliers WHERE name='CRUD Updated'") == 1,
                )
                execute(conn, "DELETE FROM suppliers WHERE name='CRUD Updated'")
                check(
                    "dml_delete",
                    scalar(conn, "SELECT COUNT(*) FROM suppliers WHERE name='CRUD Updated'") == 0,
                )
                execute(conn, "ROLLBACK")
                original = scalar(conn, "SELECT quantity FROM inventory WHERE product_id=5")
                stock_audit = scalar(conn, "SELECT COUNT(*) FROM stock_audit")
                execute(conn, "START TRANSACTION")
                execute(conn, "UPDATE inventory SET quantity=quantity+1 WHERE product_id=5")
                execute(conn, "SAVEPOINT test_point")
                execute(conn, "UPDATE inventory SET quantity=quantity+2 WHERE product_id=5")
                execute(conn, "ROLLBACK TO SAVEPOINT test_point")
                check(
                    "savepoint_partial_rollback",
                    scalar(conn, "SELECT quantity FROM inventory WHERE product_id=5")
                    == original + 1,
                )
                execute(conn, "ROLLBACK")
                check(
                    "transaction_and_trigger_rollback",
                    scalar(conn, "SELECT quantity FROM inventory WHERE product_id=5") == original
                    and scalar(conn, "SELECT COUNT(*) FROM stock_audit") == stock_audit,
                )
                report["concurrency"] = concurrency(config, schema)
                check(
                    "concurrent_oversell_prevented",
                    sorted(r["result"] for r in report["concurrency"])
                    == ["confirmed", "insufficient_stock"]
                    and scalar(conn, "SELECT quantity FROM inventory WHERE product_id=4") == 1,
                    report["concurrency"],
                )
                before = scalar(conn, "SELECT quantity FROM inventory WHERE product_id=1")
                replay_ids = replay_concurrency(config, schema)
                check(
                    "concurrent_idempotency",
                    replay_ids[0] == replay_ids[1]
                    and scalar(conn, "SELECT quantity FROM inventory WHERE product_id=1")
                    == before - 2,
                    {"ids": replay_ids},
                )
                report["isolation"] = isolation(config, schema)
                rc, rr = (
                    report["isolation"]["READ COMMITTED"],
                    report["isolation"]["REPEATABLE READ"],
                )
                check(
                    "read_committed_observed",
                    rc["same_transaction"] == rc["before"] + 1
                    and rc["after_commit"] == rc["same_transaction"],
                    rc,
                )
                check(
                    "repeatable_read_observed",
                    rr["same_transaction"] == rr["before"]
                    and rr["after_commit"] == rr["before"] + 1,
                    rr,
                )

                events_seed(conn, size)
                check("event_load_count", scalar(conn, "SELECT COUNT(*) FROM ops_events") == size)
                execute(conn, "ANALYZE TABLE ops_events")
                result_before = query(conn, EVENT_QUERY)
                plan_before = explain(conn, EVENT_QUERY)
                apply_sql(config, schema, SQL / "05_index.sql")
                execute(conn, "ANALYZE TABLE ops_events")
                result_after = query(conn, EVENT_QUERY)
                plan_after = explain(conn, EVENT_QUERY)
                report["performance"] = {
                    "event_count": size,
                    "result_count": len(result_before),
                    "result_hash": digest(result_before),
                    "baseline": plan_before,
                    "indexed": plan_after,
                }
                check(
                    "index_identical_results",
                    result_before == result_after and len(result_before) > 0,
                )
                check(
                    "index_chosen_by_optimizer",
                    any(row["key"] == "idx_event_type_time" for row in plan_after["explain"])
                    and all(row["key"] != "idx_event_type_time" for row in plan_before["explain"]),
                )
                write_json(out / "query-plans.json", report["performance"])
                report["permissions"] = access_control(admin, config, schema, token)
                check(
                    "least_privilege_and_revocation",
                    report["permissions"]["allowed_aggregate_count"] == size,
                    report["permissions"],
                )
                # Execute the 12 standalone analytical SQL statements; file has no delimiters.
                results = []
                for sql in (SQL / "04_queries.sql").read_text().split(";"):
                    if any(
                        line.strip() and not line.lstrip().startswith("--")
                        for line in sql.splitlines()
                    ):
                        result = query(conn, sql)
                        results.append(
                            {"query": len(results) + 1, "rows": len(result), "result": result}
                        )
                check("analytical_queries_executed", len(results) == 12)
                write_json(out / "query-results.json", results)
                for manual_file in ("06_transactions.sql", "08_crud.sql"):
                    apply_sql(config, schema, SQL / manual_file)
                check(
                    "manual_example_scripts",
                    True,
                    {"scripts": ["06_transactions.sql", "08_crud.sql"]},
                )
                snap = snapshot(conn)

            with tempfile.TemporaryDirectory(prefix="partsops-backup-") as temp:
                dumpfile = Path(temp, "backup.sql")
                start = time.monotonic()
                dump_schema(config, schema, dumpfile)
                backup_elapsed = time.monotonic() - start
                content = dumpfile.read_bytes()
                start = time.monotonic()
                apply_sql(config, restored, dumpfile)
                restore_elapsed = time.monotonic() - start
                with connection(config, restored) as recovery:
                    recovered = snapshot(recovery)
                    check("backup_all_tables_exact", recovered["tables"] == snap["tables"])
                    check("backup_schema_objects", recovered["objects"] == snap["objects"])
                    # Restored view and routine must execute against the restored database.
                    check(
                        "restored_view_operational",
                        scalar(recovery, "SELECT SUM(event_count) FROM v_ops_summary") == size,
                    )
                    execute(recovery, "CALL sp_count_entity('products',@entity_count)")
                    check("restored_dynamic_sql", scalar(recovery, "SELECT @entity_count") == 5)
                    qty = scalar(recovery, "SELECT quantity FROM inventory WHERE product_id=5")
                    audits = scalar(recovery, "SELECT COUNT(*) FROM stock_audit")
                    place_order(recovery, 1, "ROLLBACK", 1, "recovered-order")
                    check(
                        "restored_procedure_and_trigger",
                        scalar(recovery, "SELECT quantity FROM inventory WHERE product_id=5")
                        == qty - 1
                        and scalar(recovery, "SELECT COUNT(*) FROM stock_audit") == audits + 1,
                    )
                with connection(config, schema) as source:
                    check(
                        "restore_does_not_modify_source",
                        scalar(
                            source,
                            "SELECT COUNT(*) FROM sales_orders WHERE request_key='recovered-order'",
                        )
                        == 0
                        and snapshot(source) == snap,
                    )
                report["backup"] = {
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "bytes": len(content),
                    "backup_seconds": round(backup_elapsed, 4),
                    "restore_seconds": round(restore_elapsed, 4),
                    "tables": snap["tables"],
                    "schema_objects": snap["objects"],
                }
                with (out / "native-backup.sql.gz").open("wb") as target:
                    target.write(gzip.compress(content, mtime=0))
                write_json(
                    out / "restore-reconciliation.json",
                    {"original": snap, "restored": recovered, "exact": snap == recovered},
                )
        finally:
            # Generated unique names — no preexisting database is ever dropped.
            for temporary_schema in reversed(created):
                execute(admin, "DROP DATABASE IF EXISTS " + identifier(temporary_schema))
            report["summary"] = {
                "passed": sum(row["passed"] for row in report["checks"]),
                "total": len(report["checks"]),
            }
            write_json(out / "native-validation.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="output")
    parser.add_argument("--events", type=int, default=50000)
    args = parser.parse_args()
    report = run(Config.from_env(), args.output, args.events)
    print(
        json.dumps(
            {
                "server": report["server"],
                "summary": report["summary"],
                "output": str(Path(args.output).resolve()),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
