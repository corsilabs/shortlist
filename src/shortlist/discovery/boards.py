"""The two things the poller asks of a board: its URL, and its postings.

Each ATS's details live in its adapter (``discovery.ats``); this module only
dispatches, and turns any malformed payload into one ``BoardParseError`` so a
maintenance page never looks like a board whose jobs all disappeared.
"""

import json

from shortlist.discovery.ats import ADAPTERS
from shortlist.discovery.models import Ats, Board, BoardParseError, Posting

__all__ = ["Ats", "Board", "BoardParseError", "Posting", "board_url", "parse_board"]


def board_url(board: Board) -> str:
    return ADAPTERS[board.ats].url(board.token)


def parse_board(board: Board, body: bytes) -> list[Posting]:
    """Every listed posting on the board, in the board's order."""
    try:
        raw = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BoardParseError(f"{board.ats}/{board.token}: body is not JSON") from error
    try:
        return ADAPTERS[board.ats].parse(board, raw)
    except (KeyError, TypeError, AttributeError) as error:
        raise BoardParseError(f"{board.ats}/{board.token}: missing field {error}") from error
