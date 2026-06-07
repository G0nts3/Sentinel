# API Documentation

## Overview

Project Sentinel API is built with FastAPI. Full interactive documentation available at `/docs` (Swagger UI) and `/redoc` (ReDoc).

Base URL: `http://localhost:8000/api`

## Authentication

All endpoints (except login/register) require JWT Bearer token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

### Login

```http
POST /auth/login
Content-Type: application/json

{
  "email": "admin@sentinel.local",
  "password": "Sentinel@2024!"
}
```

Response:
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "admin@sentinel.local",
    "username": "admin",
    "full_name": "System Administrator",
    "role": "admin",
    "is_active": true,
    "created_at": "2024-01-01T00:00:00Z"
  }
}
```

### Refresh Token

```http
POST /auth/refresh
Content-Type: application/json

{
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

## Events API

### Ingest Event

```http
POST /events/
Content-Type: application/json

{
  "timestamp": "2024-01-15T10:30:00Z",
  "source_ip": "192.168.1.100",
  "destination_ip": "10.0.0.1",
  "username": "jsmith",
  "event_type": "authentication_failure",
  "severity": "high",
  "message": "Failed login attempt",
  "source_port": 54321,
  "destination_port": 22
}
```

### Bulk Upload

```http
POST /events/bulk
Content-Type: multipart/form-data

file: <csv_file>
```

CSV format:
```
timestamp,source_ip,destination_ip,username,event_type,severity,message
2024-01-15T10:30:00Z,192.168.1.100,10.0.0.1,jsmith,authentication_failure,high,Failed login attempt
```

### List Events

```http
GET /events/?page=1&size=20&severity=high&event_type=authentication_failure
```

Parameters:
- `page`: Page number (default: 1)
- `size`: Items per page (default: 20, max: 100)
- `severity`: Filter by severity (info, low, medium, high, critical)
- `event_type`: Filter by event type
- `source_ip`: Filter by source IP
- `username`: Filter by username
- `search`: Full-text search in message

Response:
```json
{
  "items": [
    {
      "id": 1,
      "timestamp": "2024-01-15T10:30:00Z",
      "source_ip": "192.168.1.100",
      "event_type": "authentication_failure",
      "severity": "high",
      "message": "...",
      "risk_score": 65.0,
      "ingested_at": "2024-01-15T10:30:15Z",
      "detections": []
    }
  ],
  "total": 150,
  "page": 1,
  "size": 20,
  "pages": 8
}
```

## Alerts API

### List Alerts

```http
GET /alerts/?page=1&size=20&status=new&severity=critical
```

Parameters:
- `page`, `size`: Pagination
- `status`: new, acknowledged, resolved
- `severity`: low, medium, high, critical
- `search`: Search in title/description

### Update Alert

```http
PATCH /alerts/{alert_id}
Content-Type: application/json

{
  "status": "acknowledged",
  "false_positive": false,
  "incident_id": 5
}
```

### Delete Alert

```http
DELETE /alerts/{alert_id}
```

## Incidents API

### Create Incident

```http
POST /incidents/
Content-Type: application/json

{
  "title": "Potential Ransomware Activity",
  "description": "Suspicious file encryption patterns detected",
  "severity": "critical",
  "assigned_to_id": 2,
  "tags": ["ransomware", "critical"]
}
```

### Update Incident

```http
PATCH /incidents/{incident_id}
Content-Type: application/json

{
  "status": "investigating",
  "assigned_to_id": 3,
  "description": "Updated description"
}
```

### Add Investigation Note

```http
POST /incidents/{incident_id}/notes
Content-Type: application/json

{
  "content": "Network scan shows lateral movement to file server"
}
```

## Threat Intelligence API

### IP Reputation Lookup

```http
GET /threat-intel/ip/192.168.1.100
```

Response:
```json
{
  "ip": "192.168.1.100",
  "is_malicious": false,
  "risk_score": 15.0,
  "threat_types": [],
  "country_code": "US",
  "isp": "Example ISP",
  "abuse_reports": 0,
  "latitude": 37.7749,
  "longitude": -122.4194
}
```

### Domain Reputation Lookup

```http
GET /threat-intel/domain/example.com
```

### File Hash Lookup

```http
GET /threat-intel/hash/44d88612fea8a8f36de82e1278abb02f
```

## Dashboard API

### KPIs

```http
GET /dashboard/kpis
```

Response:
```json
{
  "total_events": 15432,
  "events_24h": 1230,
  "active_alerts": 45,
  "open_incidents": 8,
  "critical_threats": 3
}
```

### Events Over Time

```http
GET /dashboard/events-over-time?hours=24
```

### Severity Distribution

```http
GET /dashboard/severity-distribution
```

### Threat Categories

```http
GET /dashboard/threat-categories
```

### Recent Alerts

```http
GET /dashboard/recent-alerts?limit=10
```

### Recent Incidents

```http
GET /dashboard/recent-incidents?limit=10
```

### Threat Map Data

```http
GET /dashboard/threat-map
```

Response includes geolocation data for visualization.

## Users API (Admin Only)

### List Users

```http
GET /users/
```

### Create User

```http
POST /users/
Content-Type: application/json

{
  "email": "newuser@sentinel.local",
  "username": "newuser",
  "full_name": "New User",
  "password": "SecurePass123!",
  "role": "analyst"
}
```

### Update User

```http
PATCH /users/{user_id}
Content-Type: application/json

{
  "role": "admin",
  "is_active": true
}
```

### Delete User

```http
DELETE /users/{user_id}
```

## Notifications API

### List Notifications

```http
GET /notifications/?unread_only=false
```

### Mark as Read

```http
POST /notifications/{notification_id}/read
```

### Mark All as Read

```http
POST /notifications/read-all
```

## Audit Log API (Admin Only)

### List Audit Logs

```http
GET /audit/?page=1&size=50
```

## Error Responses

All errors return consistent JSON format:

```json
{
  "detail": "Error message describing what went wrong"
}
```

HTTP Status Codes:
- 200: Success
- 201: Created
- 400: Bad Request
- 401: Unauthorized
- 403: Forbidden
- 404: Not Found
- 422: Validation Error
- 429: Rate Limited
- 500: Server Error

## Rate Limiting

API is rate limited to 60 requests per minute per IP address.

Header `X-RateLimit-Remaining` shows remaining requests in current window.

## Pagination

List endpoints support pagination:
- `page`: Current page (1-indexed)
- `size`: Items per page (1-100, default 20)

Response includes:
- `items`: Array of results
- `total`: Total count
- `page`: Current page
- `size`: Page size
- `pages`: Total pages
