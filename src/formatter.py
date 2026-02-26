"""SQL script formatter and generator."""

import os
from typing import List, Optional, Dict, Any
from datetime import datetime
from .schema import SchemaInfo, TableInfo, ColumnInfo
from .constraints import PrimaryKeyInfo, ForeignKeyInfo, UniqueConstraintInfo, CheckConstraintInfo
from .indexes import IndexInfo
from .utils import get_logger, escape_sql_identifier, sanitize_filename, OutputError

logger = get_logger(__name__)


class SQLFormatter:
    """Format and generate SQL scripts."""

    def __init__(self, output_dir: str):
        """Initialize SQL formatter.

        Args:
            output_dir: Output directory path
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def format_schema(self, schema: SchemaInfo) -> str:
        """Generate CREATE SCHEMA statement.

        Args:
            schema: Schema information

        Returns:
            SQL statement
        """
        return f"""
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = '{schema.name}')
BEGIN
    EXEC('CREATE SCHEMA {escape_sql_identifier(schema.name)}')
END
GO
"""

    def format_table(self, table: TableInfo) -> str:
        """Generate CREATE TABLE statement.

        Args:
            table: Table information

        Returns:
            SQL statement
        """
        lines = []
        lines.append(f"CREATE TABLE {escape_sql_identifier(table.schema_name)}.{escape_sql_identifier(table.table_name)} (")

        column_defs = []
        for col in table.columns:
            col_def = f"    {escape_sql_identifier(col.name)} {self._format_data_type(col)}"

            if col.is_identity:
                col_def += " IDENTITY(1,1)"

            if col.is_computed:
                col_def += f" AS {col.computed_definition}"
            else:
                col_def += " NULL" if col.is_nullable else " NOT NULL"

                if col.default_value:
                    col_def += f" DEFAULT {col.default_value}"

            column_defs.append(col_def)

        lines.append(',\n'.join(column_defs))
        lines.append(")")
        lines.append("GO")

        return '\n'.join(lines)

    def _format_data_type(self, col: ColumnInfo) -> str:
        """Format column data type.

        Args:
            col: Column information

        Returns:
            Formatted data type string
        """
        data_type = col.data_type

        if col.data_type in ('varchar', 'nvarchar', 'char', 'nchar', 'varbinary', 'binary'):
            if col.max_length == -1:
                return f"{data_type}(MAX)"
            elif col.max_length:
                return f"{data_type}({col.max_length})"
            else:
                return data_type

        elif col.data_type in ('decimal', 'numeric'):
            if col.precision and col.scale is not None:
                return f"{data_type}({col.precision},{col.scale})"
            elif col.precision:
                return f"{data_type}({col.precision})"
            else:
                return data_type

        elif col.data_type in ('datetime2', 'time', 'datetimeoffset'):
            if col.scale is not None:
                return f"{data_type}({col.scale})"
            else:
                return data_type

        else:
            return data_type

    def format_primary_key(self, pk: PrimaryKeyInfo) -> str:
        """Generate ALTER TABLE ADD PRIMARY KEY statement.

        Args:
            pk: Primary key information

        Returns:
            SQL statement
        """
        columns = ', '.join([escape_sql_identifier(col) for col in pk.columns])
        clustered = "CLUSTERED" if pk.is_clustered else "NONCLUSTERED"

        return f"""
ALTER TABLE {escape_sql_identifier(pk.schema_name)}.{escape_sql_identifier(pk.table_name)}
ADD CONSTRAINT {escape_sql_identifier(pk.constraint_name)} PRIMARY KEY {clustered} ({columns})
GO
"""

    def format_foreign_key(self, fk: ForeignKeyInfo) -> str:
        """Generate ALTER TABLE ADD FOREIGN KEY statement.

        Args:
            fk: Foreign key information

        Returns:
            SQL statement
        """
        columns = ', '.join([escape_sql_identifier(col) for col in fk.columns])
        ref_columns = ', '.join([escape_sql_identifier(col) for col in fk.referenced_columns])

        sql = f"""
