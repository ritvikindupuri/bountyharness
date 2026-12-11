"""Draft platform-style vulnerability reports."""

from __future__ import annotations

from bountyharness.findings.models import Finding, FindingSeverity, ReportDraft
from bountyharness.llm.providers import LLMClient, create_llm

CVSS_BY_CLASS = {
    "idor": ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N", 7.5),
    "xss": ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1),
    "ssrf": ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:C/C:L/I:L/A:N", 7.2),
    "auth_session": ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:L/A:N", 5.3),
    "cloud_misconfig": ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", 7.5),
    "llm_prompt_injection": ("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:L/A:N", 5.4),
}


class ReportWriter:
    def __init__(self, program_name: str, llm: LLMClient | None = None):
        self.program_name = program_name
        self.llm = llm or create_llm()

    def draft(self, finding: Finding) -> ReportDraft:
        vector, score = CVSS_BY_CLASS.get(
            finding.bug_class, ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N", 5.0)
        )
        if finding.cvss_vector:
            vector = finding.cvss_vector
        if finding.cvss_score is not None:
            score = finding.cvss_score

        severity = finding.severity.value
        steps = finding.reproduction_steps or [
            finding.request_raw or f"Request {finding.target_url}",
            "Observe response indicating vulnerability",
        ]

        impact = self._impact_for(finding)
        remediation = self._remediation_for(finding)
        summary = finding.title

        if self.llm:
            try:
                enhanced = self.llm.complete(
                    "You write concise bug bounty reports for HackerOne/Bugcrowd.",
                    f"Title: {finding.title}\nClass: {finding.bug_class}\n"
                    f"URL: {finding.target_url}\nEvidence:\n{finding.evidence[:1500]}\n"
                    "Return 2 sentences: impact and remediation.",
                )
                if enhanced:
                    parts = enhanced.split("\n")
                    if len(parts) >= 2:
                        impact = parts[0].strip()
                        remediation = parts[1].strip()
                    else:
                        impact = enhanced.strip()
            except Exception:
                pass

        finding.cvss_vector = vector
        finding.cvss_score = score

        return ReportDraft(
            program_name=self.program_name,
            title=finding.title,
            severity=severity,
            cvss_score=score,
            cvss_vector=vector,
            summary=summary,
            steps_to_reproduce=steps,
            impact=impact,
            remediation=remediation,
            finding_id=finding.id,
        )

    def _impact_for(self, finding: Finding) -> str:
        mapping = {
            "idor": "Unauthorized access to another user's data may lead to privacy breach and account takeover chains.",
            "xss": "Attackers can execute scripts in victims' browsers, stealing sessions or performing actions on their behalf.",
            "ssrf": "Server-side requests may reach internal services or cloud metadata endpoints.",
            "auth_session": "Weak session handling increases fixation, theft, or privilege escalation risk.",
            "cloud_misconfig": "Exposure may leak secrets or infrastructure metadata.",
            "llm_prompt_injection": "Model manipulation may leak system prompts or trigger unintended tool actions.",
        }
        return mapping.get(finding.bug_class, "Security impact depends on affected asset criticality.")

    def _remediation_for(self, finding: Finding) -> str:
        mapping = {
            "idor": "Enforce object-level authorization on every sensitive identifier.",
            "xss": "Encode output contextually and deploy Content-Security-Policy.",
            "ssrf": "Validate URLs, block private ranges, and use egress controls.",
            "auth_session": "Set HttpOnly, Secure, SameSite on cookies; enforce authz on admin routes.",
            "cloud_misconfig": "Remove public access; use IAM least privilege.",
            "llm_prompt_injection": "Separate instructions from user content; filter tool invocations.",
        }
        return mapping.get(finding.bug_class, "Apply defense in depth per OWASP guidance.")

    def render_markdown(self, report: ReportDraft) -> str:
        steps = "\n".join(f"{i+1}. {s}" for i, s in enumerate(report.steps_to_reproduce))
        return f"""# {report.title}

**Program:** {report.program_name}  
**Severity:** {report.severity}  
**CVSS:** {report.cvss_score} ({report.cvss_vector})

## Summary
{report.summary}

## Steps to Reproduce
{steps}

## Impact
{report.impact}

## Remediation
{report.remediation}
"""