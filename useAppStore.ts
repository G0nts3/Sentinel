# Deployment Guide

## Quick Start with Docker Compose

### Prerequisites
- Docker and Docker Compose installed
- 4GB RAM minimum
- 5GB disk space

### 1. Clone and Setup

```bash
git clone <repository>
cd sentinel
cp .env.example .env
```

### 2. Configure Environment

Edit `.env` with your settings:

```bash
# Security
SECRET_KEY=$(openssl rand -hex 32)
DEBUG=false

# Database
POSTGRES_PASSWORD=<secure_password>

# Groq AI (optional but recommended)
GROQ_API_KEY=<your_groq_api_key>
GROQ_MOCK=false

# CORS
ALLOWED_ORIGINS=https://yourdomain.com

# SMTP (for email notifications)
SMTP_USER=<email@gmail.com>
SMTP_PASSWORD=<app_password>
```

### 3. Start Services

```bash
docker compose up -d
```

This will:
- Start PostgreSQL (port 5432)
- Start Redis (port 6379)
- Start FastAPI backend (port 8000)
- Start React frontend (port 5173)
- Run migrations and seed initial data

### 4. Access Application

- **Frontend**: http://localhost:5173
- **API**: http://localhost:8000/api
- **API Docs**: http://localhost:8000/docs
- **Default Admin**: admin@sentinel.local / Sentinel@2024!

### 5. Verify Installation

```bash
# Check backend health
curl http://localhost:8000/health

# Check logs
docker compose logs -f backend
docker compose logs -f frontend
```

## Production Deployment

### Using Kubernetes

See `docs/kubernetes-deployment.yaml` for Helm charts and K8s manifests.

```bash
helm install sentinel ./helm-charts
```

### Using AWS ECS

Create task definitions and services:

1. Build and push Docker images to ECR
2. Create RDS PostgreSQL instance
3. Create ElastiCache Redis cluster
4. Deploy ECS services with proper IAM roles
5. Configure ALB for load balancing
6. Enable CloudWatch monitoring

### Using DigitalOcean App Platform

```bash
doctl apps create --spec app.yaml
```

### Using Heroku

```bash
heroku create sentinel-app
heroku addons:create heroku-postgresql:standard-0
heroku config:set SECRET_KEY=<value>
git push heroku main
```

## SSL/TLS Configuration

### Using Let's Encrypt with Nginx

```bash
# Install certbot
sudo apt-get install certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --standalone -d yourdomain.com

# Update Nginx config
# Point to certificate files in docker-compose.yml volumes
```

### Update docker-compose.yml

```yaml
nginx:
  volumes:
    - /etc/letsencrypt/live/yourdomain.com:/etc/nginx/certs
```

## Database Backups

### Automated Backups

```bash
# Create backup script
#!/bin/bash
BACKUP_DIR="/backups/sentinel"
DATE=$(date +%Y%m%d_%H%M%S)
docker exec sentinel-postgres pg_dump -U sentinel sentinel_db > \
  $BACKUP_DIR/sentinel_$DATE.sql
```

### Restore from Backup

```bash
cat /path/to/backup.sql | \
  docker exec -i sentinel-postgres psql -U sentinel sentinel_db
```

## Monitoring & Logging

### Prometheus Metrics

Add to backend `main.py`:

```python
from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app)
```

Access metrics at `/metrics`

### ELK Stack Integration

```bash
docker run -d --name elasticsearch docker.elastic.co/elasticsearch/elasticsearch:8.0.0
docker run -d --name kibana -p 5601:5601 docker.elastic.co/kibana/kibana:8.0.0
```

Configure logging to send to Elasticsearch.

### CloudWatch (AWS)

```bash
# Install CloudWatch agent on EC2
wget https://s3.amazonaws.com/amazoncloudwatch-agent/ubuntu/amd64/latest/amazon-cloudwatch-agent.deb
```

## Scaling

### Horizontal Scaling

```yaml
# docker-compose.yml
services:
  backend:
    deploy:
      replicas: 3
```

Or use load balancer (Nginx, HAProxy) in front of multiple instances.

### Database Scaling

- Read replicas for reporting queries
- Connection pooling with PgBouncer
- Partitioning large tables

```bash
# Setup read replica
docker run -d --name sentinel-replica \
  -e POSTGRES_INITDB_ARGS="-c max_connections=200" \
  postgres:16-alpine
```

### Redis Clustering

```bash
# Setup Redis Cluster
redis-cli --cluster create 127.0.0.1:7000 127.0.0.1:7001 \
  127.0.0.1:7002 127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005
```

## Performance Tuning

### PostgreSQL

```sql
-- In postgresql.conf
max_connections = 200
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 16MB
```

### Redis

```conf
# in redis.conf
maxmemory 512mb
maxmemory-policy allkeys-lru
```

### FastAPI

```python
# Increase worker processes
uvicorn app.main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker
```

## Security Hardening

### Network Security

```bash
# Use network policies in Kubernetes
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sentinel-network-policy
spec:
  podSelector:
    matchLabels:
      app: sentinel
  policyTypes:
  - Ingress
  - Egress
```

### Database Security

```bash
# Use SSL for database connections
POSTGRES_SSLMODE=require

# Restrict database user privileges
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO sentinel_user;
REVOKE DELETE ON ALL TABLES IN SCHEMA public FROM sentinel_user;
```

### API Security

```python
# Enable HTTPS only in production
# Enable HSTS headers
# Configure CORS properly
# Enable rate limiting
# Use secure cookies
```

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker compose logs backend
docker compose logs postgres

# Verify configuration
docker compose config

# Rebuild containers
docker compose down
docker compose build --no-cache
docker compose up -d
```

### Database Connection Issues

```bash
# Test connection
docker exec sentinel-postgres psql -U sentinel -h postgres -d sentinel_db -c "SELECT 1"

# Check connection string in logs
docker compose logs backend | grep DATABASE_URL
```

### High Memory Usage

```bash
# Check container stats
docker stats

# Limit memory in docker-compose.yml
services:
  backend:
    deploy:
      resources:
        limits:
          memory: 2G
```

### Slow Queries

```sql
-- Enable query logging
SET log_statement = 'all';
SET log_duration = on;

-- Check slow query log
SELECT query, mean_exec_time FROM pg_stat_statements 
ORDER BY mean_exec_time DESC LIMIT 10;
```

## Maintenance

### Regular Tasks

- [ ] Monitor disk space
- [ ] Review logs for errors
- [ ] Check database size
- [ ] Verify backups complete
- [ ] Update dependencies
- [ ] Review and rotate secrets

### Upgrades

```bash
# Backup before upgrade
docker compose down
tar -czf sentinel-backup-$(date +%Y%m%d).tar.gz .

# Pull latest images
docker compose pull

# Restart services
docker compose up -d

# Run migrations
docker exec sentinel-backend alembic upgrade head
```

## Support

For deployment issues:
1. Check logs with `docker compose logs`
2. Verify configuration in `.env`
3. Test individual services
4. Review documentation at `/docs`
5. Open issue on GitHub with logs
