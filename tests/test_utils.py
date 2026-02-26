"""Tests for utility functions."""

import pytest
from src.utils import get_logger, sanitize_filename, ConnectionError


class TestUtils:
    """Test utility functions."""

    def test_get_logger(self):
        """Test logger creation."""
        logger = get_logger("test_module")

        assert logger is not None
        assert logger.name == "test_module"

    def test_connection_error(self):
        """Test ConnectionError exception."""
        error_msg = "Failed to connect to database"

        with pytest.raises(ConnectionError, match="Failed to connect"):
            raise ConnectionError(error_msg)

    def test_connection_error_inheritance(self):
        """Test ConnectionError inherits from Exception."""
        error = ConnectionError("Test error")

        assert isinstance(error, Exception)
        assert str(error) == "Test error"


class TestSanitizeFilename:
    """Test sanitize_filename function."""

    def test_passthrough_safe_name(self):
        """Safe names are returned unchanged."""
        assert sanitize_filename("dbo.Users.sql") == "dbo.Users.sql"

    def test_replaces_unsafe_characters(self):
        """Each unsafe character is replaced with underscore."""
        assert sanitize_filename('a/b\\c:d*e?f"g<h>i|j') == "a_b_c_d_e_f_g_h_i_j"

    def test_strips_trailing_dots_and_spaces(self):
        """Trailing dots and spaces are stripped."""
        assert sanitize_filename("name...") == "name"
        assert sanitize_filename("name   ") == "name"
        assert sanitize_filename("name. . ") == "name"

    def test_empty_after_sanitize_raises(self):
        """Names that become empty after sanitization raise ValueError."""
        with pytest.raises(ValueError, match="empty after sanitizing"):
            sanitize_filename("...")

    def test_only_spaces_raises(self):
        """Names that are only spaces raise ValueError."""
        with pytest.raises(ValueError, match="empty after sanitizing"):
            sanitize_filename("   ")

    def test_windows_reserved_con(self):
        """CON.sql is escaped to CON_.sql."""
        assert sanitize_filename("CON.sql") == "CON_.sql"

    def test_windows_reserved_case_insensitive(self):
        """Windows reserved name check is case-insensitive."""
        assert sanitize_filename("con.sql") == "con_.sql"
        assert sanitize_filename("Con.sql") == "Con_.sql"

    def test_windows_reserved_prn(self):
        """PRN is escaped."""
        assert sanitize_filename("PRN.sql") == "PRN_.sql"

    def test_windows_reserved_com1(self):
        """COM1 through COM9 are escaped."""
        assert sanitize_filename("COM1.sql") == "COM1_.sql"
        assert sanitize_filename("COM9.sql") == "COM9_.sql"

    def test_windows_reserved_lpt1(self):
        """LPT1 through LPT9 are escaped."""
        assert sanitize_filename("LPT1.sql") == "LPT1_.sql"

    def test_windows_reserved_nul(self):
        """NUL is escaped."""
        assert sanitize_filename("NUL.sql") == "NUL_.sql"

    def test_windows_reserved_aux(self):
        """AUX is escaped."""
        assert sanitize_filename("AUX.sql") == "AUX_.sql"

    def test_not_reserved_when_prefixed(self):
        """dbo.CON.sql is NOT reserved — only bare CON is."""
        assert sanitize_filename("dbo.CON.sql") == "dbo.CON.sql"

    def test_not_reserved_com10(self):
        """COM10 is not a reserved name."""
        assert sanitize_filename("COM10.sql") == "COM10.sql"

    def test_multiple_unsafe_chars_replaced(self):
        """Multiple occurrences of the same unsafe char are all replaced."""
        assert sanitize_filename("a:b:c.sql") == "a_b_c.sql"
