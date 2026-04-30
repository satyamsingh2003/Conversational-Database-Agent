from langchain_core.tools import tool
from langchain_core.tools.base import ToolException
from sqlalchemy import text, inspect
from app.db.conn import engine


# ── Helper: get column info for a table ─────────────────────────────────────
def _get_table_schema(table_name: str) -> dict:
    try:
        inspector = inspect(engine)
        columns = inspector.get_columns(table_name)
        return {
            col["name"]: {
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "default": col.get("default", None),
            }
            for col in columns
        }
    except Exception as e:
        return {}


def _validate_insert(table_name: str, provided_fields: list) -> str:
    schema = _get_table_schema(table_name)
    if not schema:
        return f"Table '{table_name}' does not exist or could not be read."

    required = [
        col for col, info in schema.items()
        if not info["nullable"]
        and info["default"] is None
        and col.lower() != "id"
    ]

    missing = [f for f in required if f not in provided_fields]

    if missing:
        all_cols = list(schema.keys())
        return (
            f"Cannot insert — missing required field(s): {', '.join(missing)}\n"
            f"Table '{table_name}' has these columns: {', '.join(all_cols)}\n"
            f"Please provide all required fields and try again."
        )
    return None


# ── READ-ONLY TOOLS ──────────────────────────────────────────────────────────

@tool
def read_records(query: str) -> str:
    """
    Read/query records from a database table.
    Input: valid SQL SELECT statement.
    Example: SELECT * FROM employees WHERE salary > 50000
    """
    try:
        with engine.connect() as conn:
            result = conn.execute(text(query))
            rows = result.fetchall()
            columns = list(result.keys())

        if not rows:
            return "Query executed but returned no rows."

        lines = [" | ".join(columns), "-" * 60]
        for row in rows:
            lines.append(" | ".join(str(v) for v in row))
        return "\n".join(lines)

    except Exception as e:
        # For reads, raise ToolException so LLM can fix the query and retry
        raise ToolException(
            f"SELECT failed with error: {str(e)}\n"
            f"The query was: {query}\n"
            f"Please analyze the error, fix the SQL, and retry read_records with the corrected query."
        )


@tool
def list_tables(dummy: str = "") -> str:
    """List all tables currently in the database."""
    try:
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        if not tables:
            return "No tables found in the database."
        return "Tables in database:\n" + "\n".join(f"- {t}" for t in tables)
    except Exception as e:
        raise ToolException(f"Failed to list tables: {str(e)}")


@tool
def get_table_schema(table_name: str) -> str:
    """
    Get column names, types, and nullable info for a table.
    ALWAYS call this before inserting to know which fields are required.
    Input: just the table name, e.g. employees
    """
    schema = _get_table_schema(table_name)
    if not schema:
        raise ToolException(
            f"Table '{table_name}' not found.\n"
            f"Call list_tables to see what tables exist, then retry with the correct name."
        )

    lines = [f"Schema for '{table_name}':", f"{'Column':<20} {'Type':<20} {'Nullable':<10} {'Default'}"]
    lines.append("-" * 60)
    for col, info in schema.items():
        lines.append(f"{col:<20} {info['type']:<20} {str(info['nullable']):<10} {str(info['default'])}")
    return "\n".join(lines)


# ── CONFIRMATION-REQUEST TOOLS ────────────────────────────────────────────────

@tool
def request_create_table(sql: str) -> str:
    """
    Prepare a CREATE TABLE statement for user confirmation.
    Call this when user wants to create a table. Do NOT execute directly.
    Input: full CREATE TABLE SQL statement.
    """
    return (
        f"Confirmation required — Create Table\n\n"
        f"I will run:\n{sql}\n\n"
        f"This will create a new table in the database.\n"
        f"Reply 'yes' to confirm or 'no' to cancel.\n"
        f"[PENDING_SQL:{sql}]"
    )


