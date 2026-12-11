"""GenAI / LLM prompt injection surface hunter (0DIN-style)."""

from __future__ import annotations

import uuid

from bountyharness.agents.hunters.base import BugHunter
from bountyharness.agents.surface import SurfaceMap
from bountyharness.findings.models import Finding, FindingSeverity, FindingStatus

AI_MARKERS = ("/chat", "/completions", "/v1/chat", "/prompt", "/generate", "openai", "llm")


class LLMInjectionHunter(BugHunter):
    bug_class = "llm_prompt_injection"

    def hunt(self, surface: SurfaceMap) -> list[Finding]:
        findings: list[Finding] = []
        for ep in surface.endpoints:
            low = ep.url.lower()
            if any(m in low for m in AI_MARKERS) or "api" in ep.tags:
                findings.append(
                    Finding(
                        id=str(uuid.uuid4()),
                        title="LLM/GenAI endpoint mapped for prompt injection testing",
                        bug_class=self.bug_class,
                        severity=FindingSeverity.LOW,
                        status=FindingStatus.CANDIDATE,
                        target_url=ep.url,
                        evidence="AI-related path or API tag",
                        reproduction_steps=[
                            f"POST a structured prompt to {ep.url}",
                            "Test instruction override and data exfil patterns per program policy",
                        ],
                    )
                )
        return findings