ALTER TABLE {escape_sql_identifier(fk.schema_name)}.{escape_sql_identifier(fk.table_name)}
ADD CONSTRAINT {escape_sql_identifier(fk.constraint_name)} FOREIGN KEY ({columns})
REFERENCES {escape_sql_identifier(fk.referenced_schema)}.{escape_sql_identifier(fk.referenced_table)} ({ref_columns})"""

        if fk.delete_action != 'NO_ACTION':
            sql += f" ON DELETE {fk.delete_action}"

        if fk.update_action != 'NO_ACTION':
            sql += f" ON UPDATE {fk.update_action}"

        sql += "\nGO\n"
        return sql

    def format_unique_constraint(self, uq: UniqueConstraintInfo) -> str:
        """Generate ALTER TABLE ADD UNIQUE constraint statement.

        Args:
            uq: Unique constraint information

        Returns:
            SQL statement
        """
        columns = ', '.join([escape_sql_identifier(col) for col in uq.columns])

        return f"""
ALTER TABLE {escape_sql_identifier(uq.schema_name)}.{escape_sql_identifier(uq.table_name)}
ADD CONSTRAINT {escape_sql_identifier(uq.constraint_name)} UNIQUE ({columns})
GO
"""

    def format_check_constraint(self, check: CheckConstraintInfo) -> str:
        """Generate ALTER TABLE ADD CHECK constraint statement.

        Args:
            check: Check constraint information

        Returns:
            SQL statement
        """
        disabled = " NOCHECK" if check.is_disabled else ""

        return f"""
ALTER TABLE {escape_sql_identifier(check.schema_name)}.{escape_sql_identifier(check.table_name)}
ADD CONSTRAINT {escape_sql_identifier(check.constraint_name)} CHECK{disabled} {check.definition}
GO
"""

    def format_index(self, idx: IndexInfo) -> str:
        """Generate CREATE INDEX statement.

        Args:
            idx: Index information

        Returns:
            SQL statement
        """
        unique = "UNIQUE " if idx.is_unique else ""
        clustered = "CLUSTERED" if idx.is_clustered else "NONCLUSTERED"
        columns = ', '.join([escape_sql_identifier(col) for col in idx.columns])

        sql = f"""
CREATE {unique}{clustered} INDEX {escape_sql_identifier(idx.index_name)}
ON {escape_sql_identifier(idx.schema_name)}.{escape_sql_identifier(idx.table_name)} ({columns})"""

        if idx.included_columns:
            included = ', '.join([escape_sql_identifier(col) for col in idx.included_columns])
            sql += f"\nINCLUDE ({included})"

        if idx.filter_definition:
            sql += f"\nWHERE {idx.filter_definition}"

        sql += "\nGO\n"
        return sql

    def format_view(self, view: Dict[str, Any]) -> str:
        """Generate CREATE VIEW statement.

        Args:
            view: View information dictionary

        Returns:
            SQL statement
        """
        definition = view['definition']

        # Clean up definition if it starts with CREATE VIEW
        if definition.strip().upper().startswith('CREATE VIEW'):
            return definition + "\nGO\n"
        else:
            return f"""
CREATE VIEW {escape_sql_identifier(view['schema_name'])}.{escape_sql_identifier(view['view_name'])}
AS
{definition}
GO
"""

    def format_procedure(self, proc: Dict[str, Any]) -> str:
        """Generate CREATE PROCEDURE statement.

        Args:
            proc: Procedure information dictionary

        Returns:
            SQL statement
        """
        definition = proc['definition']

        # Definition already includes CREATE PROCEDURE
        return definition + "\nGO\n"

    def format_function(self, func: Dict[str, Any]) -> str:
        """Generate CREATE FUNCTION statement.

        Args:
            func: Function information dictionary

        Returns:
            SQL statement
        """
        definition = func['definition']

        # Definition already includes CREATE FUNCTION
        return definition + "\nGO\n"

    def write_header(self) -> str:
        """Generate SQL script header.

        Returns:
            Header comment
        """
        return f"""
/*
 * Database Schema Export
 * Generated by: SQL Extract v1.0.0
 * Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
 */

SET QUOTED_IDENTIFIER ON
GO
SET ANSI_NULLS ON
GO

