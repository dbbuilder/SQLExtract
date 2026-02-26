"""Tests for core extractor module."""

import pytest
from unittest.mock import MagicMock, patch, call
from src.extractor import DatabaseExtractor
from src.connection import ConnectionConfig


class TestDatabaseExtractor:
    """Test DatabaseExtractor class."""

    def test_extractor_initialization(self):
        """Test extractor initialization."""
        config = ConnectionConfig(
            server="localhost",
            database="TestDB",
            user="sa",
            password="TestPass"
        )

        extractor = DatabaseExtractor(config)

        assert extractor.config == config
        assert extractor.connection is None


class TestExtractorSplitFlag:
    """Test that the split flag routes to write_split_format."""

    def _run_extract(self, split):
        """Run extract with all internals mocked, returning the formatter mock."""
        config = ConnectionConfig(
            server="localhost", database="TestDB",
            user="sa", password="TestPass"
        )
        extractor = DatabaseExtractor(config)

        with patch('src.extractor.DatabaseConnection') as mock_conn_cls, \
             patch('src.extractor.SchemaReader') as mock_schema_cls, \
             patch('src.extractor.ConstraintExtractor') as mock_constr_cls, \
             patch('src.extractor.IndexExtractor') as mock_idx_cls, \
             patch('src.extractor.SeedDataExtractor'), \
             patch('src.extractor.SQLFormatter') as mock_fmt_cls:

            # Stub connection
            mock_conn = MagicMock()
            mock_conn_cls.return_value = mock_conn

            # Stub schema reader
            mock_schema = mock_schema_cls.return_value
            mock_schema.get_schemas.return_value = []
            mock_schema.get_tables.return_value = []
            mock_schema.get_views.return_value = []
            mock_schema.get_stored_procedures.return_value = []
            mock_schema.get_functions.return_value = []

            # Stub constraint extractor
            mock_constr = mock_constr_cls.return_value
            mock_constr.get_primary_keys.return_value = []
            mock_constr.get_foreign_keys.return_value = []
            mock_constr.get_unique_constraints.return_value = []
            mock_constr.get_check_constraints.return_value = []

            # Stub index extractor
            mock_idx_cls.return_value.get_indexes.return_value = []

            formatter = mock_fmt_cls.return_value
            extractor.extract(output_dir="/tmp/test", split=split)
            return formatter

    def test_split_true_calls_write_split_format(self):
        """split=True calls write_split_format, not write_modular_format."""
        formatter = self._run_extract(split=True)

        formatter.write_split_format.assert_called_once()
        formatter.write_modular_format.assert_not_called()

    def test_split_false_calls_write_modular_format(self):
        """split=False calls write_modular_format, not write_split_format."""
        formatter = self._run_extract(split=False)

        formatter.write_modular_format.assert_called_once()
        formatter.write_split_format.assert_not_called()

    def test_split_default_is_modular(self):
        """Default (no split arg) calls write_modular_format."""
        config = ConnectionConfig(
            server="localhost", database="TestDB",
            user="sa", password="TestPass"
        )
        extractor = DatabaseExtractor(config)

        with patch('src.extractor.DatabaseConnection'), \
             patch('src.extractor.SchemaReader') as mock_schema_cls, \
             patch('src.extractor.ConstraintExtractor') as mock_constr_cls, \
             patch('src.extractor.IndexExtractor') as mock_idx_cls, \
             patch('src.extractor.SeedDataExtractor'), \
             patch('src.extractor.SQLFormatter') as mock_fmt_cls:

            mock_schema = mock_schema_cls.return_value
            mock_schema.get_schemas.return_value = []
            mock_schema.get_tables.return_value = []
            mock_schema.get_views.return_value = []
            mock_schema.get_stored_procedures.return_value = []
            mock_schema.get_functions.return_value = []

            mock_constr = mock_constr_cls.return_value
            mock_constr.get_primary_keys.return_value = []
            mock_constr.get_foreign_keys.return_value = []
            mock_constr.get_unique_constraints.return_value = []
            mock_constr.get_check_constraints.return_value = []

            mock_idx_cls.return_value.get_indexes.return_value = []

            formatter = mock_fmt_cls.return_value

            # Call without split kwarg
            extractor.extract(output_dir="/tmp/test")

            formatter.write_modular_format.assert_called_once()
            formatter.write_split_format.assert_not_called()

    def test_seed_data_passed_as_dict_to_split(self):
        """split=True passes seed data as a dict keyed by schema.table."""
        config = ConnectionConfig(
            server="localhost", database="TestDB",
            user="sa", password="TestPass"
        )
        extractor = DatabaseExtractor(config)

        with patch('src.extractor.DatabaseConnection'), \
             patch('src.extractor.SchemaReader') as mock_schema_cls, \
             patch('src.extractor.ConstraintExtractor') as mock_constr_cls, \
             patch('src.extractor.IndexExtractor') as mock_idx_cls, \
             patch('src.extractor.SeedDataExtractor') as mock_seed_cls, \
             patch('src.extractor.SQLFormatter') as mock_fmt_cls, \
             patch('src.extractor.order_tables_by_dependency') as mock_order:

            # Create a mock table
            mock_table = MagicMock()
            mock_table.schema_name = "dbo"
            mock_table.table_name = "Config"
            mock_table.columns = []

            mock_schema = mock_schema_cls.return_value
            mock_schema.get_schemas.return_value = []
            mock_schema.get_tables.return_value = [mock_table]
            mock_schema.get_views.return_value = []
            mock_schema.get_stored_procedures.return_value = []
            mock_schema.get_functions.return_value = []

            mock_constr = mock_constr_cls.return_value
            mock_constr.get_primary_keys.return_value = []
            mock_constr.get_foreign_keys.return_value = []
            mock_constr.get_unique_constraints.return_value = []
            mock_constr.get_check_constraints.return_value = []

            mock_idx_cls.return_value.get_indexes.return_value = []
            mock_order.return_value = ([("dbo", "Config")], [])

            # Seed data extractor returns some data
            mock_seed = mock_seed_cls.return_value
            mock_seed.extract_table_data.return_value = ["INSERT INTO [dbo].[Config] VALUES (1);"]

            formatter = mock_fmt_cls.return_value
            extractor.extract(
                output_dir="/tmp/test",
                extract_seed_data=True,
                split=True
            )

            # Verify seed_data kwarg is a dict
            call_kwargs = formatter.write_split_format.call_args[1]
            assert call_kwargs["seed_data"] == {"dbo.Config": ["INSERT INTO [dbo].[Config] VALUES (1);"]}
