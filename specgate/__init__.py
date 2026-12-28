"""SpecGate - deterministic specification auditor for GOST 34.602-2020 & PRD quality."""

from .analyzer import AuditResult, RuleFinding, SpecAnalyzer, analyze_text

__all__ = ["AuditResult", "RuleFinding", "SpecAnalyzer", "analyze_text"]