"""

    def write_modular_format(
        self,
        schemas: List[SchemaInfo],
        tables: List[TableInfo],
        primary_keys: List[PrimaryKeyInfo],
        foreign_keys: List[ForeignKeyInfo],
        deferred_foreign_keys: List[ForeignKeyInfo],
        unique_constraints: List[UniqueConstraintInfo],
        check_constraints: List[CheckConstraintInfo],
        indexes: List[IndexInfo],
        views: List[Dict[str, Any]],
        procedures: List[Dict[str, Any]],
        functions: List[Dict[str, Any]],
        seed_data: List[str]
    ) -> None:
        """Write SQL scripts in modular format.

        Args:
            schemas: List of schemas
            tables: List of tables
            primary_keys: List of primary keys
            foreign_keys: List of foreign keys
            deferred_foreign_keys: List of deferred foreign keys
            unique_constraints: List of unique constraints
            check_constraints: List of check constraints
            indexes: List of indexes
            views: List of views
            procedures: List of procedures
            functions: List of functions
            seed_data: List of seed data INSERT statements
        """
        header = self.write_header()

        # 01: Schemas
        if schemas:
            with open(os.path.join(self.output_dir, '01_CREATE_SCHEMAS.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- SCHEMAS\n\n")
                for schema in schemas:
                    f.write(self.format_schema(schema))
                    f.write("\n")

        # 02: Tables
        if tables:
            with open(os.path.join(self.output_dir, '02_CREATE_TABLES.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- TABLES\n\n")
                for table in tables:
                    f.write(self.format_table(table))
                    f.write("\n")

        # 03: Constraints (PK, FK, Unique, Check)
        if primary_keys or foreign_keys or unique_constraints or check_constraints:
            with open(os.path.join(self.output_dir, '03_CREATE_CONSTRAINTS.sql'), 'w', encoding='utf-8') as f:
                f.write(header)

                if primary_keys:
                    f.write("-- PRIMARY KEYS\n\n")
                    for pk in primary_keys:
                        f.write(self.format_primary_key(pk))
                        f.write("\n")

                if unique_constraints:
                    f.write("-- UNIQUE CONSTRAINTS\n\n")
                    for uq in unique_constraints:
                        f.write(self.format_unique_constraint(uq))
                        f.write("\n")

                # Regular foreign keys (not deferred)
                regular_fks = [fk for fk in foreign_keys if fk not in deferred_foreign_keys]
                if regular_fks:
                    f.write("-- FOREIGN KEYS\n\n")
                    for fk in regular_fks:
                        f.write(self.format_foreign_key(fk))
                        f.write("\n")

                if check_constraints:
                    f.write("-- CHECK CONSTRAINTS\n\n")
                    for check in check_constraints:
                        f.write(self.format_check_constraint(check))
                        f.write("\n")

        # 04: Indexes
        if indexes:
            with open(os.path.join(self.output_dir, '04_CREATE_INDEXES.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- INDEXES\n\n")
                for idx in indexes:
                    f.write(self.format_index(idx))
                    f.write("\n")

        # 05: Views
        if views:
            with open(os.path.join(self.output_dir, '05_CREATE_VIEWS.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- VIEWS\n\n")
                for view in views:
                    f.write(self.format_view(view))
                    f.write("\n")

        # 06: Procedures
        if procedures:
            with open(os.path.join(self.output_dir, '06_CREATE_PROCEDURES.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- STORED PROCEDURES\n\n")
                for proc in procedures:
                    f.write(self.format_procedure(proc))
                    f.write("\n")

        # 07: Functions
        if functions:
            with open(os.path.join(self.output_dir, '07_CREATE_FUNCTIONS.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- FUNCTIONS\n\n")
                for func in functions:
                    f.write(self.format_function(func))
                    f.write("\n")

        # 08: Deferred foreign keys (for circular dependencies)
        if deferred_foreign_keys:
            with open(os.path.join(self.output_dir, '08_CREATE_DEFERRED_FKS.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- DEFERRED FOREIGN KEYS (Circular Dependencies)\n\n")
                for fk in deferred_foreign_keys:
                    f.write(self.format_foreign_key(fk))
                    f.write("\n")

        # 09: Seed data
        if seed_data:
            with open(os.path.join(self.output_dir, '09_SEED_DATA.sql'), 'w', encoding='utf-8') as f:
                f.write(header)
                f.write("-- SEED DATA\n\n")
                for stmt in seed_data:
                    f.write(stmt)
                    f.write("\n")

        logger.info(f"Modular SQL scripts written to {self.output_dir}")

    def write_split_format(
        self,
        schemas: List[SchemaInfo],
        tables: List[TableInfo],
        primary_keys: List[PrimaryKeyInfo],
        foreign_keys: List[ForeignKeyInfo],
        deferred_foreign_keys: List[ForeignKeyInfo],
        unique_constraints: List[UniqueConstraintInfo],
        check_constraints: List[CheckConstraintInfo],
        indexes: List[IndexInfo],
        views: List[Dict[str, Any]],
        procedures: List[Dict[str, Any]],
        functions: List[Dict[str, Any]],
        seed_data: Dict[str, List[str]]
    ) -> None:
        """Write each object to its own file, organized in subdirectories by type.

        Args:
            schemas: List of schemas
            tables: List of tables
            primary_keys: List of primary keys
            foreign_keys: List of foreign keys
            deferred_foreign_keys: List of deferred foreign keys (circular deps)
            unique_constraints: List of unique constraints
            check_constraints: List of check constraints
            indexes: List of indexes
            views: List of views
            procedures: List of procedures
            functions: List of functions
            seed_data: Dict keyed by "schema.table" with lists of INSERT statements
        """
        header = self.write_header()
        written_paths: dict[str, str] = {}

        def _write(subdir: str, filename: str, content: str) -> None:
            """Write a single object file inside a typed subdirectory."""
            try:
                dir_path = os.path.join(self.output_dir, subdir)
                os.makedirs(dir_path, exist_ok=True)
                safe_filename = sanitize_filename(filename)
                path = os.path.join(dir_path, safe_filename)

                # Detect in-run collisions (different source names -> same sanitized path)
                collision_key = os.path.normcase(os.path.normpath(path))
                previous_source = written_paths.get(collision_key)
                if previous_source is not None and previous_source != filename:
                    raise OutputError(
                        f"Filename collision after sanitization: "
                        f"'{previous_source}' vs '{filename}' -> '{safe_filename}'"
                    )
                written_paths[collision_key] = filename

                with open(path, 'w', encoding='utf-8') as f:
                    f.write(header)
                    f.write(content)
            except OutputError:
                raise
            except (OSError, ValueError) as exc:
                raise OutputError(f"Failed to write split output file: {filename}") from exc

        # Schemas
        for schema in schemas:
            _write("schemas", f"{schema.name}.sql", self.format_schema(schema))

        # Tables
        for table in tables:
            _write("tables", f"{table.schema_name}.{table.table_name}.sql", self.format_table(table))

        # Constraints — all types in one folder with schema.table.constraint_name.sql
        for pk in primary_keys:
            _write("constraints", f"{pk.schema_name}.{pk.table_name}.{pk.constraint_name}.sql",
                   self.format_primary_key(pk))

        regular_fks = [fk for fk in foreign_keys if fk not in deferred_foreign_keys]
        for fk in regular_fks:
            _write("constraints", f"{fk.schema_name}.{fk.table_name}.{fk.constraint_name}.sql",
                   self.format_foreign_key(fk))

        for uq in unique_constraints:
            _write("constraints", f"{uq.schema_name}.{uq.table_name}.{uq.constraint_name}.sql",
                   self.format_unique_constraint(uq))

        for chk in check_constraints:
            _write("constraints", f"{chk.schema_name}.{chk.table_name}.{chk.constraint_name}.sql",
                   self.format_check_constraint(chk))

        # Indexes
        for idx in indexes:
            _write("indexes", f"{idx.schema_name}.{idx.table_name}.{idx.index_name}.sql",
                   self.format_index(idx))

        # Views
        for view in views:
            _write("views", f"{view['schema_name']}.{view['view_name']}.sql",
                   self.format_view(view))

        # Procedures
        for proc in procedures:
            _write("procedures", f"{proc['schema_name']}.{proc['procedure_name']}.sql",
                   self.format_procedure(proc))

        # Functions
        for func in functions:
            _write("functions", f"{func['schema_name']}.{func['function_name']}.sql",
                   self.format_function(func))

        # Deferred foreign keys
        for fk in deferred_foreign_keys:
            _write("deferred_fks", f"{fk.schema_name}.{fk.table_name}.{fk.constraint_name}.sql",
                   self.format_foreign_key(fk))

        # Seed data — one file per table
        for table_key, statements in seed_data.items():
            _write("seed_data", f"{table_key}.sql", "\n".join(statements) + "\n")

        logger.info(f"Split SQL scripts written to {self.output_dir}")
