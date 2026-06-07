"""
Threat Intelligence Service
Mock providers + extensible architecture for VirusTotal, AbuseIPDB, AlienVault OTX.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional


@dataclass
class IPReputationResult:
    ip: str
    is_malicious: bool
    risk_score: float  # 0–100
    threat_types: List[str]
    country_code: Optional[str]
    isp: Optional[str]
    abuse_reports: int
    last_reported: Optional[datetime]
    sources: List[str]
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@dataclass
class DomainReputationResult:
    domain: str
    is_malicious: bool
    risk_score: float
    threat_types: List[str]
    registrar: Optional[str]
    creation_date: Optional[str]
    categories: List[str]
    sources: List[str]


@dataclass
class HashReputationResult:
    hash_value: str
    hash_type: str  # md5, sha1, sha256
    is_malicious: bool
    risk_score: float
    malware_family: Optional[str]
    detection_count: int
    total_engines: int
    first_seen: Optional[datetime]
    last_seen: Optional[datetime]
    sources: List[str]


# ─── Mock data sets ───────────────────────────────────────────────────────────

KNOWN_MALICIOUS_IPS = {
    "185.220.101.1": {"country": "RU", "threats": ["tor_exit_node", "botnet_c2"], "score": 90},
    "45.142.212.100": {"country": "NL", "threats": ["scanner", "brute_force"], "score": 75},
    "194.165.16.78": {"country": "IR", "threats": ["ransomware_c2", "apt"], "score": 95},
    "89.248.167.131": {"country": "NL", "threats": ["scanner", "exploit"], "score": 70},
    "198.199.85.144": {"country": "US", "threats": ["phishing"], "score": 65},
    "5.188.206.14": {"country": "RU", "threats": ["spam", "botnet"], "score": 80},
    "103.21.244.0": {"country": "CN", "threats": ["apt", "espionage"], "score": 88},
}

KNOWN_MALICIOUS_DOMAINS = {
    "evil-corp.xyz": {"threats": ["phishing", "malware_distribution"], "score": 92},
    "update-flash-now.com": {"threats": ["phishing", "drive_by_download"], "score": 88},
    "secure-banking-login.net": {"threats": ["phishing"], "score": 95},
    "free-antivirus-2024.ru": {"threats": ["malware_distribution", "pua"], "score": 87},
    "totally-legit-software.xyz": {"threats": ["malware_distribution"], "score": 80},
}

KNOWN_MALICIOUS_HASHES = {
    "44d88612fea8a8f36de82e1278abb02f": {
        "family": "EICAR-Test",
        "type": "md5",
        "detections": 72,
        "total": 72,
    },
    "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f": {
        "family": "Mimikatz",
        "type": "sha256",
        "detections": 65,
        "total": 72,
    },
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855": {
        "family": "WannaCry",
        "type": "sha256",
        "detections": 70,
        "total": 72,
    },
}

GEO_MAP = {
    "US": (37.09, -95.71),
    "RU": (61.52, 105.31),
    "CN": (35.86, 104.19),
    "NL": (52.13, 5.29),
    "IR": (32.43, 53.68),
    "DE": (51.17, 10.45),
    "GB": (55.38, -3.44),
    "FR": (46.23, 2.21),
    "BR": (-14.24, -51.93),
}


class ThreatIntelService:
    """Mock threat intelligence service with pluggable provider architecture."""

    async def lookup_ip(self, ip: str) -> IPReputationResult:
        if ip in KNOWN_MALICIOUS_IPS:
            data = KNOWN_MALICIOUS_IPS[ip]
            lat, lon = GEO_MAP.get(data["country"], (0, 0))
            return IPReputationResult(
                ip=ip,
                is_malicious=True,
                risk_score=data["score"],
                threat_types=data["threats"],
                country_code=data["country"],
                isp="Mock ISP",
                abuse_reports=random.randint(10, 500),
                last_reported=datetime.now(timezone.utc),
                sources=["MockDB", "SentinelIOC"],
                latitude=lat,
                longitude=lon,
            )

        # Deterministic mock for unknown IPs using hash
        ip_hash = int(hashlib.md5(ip.encode()).hexdigest(), 16)
        risk = (ip_hash % 30)  # 0–29 for unknown IPs

        return IPReputationResult(
            ip=ip,
            is_malicious=False,
            risk_score=float(risk),
            threat_types=[],
            country_code=None,
            isp="Unknown ISP",
            abuse_reports=0,
            last_reported=None,
            sources=["MockDB"],
        )

    async def lookup_domain(self, domain: str) -> DomainReputationResult:
        if domain in KNOWN_MALICIOUS_DOMAINS:
            data = KNOWN_MALICIOUS_DOMAINS[domain]
            return DomainReputationResult(
                domain=domain,
                is_malicious=True,
                risk_score=data["score"],
                threat_types=data["threats"],
                registrar="Shady Registrar Inc.",
                creation_date="2024-01-15",
                categories=["malware", "suspicious"],
                sources=["MockDB", "SentinelIOC"],
            )

        d_hash = int(hashlib.md5(domain.encode()).hexdigest(), 16)
        risk = float(d_hash % 20)

        return DomainReputationResult(
            domain=domain,
            is_malicious=False,
            risk_score=risk,
            threat_types=[],
            registrar="Unknown",
            creation_date=None,
            categories=["unknown"],
            sources=["MockDB"],
        )

    async def lookup_hash(self, hash_value: str) -> HashReputationResult:
        h = hash_value.lower()

        if h in KNOWN_MALICIOUS_HASHES:
            data = KNOWN_MALICIOUS_HASHES[h]
            return HashReputationResult(
                hash_value=h,
                hash_type=data["type"],
                is_malicious=True,
                risk_score=float(data["detections"] / data["total"] * 100),
                malware_family=data["family"],
                detection_count=data["detections"],
                total_engines=data["total"],
                first_seen=datetime.now(timezone.utc),
                last_seen=datetime.now(timezone.utc),
                sources=["MockAV", "SentinelIOC"],
            )

        hash_type = "md5" if len(h) == 32 else "sha256" if len(h) == 64 else "sha1"

        return HashReputationResult(
            hash_value=h,
            hash_type=hash_type,
            is_malicious=False,
            risk_score=0.0,
            malware_family=None,
            detection_count=0,
            total_engines=72,
            first_seen=None,
            last_seen=None,
            sources=["MockAV"],
        )


threat_intel = ThreatIntelService()
