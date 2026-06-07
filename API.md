"""
Project Sentinel Detection Engine
Modular, configurable rule-based threat detection.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.models.event import LogEvent, EventSeverity
from app.models.security import DetectionSeverity


@dataclass
class DetectionResult:
    rule_name: str
    severity: DetectionSeverity
    confidence: float  # 0.0 – 1.0
    risk_score: float  # 0.0 – 100.0
    description: str
    mitre_technique: Optional[str] = None
    mitre_tactic: Optional[str] = None
    matched_fields: dict = field(default_factory=dict)


class DetectionRule(ABC):
    """Base class for all detection rules."""

    name: str
    description: str
    severity: DetectionSeverity
    enabled: bool = True

    @abstractmethod
    def evaluate(self, event: LogEvent, context: "DetectionContext") -> Optional[DetectionResult]:
        ...


class DetectionContext:
    """Carries recent event history for stateful rules."""

    def __init__(self, recent_events: List[LogEvent] | None = None):
        self.recent_events: List[LogEvent] = recent_events or []

    def events_by_ip(self, ip: str, minutes: int = 5) -> List[LogEvent]:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        return [
            e for e in self.recent_events
            if e.source_ip == ip and e.timestamp >= cutoff
        ]

    def failed_logins_by_ip(self, ip: str, minutes: int = 5) -> List[LogEvent]:
        return [
            e for e in self.events_by_ip(ip, minutes)
            if e.event_type in ("authentication_failure", "login_failed", "failed_login")
            or (e.action == "login" and e.status == "failed")
        ]

    def events_by_user(self, username: str, minutes: int = 10) -> List[LogEvent]:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        return [
            e for e in self.recent_events
            if e.username == username and e.timestamp >= cutoff
        ]


# ─── Rules ────────────────────────────────────────────────────────────────────

class BruteForceRule(DetectionRule):
    name = "brute_force_login"
    description = "Multiple failed login attempts from same IP"
    severity = DetectionSeverity.HIGH
    THRESHOLD = 5
    WINDOW_MINUTES = 5

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in (
            "authentication_failure", "login_failed", "failed_login"
        ) and not (event.action == "login" and event.status == "failed"):
            return None

        if not event.source_ip:
            return None

        failed = context.failed_logins_by_ip(event.source_ip, self.WINDOW_MINUTES)
        count = len(failed)

        if count < self.THRESHOLD:
            return None

        confidence = min(1.0, count / 20)
        risk_score = min(100.0, 40 + (count - self.THRESHOLD) * 5)

        return DetectionResult(
            rule_name=self.name,
            severity=self.severity,
            confidence=confidence,
            risk_score=risk_score,
            description=(
                f"Brute force attack detected: {count} failed login attempts "
                f"from {event.source_ip} in {self.WINDOW_MINUTES} minutes."
            ),
            mitre_technique="T1110",
            mitre_tactic="Credential Access",
            matched_fields={"source_ip": event.source_ip, "failed_count": count},
        )


class SuspiciousPowerShellRule(DetectionRule):
    name = "suspicious_powershell"
    description = "Encoded or obfuscated PowerShell command detected"
    severity = DetectionSeverity.HIGH

    PATTERNS = [
        r"-[Ee]nc\s+[A-Za-z0-9+/=]{20,}",           # -Enc base64
        r"-[Ee]ncodedcommand",
        r"IEX\s*\(",                                   # Invoke-Expression
        r"Invoke-Expression",
        r"DownloadString",
        r"DownloadFile",
        r"\$env:.*=.*\|.*iex",
        r"[Ss]ystem\.Convert\]::FromBase64String",
        r"bypass.*executionpolicy",
        r"-w\s+hidden",                                # hidden window
        r"net\.webclient",
        r"Start-Process.*-WindowStyle\s+Hidden",
    ]

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in ("process_creation", "command_execution", "powershell"):
            return None

        text_to_check = (event.message or "").lower()
        if "powershell" not in text_to_check and "pwsh" not in text_to_check:
            return None

        matches = []
        for pattern in self.PATTERNS:
            if re.search(pattern, event.message or "", re.IGNORECASE):
                matches.append(pattern)

        if not matches:
            return None

        confidence = min(1.0, 0.3 + len(matches) * 0.2)
        risk_score = min(100.0, 50 + len(matches) * 10)

        return DetectionResult(
            rule_name=self.name,
            severity=self.severity,
            confidence=confidence,
            risk_score=risk_score,
            description=(
                f"Suspicious PowerShell activity detected on {event.source_hostname or event.source_ip}. "
                f"Pattern matches: {len(matches)}. Possible code execution or download cradle."
            ),
            mitre_technique="T1059.001",
            mitre_tactic="Execution",
            matched_fields={"patterns_matched": len(matches), "host": event.source_hostname},
        )


class MalwareHashRule(DetectionRule):
    name = "malware_indicator"
    description = "Known malicious file hash detected"
    severity = DetectionSeverity.CRITICAL

    # Mock IOC list — in production, feed from threat intel
    KNOWN_HASHES = {
        "44d88612fea8a8f36de82e1278abb02f",  # EICAR test
        "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f",
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",  # empty SHA256
        "bad0000000000000000000000000000000000000000000000000000000000001",
    }

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in ("file_creation", "file_access", "process_creation", "malware_detection"):
            return None

        message_lower = (event.message or "").lower()
        for known_hash in self.KNOWN_HASHES:
            if known_hash in message_lower:
                return DetectionResult(
                    rule_name=self.name,
                    severity=self.severity,
                    confidence=0.99,
                    risk_score=95.0,
                    description=(
                        f"Known malware hash detected on {event.source_hostname or event.source_ip}. "
                        f"Hash: {known_hash}. Immediate containment recommended."
                    ),
                    mitre_technique="T1204",
                    mitre_tactic="Execution",
                    matched_fields={"hash": known_hash},
                )
        return None


class PortScanRule(DetectionRule):
    name = "port_scan"
    description = "High volume of connection attempts from single source"
    severity = DetectionSeverity.MEDIUM
    THRESHOLD = 15
    WINDOW_MINUTES = 2

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in ("network_connection", "connection_attempt", "firewall_block"):
            return None

        if not event.source_ip:
            return None

        recent = context.events_by_ip(event.source_ip, self.WINDOW_MINUTES)
        # Count unique destination ports
        ports = {e.destination_port for e in recent if e.destination_port}

        if len(ports) < self.THRESHOLD:
            return None

        confidence = min(1.0, len(ports) / 50)
        risk_score = min(100.0, 30 + len(ports) * 0.5)

        return DetectionResult(
            rule_name=self.name,
            severity=self.severity,
            confidence=confidence,
            risk_score=risk_score,
            description=(
                f"Port scan detected from {event.source_ip}: "
                f"{len(ports)} unique ports probed in {self.WINDOW_MINUTES} minutes."
            ),
            mitre_technique="T1046",
            mitre_tactic="Discovery",
            matched_fields={"source_ip": event.source_ip, "unique_ports": len(ports)},
        )


class PrivilegeEscalationRule(DetectionRule):
    name = "privilege_escalation"
    description = "User account unexpectedly gained elevated privileges"
    severity = DetectionSeverity.CRITICAL

    ESCALATION_KEYWORDS = [
        "sudo", "su -", "runas", "privilege", "admin", "root",
        "adduser.*sudo", "usermod.*-aG.*sudo", "net localgroup administrators",
        "Add-LocalGroupMember", "net user.*\/add",
    ]

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in (
            "privilege_change", "group_change", "user_modification",
            "admin_access", "sudo_usage"
        ):
            if event.event_type not in ("process_creation", "command_execution"):
                return None

        text = event.message or ""
        matches = [kw for kw in self.ESCALATION_KEYWORDS if re.search(kw, text, re.IGNORECASE)]

        if not matches:
            return None

        return DetectionResult(
            rule_name=self.name,
            severity=self.severity,
            confidence=0.8,
            risk_score=80.0,
            description=(
                f"Potential privilege escalation by user '{event.username or 'unknown'}' "
                f"on {event.source_hostname or event.source_ip or 'unknown host'}. "
                f"Matched: {', '.join(matches[:3])}."
            ),
            mitre_technique="T1548",
            mitre_tactic="Privilege Escalation",
            matched_fields={"username": event.username, "keywords": matches},
        )


class ImpossibleTravelRule(DetectionRule):
    name = "impossible_travel"
    description = "Login from geographically impossible locations in short timeframe"
    severity = DetectionSeverity.HIGH

    MAX_SPEED_KMH = 900  # max plausible travel (aircraft)
    WINDOW_HOURS = 1

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in ("authentication_success", "login_success", "user_login"):
            return None

        if not event.username or not event.latitude or not event.longitude:
            return None

        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.WINDOW_HOURS)
        prior_logins = [
            e for e in context.recent_events
            if e.username == event.username
            and e.timestamp >= cutoff
            and e.latitude is not None
            and e.longitude is not None
            and e.id != event.id
            and e.event_type in ("authentication_success", "login_success", "user_login")
        ]

        for prior in prior_logins:
            distance_km = self._haversine(
                prior.latitude, prior.longitude, event.latitude, event.longitude
            )
            time_diff_h = max(0.01, abs((event.timestamp - prior.timestamp).total_seconds()) / 3600)
            speed = distance_km / time_diff_h

            if speed > self.MAX_SPEED_KMH and distance_km > 100:
                return DetectionResult(
                    rule_name=self.name,
                    severity=self.severity,
                    confidence=0.85,
                    risk_score=75.0,
                    description=(
                        f"Impossible travel detected for user '{event.username}': "
                        f"{distance_km:.0f}km in {time_diff_h:.1f}h "
                        f"({speed:.0f} km/h). Possible credential theft."
                    ),
                    mitre_technique="T1078",
                    mitre_tactic="Initial Access",
                    matched_fields={
                        "username": event.username,
                        "distance_km": round(distance_km, 0),
                        "speed_kmh": round(speed, 0),
                    },
                )
        return None

    @staticmethod
    def _haversine(lat1, lon1, lat2, lon2) -> float:
        import math
        R = 6371.0
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
        return R * 2 * math.asin(math.sqrt(a))


class LateralMovementRule(DetectionRule):
    name = "lateral_movement"
    description = "Signs of lateral movement across internal network"
    severity = DetectionSeverity.HIGH

    PATTERNS = [
        r"psexec", r"wmic\s+/node", r"invoke-command",
        r"enter-pssession", r"net\s+use", r"xfreerdp",
        r"rdesktop", r"\\\\.*\\admin\$",
    ]

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in (
            "process_creation", "network_connection", "remote_access", "command_execution"
        ):
            return None

        text = event.message or ""
        matches = [p for p in self.PATTERNS if re.search(p, text, re.IGNORECASE)]

        if not matches:
            return None

        return DetectionResult(
            rule_name=self.name,
            severity=self.severity,
            confidence=0.75,
            risk_score=72.0,
            description=(
                f"Lateral movement indicators detected from '{event.source_ip or event.source_hostname}'. "
                f"Patterns: {', '.join(matches[:3])}."
            ),
            mitre_technique="T1021",
            mitre_tactic="Lateral Movement",
            matched_fields={"source": event.source_ip, "patterns": matches},
        )


class DataExfiltrationRule(DetectionRule):
    name = "data_exfiltration"
    description = "Unusual outbound data volume suggesting exfiltration"
    severity = DetectionSeverity.CRITICAL
    BYTES_THRESHOLD = 100 * 1024 * 1024  # 100 MB

    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        if event.event_type not in ("network_connection", "file_transfer", "dns_query"):
            return None

        if event.bytes_sent and event.bytes_sent > self.BYTES_THRESHOLD:
            gb = event.bytes_sent / (1024 ** 3)
            return DetectionResult(
                rule_name=self.name,
                severity=self.severity,
                confidence=0.7,
                risk_score=85.0,
                description=(
                    f"Potential data exfiltration: {gb:.2f} GB sent from "
                    f"{event.source_ip} to {event.destination_ip}."
                ),
                mitre_technique="T1041",
                mitre_tactic="Exfiltration",
                matched_fields={"bytes_sent": event.bytes_sent, "destination": event.destination_ip},
            )
        return None


# ─── Engine ───────────────────────────────────────────────────────────────────

class DetectionEngine:
    """Runs all enabled rules against an event."""

    def __init__(self):
        self.rules: List[DetectionRule] = [
            BruteForceRule(),
            SuspiciousPowerShellRule(),
            MalwareHashRule(),
            PortScanRule(),
            PrivilegeEscalationRule(),
            ImpossibleTravelRule(),
            LateralMovementRule(),
            DataExfiltrationRule(),
        ]

    def run(self, event: LogEvent, context: DetectionContext | None = None) -> List[DetectionResult]:
        ctx = context or DetectionContext()
        results = []
        for rule in self.rules:
            if not rule.enabled:
                continue
            try:
                result = rule.evaluate(event, ctx)
                if result is not None:
                    results.append(result)
            except Exception:
                pass  # Rule failure should never crash ingestion
        return results

    def compute_risk_score(self, event: LogEvent) -> float:
        """Fast heuristic risk score without full detection (for pre-filtering)."""
        score = 0.0
        severity_scores = {
            EventSeverity.CRITICAL: 80,
            EventSeverity.HIGH: 60,
            EventSeverity.MEDIUM: 40,
            EventSeverity.LOW: 20,
            EventSeverity.INFO: 5,
        }
        score += severity_scores.get(event.severity, 5)
        if event.source_ip and event.source_ip.startswith(("10.", "192.168.", "172.")):
            score *= 0.7  # Lower risk for internal IPs
        return min(100.0, score)


detection_engine = DetectionEngine()
