from pydantic import BaseModel, Field, field_validator


def validate_player_name(name: str) -> str:
    """Validate and sanitize a player display name."""
    name = name.strip()
    if not name:
        raise ValueError("Name cannot be empty")
    if len(name) < 2:
        raise ValueError("Name must be at least 2 characters")
    if len(name) > 30:
        raise ValueError("Name must be 30 characters or less")
    import re
    if not re.match(r'^[a-zA-Z0-9 _\-\.]+$', name):
        raise ValueError("Name can only contain letters, numbers, spaces, hyphens, underscores, and dots")
    # Check against reserved names
    if name.lower() in ("admin", "system", "bot", "detective", "genie", "null", "undefined"):
        raise ValueError("That name is not allowed — please choose another")
    try:
        from better_profanity import profanity
        if profanity.contains_profanity(name):
            raise ValueError("That name is not allowed — please choose another")
    except ImportError:
        pass
    return name


class QueryRequest(BaseModel):
    sql: str = Field(..., max_length=5000)


class SuspectGuess(BaseModel):
    suspect_name: str
    player_name: str | None = None
    player_id: str | None = None
    solve_time_seconds: int | None = Field(None, ge=0)
    attempts: int = Field(1, ge=1)
    phase: int = 1
    case_id: str | None = None

    @field_validator('player_name')
    @classmethod
    def check_player_name(cls, v):
        if v is not None:
            return validate_player_name(v)
        return v


class NumberGuess(BaseModel):
    answer: int
    case_id: str | None = None
    player_name: str | None = None
    player_id: str | None = None
    solve_time_seconds: int | None = Field(None, ge=0)
    attempts: int = Field(1, ge=1)
    phase: int = 2

    @field_validator('player_name')
    @classmethod
    def check_player_name(cls, v):
        if v is not None:
            return validate_player_name(v)
        return v


class GenieRequest(BaseModel):
    question: str = Field(..., max_length=2000)
    context: str | None = None
    conversation_id: str | None = None
    case_id: str | None = None


class PlayerRegistration(BaseModel):
    display_name: str

    @field_validator('display_name')
    @classmethod
    def check_display_name(cls, v):
        return validate_player_name(v)
