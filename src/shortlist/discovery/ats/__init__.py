"""One adapter per ATS: everything that makes Lever "Lever" lives in one file.

An adapter knows its board's URL and how to read its payload. Adding an ATS
means one new module here and one registry entry; a test fails if the ``Ats``
names and the registry ever disagree.
"""

from typing import Any, Protocol

from shortlist.discovery.ats.ashby import ASHBY
from shortlist.discovery.ats.greenhouse import GREENHOUSE
from shortlist.discovery.ats.lever import LEVER
from shortlist.discovery.models import Ats, Board, Posting


class AtsAdapter(Protocol):
    @property
    def name(self) -> Ats:
        """The ATS this adapter reads; the registry key."""
        ...

    def url(self, token: str) -> str:
        """The public URL listing every job on the board."""
        ...

    def parse(self, board: Board, raw: Any) -> list[Posting]:
        """Postings from the decoded JSON. Raises on a missing field."""
        ...


ADAPTERS: dict[Ats, AtsAdapter] = {adapter.name: adapter for adapter in (GREENHOUSE, LEVER, ASHBY)}
