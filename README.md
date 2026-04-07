# ☁ CloudVault — File Storage & Sharing App
### Mini-Project: Cloud Computing | Python Flask + AWS

---

## 📌 Project Overview

CloudVault is a web application for uploading, managing, and sharing files, hosted entirely on AWS cloud services. It demonstrates all required cloud service models:

| Cloud Concept | AWS Service Used |
|---|---|
| **IaaS** (Infrastructure as a Service) | AWS EC2 (Virtual Machine) |
| **PaaS** (Platform as a Service) | AWS Elastic Beanstalk |
| **DBaaS** (Database as a Service) | AWS RDS (PostgreSQL) |
| **Storage as a Service** | AWS S3 |
| **Security as a Service** | AWS IAM + Cognito |
| **CDN** | AWS CloudFront |

---

## 🗂 Project Structure

```
cloudvault/
├── app.py                  ← Main Flask application
├── requirements.txt        ← Python dependencies
├── Procfile                ← Gunicorn config for Elastic Beanstalk
├── .env.example            ← Environment variables template
├── .ebextensions/
│   └── python.config       ← Elastic Beanstalk settings
└── templates/
    ├── base.html           ← Base layout (navbar, flash messages)
    ├── index.html          ← Landing page
    ├── login.html          ← Login form
    ├── register.html       ← Registration form
    ├── dashboard.html      ← Main file management UI
    └── shared.html         ← Public file download page
```

---

## 🚀 AWS Setup Guide (Step by Step)

### Step 1 — Create S3 Bucket (Storage as a Service)
```
1. Go to AWS Console → S3 → Create Bucket
2. Name: cloudvault-files-yourname
3. Region: ap-south-1 (Mumbai)
4. Block all public access: ✅ ON (files are private by default)
5. Enable versioning (optional, recommended)
6. Click Create
```

**Add this Bucket Policy** (allow your app to access):
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "AWS": "arn:aws:iam::YOUR_ACCOUNT_ID:role/cloudvault-eb-role" },
    "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
    "Resource": "arn:aws:s3:::cloudvault-files-yourname/*"
  }]
}
```

---

### Step 2 — Create RDS PostgreSQL (DBaaS)
```
1. Go to AWS Console → RDS → Create Database
2. Engine: PostgreSQL 15
3. Template: Free Tier
4. Instance: db.t3.micro
5. DB name: cloudvault_db
6. Username: cloudvault_user
7. Password: (set a strong password)
8. VPC: Default VPC
9. Public access: NO (keep in private subnet)
10. Click Create
```

Note your **Endpoint** (looks like: `cloudvault.xxxx.ap-south-1.rds.amazonaws.com`)

---

### Step 3 — Create IAM Role (Security as a Service)
```
1. Go to IAM → Roles → Create Role
2. Trusted entity: AWS Service → EC2
3. Attach policies:
   - AmazonS3FullAccess  (or restrict to your bucket)
   - AWSElasticBeanstalkWebTier
4. Name: cloudvault-eb-role
5. Click Create
```

---

### Step 4 — Deploy to Elastic Beanstalk (PaaS)
```bash
# Install EB CLI
pip install awsebcli

# Initialise (run inside project folder)
eb init -p python-3.11 cloudvault --region ap-south-1

# Create environment
eb create cloudvault-env --instance-types t3.micro

# Set environment variables
eb setenv SECRET_KEY=your-secret \
          DATABASE_URL=postgresql://... \
          S3_BUCKET=cloudvault-files-yourname \
          S3_REGION=ap-south-1

# Deploy
eb deploy

# Open in browser
eb open
```

Elastic Beanstalk automatically manages:
- EC2 instance (IaaS underneath PaaS)
- Load balancer
- Auto-scaling
- Health monitoring

---

### Step 5 — (Optional) CloudFront CDN
```
1. AWS Console → CloudFront → Create Distribution
2. Origin: your S3 bucket
3. Restrict bucket access: YES
4. Enable compression: YES
5. Deploy (takes ~10 min)
```

---

## 💻 Local Development Setup

```bash
# Clone / open project folder
cd cloudvault

# Create virtual environment
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy env file and fill in values
cp .env.example .env
# Edit .env with your RDS and S3 details

# Run locally
python app.py
# App runs at http://localhost:5000
```

---

## 🔐 Security Features Implemented

| Feature | Implementation |
|---|---|
| Password hashing | `werkzeug.security.generate_password_hash` |
| Session management | Flask secure sessions |
| S3 private files | All files uploaded as private |
| Temporary download links | S3 Pre-signed URLs (1-hour expiry) |
| IAM roles | App never stores AWS keys on server |
| Share tokens | UUID-based random tokens |

---

## 🌐 App Features

- ✅ User registration & login
- ✅ File upload to AWS S3 (PDF, images, docs, ZIP, MP4)
- ✅ File download via pre-signed S3 URLs
- ✅ Toggle files public/private
- ✅ Shareable public links (no login needed to download)
- ✅ File metadata stored in RDS PostgreSQL
- ✅ File deletion (removes from S3 + RDS)
- ✅ Storage usage dashboard
- ✅ Health check endpoint (`/health`) for load balancer

---

## 📊 Cloud Service Mapping (for Report)

```
User Browser
    │
    ▼
AWS Route 53 (DNS) ──► CloudFront CDN
                              │
                              ▼
                    Elastic Beanstalk [PaaS]
                    ├── EC2 Instance [IaaS]
                    │   └── Flask App (Python)
                    │         │
                    │         ├──► RDS PostgreSQL [DBaaS]
                    │         │    (users, file metadata)
                    │         │
                    │         └──► S3 Bucket [Storage aaS]
                    │              (actual file binaries)
                    │
                    └── IAM Role [Security aaS]
                        (controls S3 + RDS access)
```

---

## 👨‍💻 Tech Stack

- **Backend**: Python 3.11, Flask 3.0
- **Database ORM**: SQLAlchemy + psycopg2
- **AWS SDK**: boto3
- **Server**: Gunicorn (WSGI)
- **Frontend**: Jinja2 templates, vanilla CSS + JS
- **Cloud**: AWS (EC2, Elastic Beanstalk, RDS, S3, IAM, CloudFront)
