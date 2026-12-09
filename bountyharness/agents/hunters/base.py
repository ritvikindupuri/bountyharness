from __future__ import annotations

from abc import ABC, abstractmethod

from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding
from bountyharness.network.client import ScopedHttpClient


class BugHunter(ABC):
    bug_class: str = "generic"

    def __init__(self, client: ScopedHttpClient):
        self.client = client

    @abstractmethod
    def hunt(self, surface: SurfaceMap) -> list[Finding]: ...