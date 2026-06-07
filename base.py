from fastapi import APIRouter, Depends
from app.core.dependencies import require_viewer
from app.models.user import User
from app.services.threat_intel import threat_intel

router = APIRouter(prefix="/threat-intel", tags=["Threat Intelligence"])


@router.get("/ip/{ip}")
async def lookup_ip(ip: str, _: User = Depends(require_viewer)):
    result = await threat_intel.lookup_ip(ip)
    return {
        "ip": result.ip,
        "is_malicious": result.is_malicious,
        "risk_score": result.risk_score,
        "threat_types": result.threat_types,
        "country_code": result.country_code,
        "isp": result.isp,
        "abuse_reports": result.abuse_reports,
        "last_reported": result.last_reported,
        "sources": result.sources,
        "latitude": result.latitude,
        "longitude": result.longitude,
    }


@router.get("/domain/{domain}")
async def lookup_domain(domain: str, _: User = Depends(require_viewer)):
    result = await threat_intel.lookup_domain(domain)
    return {
        "domain": result.domain,
        "is_malicious": result.is_malicious,
        "risk_score": result.risk_score,
        "threat_types": result.threat_types,
        "registrar": result.registrar,
        "creation_date": result.creation_date,
        "categories": result.categories,
        "sources": result.sources,
    }


@router.get("/hash/{hash_value}")
async def lookup_hash(hash_value: str, _: User = Depends(require_viewer)):
    result = await threat_intel.lookup_hash(hash_value)
    return {
        "hash": result.hash_value,
        "hash_type": result.hash_type,
        "is_malicious": result.is_malicious,
        "risk_score": result.risk_score,
        "malware_family": result.malware_family,
        "detection_count": result.detection_count,
        "total_engines": result.total_engines,
        "first_seen": result.first_seen,
        "last_seen": result.last_seen,
        "sources": result.sources,
    }
