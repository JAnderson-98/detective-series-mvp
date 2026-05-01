"""Tests for Pydantic models and validation."""
import pytest
from pydantic import ValidationError
from models import (
    QueryRequest, SuspectGuess, NumberGuess, GenieRequest,
    PlayerRegistration, validate_player_name,
)


class TestValidatePlayerName:
    def test_valid_name(self):
        assert validate_player_name("Detective42") == "Detective42"

    def test_strips_whitespace(self):
        assert validate_player_name("  Jim  ") == "Jim"

    def test_empty_name_rejected(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            validate_player_name("")

    def test_whitespace_only_rejected(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            validate_player_name("   ")

    def test_too_short(self):
        with pytest.raises(ValueError, match="at least 2 characters"):
            validate_player_name("A")

    def test_too_long(self):
        with pytest.raises(ValueError, match="30 characters or less"):
            validate_player_name("A" * 31)

    def test_exactly_30_chars(self):
        name = "A" * 30
        assert validate_player_name(name) == name

    def test_special_chars_rejected(self):
        with pytest.raises(ValueError, match="letters, numbers"):
            validate_player_name("Jim@Anderson")

    def test_allowed_special_chars(self):
        assert validate_player_name("Jim-Anderson_2.0") == "Jim-Anderson_2.0"

    def test_reserved_names(self):
        for name in ["admin", "system", "bot", "detective", "genie", "null", "undefined"]:
            with pytest.raises(ValueError, match="not allowed"):
                validate_player_name(name)

    def test_reserved_names_case_insensitive(self):
        with pytest.raises(ValueError, match="not allowed"):
            validate_player_name("ADMIN")


class TestQueryRequest:
    def test_valid_query(self):
        req = QueryRequest(sql="SELECT * FROM challenge_reports")
        assert req.sql == "SELECT * FROM challenge_reports"

    def test_empty_sql_allowed(self):
        # Pydantic allows empty string; route handler validates further
        req = QueryRequest(sql="")
        assert req.sql == ""

    def test_missing_sql_rejected(self):
        with pytest.raises(ValidationError):
            QueryRequest()


class TestSuspectGuess:
    def test_minimal_guess(self):
        guess = SuspectGuess(suspect_name="Jeremy Bower")
        assert guess.suspect_name == "Jeremy Bower"
        assert guess.phase == 1
        assert guess.attempts == 1

    def test_full_guess(self):
        guess = SuspectGuess(
            suspect_name="Arthur Data",
            player_name="TestPlayer",
            player_id="pid-123",
            solve_time_seconds=120,
            attempts=3,
            phase=2,
            case_id="spark-001",
        )
        assert guess.phase == 2
        assert guess.attempts == 3

    def test_invalid_player_name_rejected(self):
        with pytest.raises(ValidationError):
            SuspectGuess(suspect_name="Jeremy Bower", player_name="@@@")

    def test_none_player_name_allowed(self):
        guess = SuspectGuess(suspect_name="Jeremy Bower", player_name=None)
        assert guess.player_name is None


class TestNumberGuess:
    def test_valid_guess(self):
        guess = NumberGuess(answer=42, case_id="lurgy-003")
        assert guess.answer == 42
        assert guess.phase == 2

    def test_invalid_player_name_rejected(self):
        with pytest.raises(ValidationError):
            NumberGuess(answer=42, player_name="admin")


class TestGenieRequest:
    def test_minimal_request(self):
        req = GenieRequest(question="What tables are available?")
        assert req.question == "What tables are available?"
        assert req.conversation_id is None

    def test_with_conversation(self):
        req = GenieRequest(question="Show me more", conversation_id="conv-123")
        assert req.conversation_id == "conv-123"


class TestPlayerRegistration:
    def test_valid_registration(self):
        reg = PlayerRegistration(display_name="Jim")
        assert reg.display_name == "Jim"

    def test_invalid_name_rejected(self):
        with pytest.raises(ValidationError):
            PlayerRegistration(display_name="a")  # too short

    def test_reserved_name_rejected(self):
        with pytest.raises(ValidationError):
            PlayerRegistration(display_name="admin")
