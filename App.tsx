# Core
fastapi==0.115.5
uvicorn[standard]==0.32.1
python-multipart==0.0.12

# Database
sqlalchemy[asyncio]==2.0.36
asyncpg==0.30.0
alembic==1.14.0
psycopg2-binary==2.9.10

# Auth
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4

# Validation
pydantic==2.10.3
pydantic-settings==2.6.1
email-validator==2.2.0

# Redis / Celery
redis==5.2.1
celery==5.4.0

# HTTP client
httpx==0.28.1
aiohttp==3.11.10

# Email
aiosmtplib==3.0.2
jinja2==3.1.4

# Rate limiting
slowapi==0.1.9

# Utilities
python-dateutil==2.9.0
pytz==2024.2
geoip2==4.8.0
maxminddb==2.6.3
ipaddress==1.0.23

# Testing
pytest==8.3.4
pytest-asyncio==0.24.0
pytest-cov==6.0.0
httpx==0.28.1
factory-boy==3.3.1

# Dev tools
black==24.10.0
ruff==0.8.3