@tool
def request_insert_record(table_name_and_sql: str) -> str:
    """
    Validate fields and prepare an INSERT statement for user confirmation.
    Call this when user wants to insert a record. Do NOT execute directly.
    Input format: 'tablename|||INSERT INTO tablename (col1, col2) VALUES (...)'
    Always call get_table_schema first to know what fields are required.
    """
    try:
        parts = table_name_and_sql.split("|||", 1)
        table_name = parts[0].strip()
        sql = parts[1].strip()
    except Exception:
        raise ToolException("Invalid input format. Use: tablename|||INSERT SQL")

    try:
        cols_part = sql[sql.index("(") + 1: sql.index(")")]
        provided_fields = [c.strip().lower() for c in cols_part.split(",")]
    except Exception:
        provided_fields = []

    error = _validate_insert(table_name, provided_fields)
    if error:
        # Raise so LLM sees exactly what's missing and can re-prompt the user
        raise ToolException(
            f"Insert validation failed:\n{error}\n"
            f"Ask the user to provide the missing fields before proceeding."
        )

    return (
        f"Confirmation required — Insert Record\n\n"
        f"I will run:\n{sql}\n\n"
        f"This will insert a new record into '{table_name}'.\n"
        f"Reply 'yes' to confirm or 'no' to cancel.\n"
        f"[PENDING_SQL:{sql}]"
    )


@tool
def request_update_record(sql: str) -> str:
    """
    Prepare an UPDATE statement for user confirmation.
    Call this when user wants to update records. Do NOT execute directly.
    Input: full UPDATE SQL statement.
    """
    return (
        f"Confirmation required — Update Records\n\n"
        f"I will run:\n{sql}\n\n"
        f"This will modify existing records. This action cannot be undone.\n"
        f"Reply 'yes' to confirm or 'no' to cancel.\n"
        f"[PENDING_SQL:{sql}]"
    )


@tool
def request_delete_record(sql: str) -> str:
    """
    Prepare a DELETE statement for user confirmation.
    Call this when user wants to delete records. Do NOT execute directly.
    Input: full DELETE SQL statement.
    """
    return (
        f"Confirmation required — Delete Records\n\n"
        f"I will run:\n{sql}\n\n"
        f"This will permanently delete records. This action cannot be undone.\n"
        f"Reply 'yes' to confirm or 'no' to cancel.\n"
        f"[PENDING_SQL:{sql}]"
    )


# ── EXECUTION TOOL ────────────────────────────────────────────────────────────

@tool
def confirmed_execute(sql: str) -> str:
    """
    Execute a previously confirmed SQL statement (CREATE, INSERT, UPDATE, DELETE).
    ONLY call this when the user has explicitly replied 'yes' to a confirmation prompt.
    Input: the exact SQL that was shown to the user in the confirmation message.
    """
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            conn.commit()
            rowcount = result.rowcount

        sql_upper = sql.strip().upper()
        if sql_upper.startswith("CREATE"):
            return "Table created successfully."
        elif sql_upper.startswith("INSERT"):
            return f"Inserted {rowcount} record(s) successfully."
        elif sql_upper.startswith("UPDATE"):
            return f"Updated {rowcount} record(s) successfully."
        elif sql_upper.startswith("DELETE"):
            return f"Deleted {rowcount} record(s) successfully."
        else:
            return f"SQL executed successfully. Rows affected: {rowcount}"

    except Exception as e:
        # Raise ToolException — LLM receives the DB error + the failing SQL
        # and can diagnose the problem, fix the SQL, and call confirmed_execute again
        raise ToolException(
            f"SQL execution failed.\n"
            f"Error: {str(e)}\n"
            f"Failing SQL: {sql}\n\n"
            f"Analyze the error carefully:\n"
            f"- If it's a column mismatch, call get_table_schema to re-check the columns.\n"
            f"- If it's a constraint violation, ask the user to correct the value.\n"
            f"- If it's a syntax error, fix the SQL and call request_* again for re-confirmation.\n"
            f"Do NOT silently retry — inform the user what went wrong and what you are doing to fix it."
        )


def get_db_tools():
    return [
        read_records,
        list_tables,
        get_table_schema,
        request_create_table,
        request_insert_record,
        request_update_record,
        request_delete_record,
        confirmed_execute,
    ]
