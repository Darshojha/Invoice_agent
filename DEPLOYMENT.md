# Deployment Guide - Invoice Intelligence Agent

## Quick Start (Development)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 3. Run development server
python run.py

# 4. Visit http://localhost:8000/docs
```

## Production Deployment

### Option 1: Docker Deployment (Recommended)

#### 1. Create Dockerfile
```dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    libsm6 \
    libxext6 \
    libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create logs directory
RUN mkdir -p logs

# Expose port
EXPOSE 8000

# Start server
CMD ["gunicorn", "app.main:app", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
```

#### 2. Create docker-compose.yml
```yaml
version: '3.8'

services:
  invoice-agent:
    build: .
    ports:
      - "8000:8000"
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - SLACK_WEBHOOK_URL=${SLACK_WEBHOOK_URL}
      - TESSERACT_PATH=/usr/bin/tesseract
      - LOG_LEVEL=INFO
    volumes:
      - ./logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  # Optional: Nginx reverse proxy
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./ssl:/etc/nginx/ssl:ro
    depends_on:
      - invoice-agent
    restart: unless-stopped
```

#### 3. Build and Run
```bash
# Build image
docker build -t invoice-agent:1.0 .

# Run container
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=sk-... \
  -e SLACK_WEBHOOK_URL=https://... \
  -v $(pwd)/logs:/app/logs \
  invoice-agent:1.0

# Or with docker-compose
docker-compose up -d
```

### Option 2: Systemd Service (Linux)

#### 1. Create service file
```ini
# /etc/systemd/system/invoice-agent.service

[Unit]
Description=Invoice Intelligence Agent
After=network.target

[Service]
Type=notify
User=invoice
WorkingDirectory=/opt/invoice-agent
ExecStart=/opt/invoice-agent/venv/bin/gunicorn \
    app.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --access-logfile /opt/invoice-agent/logs/access.log \
    --error-logfile /opt/invoice-agent/logs/error.log

Environment="OPENAI_API_KEY=sk-..."
Environment="SLACK_WEBHOOK_URL=https://..."
Environment="LOG_LEVEL=INFO"

Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

#### 2. Enable and start
```bash
sudo systemctl enable invoice-agent
sudo systemctl start invoice-agent
sudo systemctl status invoice-agent
```

### Option 3: Kubernetes Deployment

#### 1. Create deployment.yaml
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-agent
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-agent
  template:
    metadata:
      labels:
        app: invoice-agent
    spec:
      containers:
      - name: invoice-agent
        image: invoice-agent:1.0
        ports:
        - containerPort: 8000
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: invoice-secrets
              key: openai-key
        - name: SLACK_WEBHOOK_URL
          valueFrom:
            secretKeyRef:
              name: invoice-secrets
              key: slack-webhook
        - name: LOG_LEVEL
          value: "INFO"
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
        volumeMounts:
        - name: logs
          mountPath: /app/logs
      volumes:
      - name: logs
        emptyDir: {}

---
apiVersion: v1
kind: Service
metadata:
  name: invoice-agent-service
spec:
  selector:
    app: invoice-agent
  type: LoadBalancer
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
```

#### 2. Deploy to Kubernetes
```bash
# Create namespace
kubectl create namespace invoice-agent

# Create secrets
kubectl create secret generic invoice-secrets \
  --from-literal=openai-key=sk-... \
  --from-literal=slack-webhook=https://... \
  -n invoice-agent

# Deploy
kubectl apply -f deployment.yaml -n invoice-agent

# Check status
kubectl get pods -n invoice-agent
kubectl logs -f deployment/invoice-agent -n invoice-agent
```

### Option 4: AWS Deployment (ECS + Fargate)

#### 1. Create task definition
```json
{
  "family": "invoice-agent",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "containerDefinitions": [
    {
      "name": "invoice-agent",
      "image": "YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/invoice-agent:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "hostPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "LOG_LEVEL",
          "value": "INFO"
        }
      ],
      "secrets": [
        {
          "name": "OPENAI_API_KEY",
          "valueFrom": "arn:aws:secretsmanager:us-east-1:ACCOUNT:secret:invoice-agent/openai-key"
        },
        {
          "name": "SLACK_WEBHOOK_URL",
          "valueFrom": "arn:aws:secretsmanager:us-east-1:ACCOUNT:secret:invoice-agent/slack-webhook"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/invoice-agent",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

#### 2. Deploy
```bash
# Push image to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com
docker tag invoice-agent:latest YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/invoice-agent:latest
docker push YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/invoice-agent:latest

# Register task definition
aws ecs register-task-definition --cli-input-json file://task-definition.json

# Create service
aws ecs create-service --cluster invoice-cluster \
  --service-name invoice-agent \
  --task-definition invoice-agent:1 \
  --desired-count 3 \
  --launch-type FARGATE \
  --load-balancers targetGroupArn=arn:aws:elasticloadbalancing:...,containerName=invoice-agent,containerPort=8000 \
  --network-configuration awsvpcConfiguration={subnets=[subnet-xxx],securityGroups=[sg-xxx]}
```

## Nginx Configuration

Create `nginx.conf` for reverse proxy:

```nginx
upstream invoice_agent {
    server invoice-agent:8000;
}

server {
    listen 80;
    server_name api.yourdomain.com;

    client_max_body_size 100M;

    location / {
        proxy_pass http://invoice_agent;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    location /health {
        proxy_pass http://invoice_agent/health;
        access_log off;
    }
}

# HTTPS redirect (requires SSL certificates)
server {
    listen 443 ssl http2;
    server_name api.yourdomain.com;

    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;

    location / {
        proxy_pass http://invoice_agent;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# HTTP to HTTPS redirect
server {
    listen 80;
    server_name api.yourdomain.com;
    return 301 https://$server_name$request_uri;
}
```

## Monitoring & Logging

### Prometheus Metrics (Add to app/main.py)

```python
from prometheus_client import Counter, Histogram
from fastapi_prometheus_instrumentator import Instrumentator

# Add to main.py startup
Instrumentator().instrument(app).expose(app)

# Custom metrics
invoices_processed = Counter('invoices_processed_total', 'Total invoices processed', ['status'])
processing_time = Histogram('invoice_processing_seconds', 'Invoice processing time')
```

### ELK Stack Configuration

```yaml
# docker-compose with ELK
elasticsearch:
  image: docker.elastic.co/elasticsearch/elasticsearch:8.0.0
  environment:
    - discovery.type=single-node
  ports:
    - "9200:9200"

logstash:
  image: docker.elastic.co/logstash/logstash:8.0.0
  volumes:
    - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf
  ports:
    - "5000:5000"

kibana:
  image: docker.elastic.co/kibana/kibana:8.0.0
  ports:
    - "5601:5601"
```

## Performance Tuning

### 1. Increase Worker Processes
```bash
gunicorn app.main:app --workers 8 --worker-class uvicorn.workers.UvicornWorker
```

### 2. Add Caching Layer
```python
# Use Redis for caching
import redis
cache = redis.Redis(host='localhost', port=6379)
```

### 3. Implement Request Queue
```python
# Use Celery for async processing
from celery import Celery
celery_app = Celery('invoice_agent')
```

## Security Hardening

### 1. Enable CORS
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["POST"],
    allow_headers=["*"],
)
```

### 2. Add Rate Limiting
```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.post("/api/process-invoice")
@limiter.limit("100/hour")
async def process_invoice(...):
    ...
```

### 3. Add Authentication
```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthCredential

security = HTTPBearer()

async def verify_token(credentials: HTTPAuthCredential = Depends(security)):
    token = credentials.credentials
    # Verify JWT token
    ...
```

## Backup & Recovery

### 1. Backup Logs
```bash
# Daily backup
0 2 * * * tar -czf /backups/logs-$(date +\%Y\%m\%d).tar.gz logs/

# Upload to S3
0 3 * * * aws s3 sync /backups/ s3://my-backup-bucket/invoice-agent/
```

### 2. Database Recovery
```bash
# PostgreSQL backup
pg_dump invoice_db > backup.sql

# Restore
psql invoice_db < backup.sql
```

## Troubleshooting

### High Memory Usage
```bash
# Check memory limits
free -h
# Increase swap if needed
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Slow Response Times
```bash
# Check logs for bottlenecks
tail -f logs/access.log | grep "POST /api/process-invoice"

# Monitor LLM API latency
# May need to upgrade OpenAI subscription
```

### High CPU Usage
```bash
# Reduce worker count or implement request queuing
gunicorn app.main:app --workers 4 --max-requests 1000 --max-requests-jitter 100
```

---

For more help, see README.md or check logs in the `logs/` directory.
