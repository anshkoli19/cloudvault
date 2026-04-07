# ☁ CloudVault — Student Lab Deployment Guide
### AWS Academy / Simulation Lab Version (No Elastic Beanstalk · No CloudFront · No Cognito)

---

## ✅ What You'll Use in the Lab

| Cloud Concept       | AWS Service         | Status        |
|---------------------|---------------------|---------------|
| IaaS                | EC2 (t2.micro)      | ✅ Required   |
| PaaS                | ~~Elastic Beanstalk~~ → EC2 + Flask | Simplified |
| DBaaS               | RDS PostgreSQL      | ✅ Required   |
| Storage as a Service| S3 Bucket           | ✅ Required   |
| Security as a Service| IAM Role + Security Groups | ✅ Required |

> 💡 **For your report/viva**: Mention Elastic Beanstalk as the production PaaS option and explain
> what it does — you'll get full credit even if you demo on EC2 directly.

---

## 🗺 Simplified Architecture

```
Student Browser
      │
      ▼ HTTP (port 5000 or 80)
  ┌─────────────────────────────┐
  │     EC2 Instance [IaaS]     │
  │   Amazon Linux 2 / Ubuntu   │
  │                             │
  │   Flask App (Python 3.11)   │
  │   └── runs on gunicorn      │
  │         │           │       │
  │         │           │       │
  │     RDS [DBaaS]   S3 [Storage aaS]
  │     PostgreSQL    File uploads
  └─────────────────────────────┘
         Secured by
    IAM Role + Security Group
    [Security as a Service]
```

---

## 🚀 Step-by-Step: Deploy on EC2

### STEP 1 — Launch EC2 Instance (IaaS)

```
1. AWS Console → EC2 → Launch Instance
2. Name: cloudvault-server
3. AMI: Ubuntu Server 22.04 LTS (Free tier eligible)
4. Instance type: t2.micro  ← free tier
5. Key pair: Create new → cloudvault-key → Download .pem file (SAVE THIS!)
6. Network settings → Edit:
      ✅ Allow SSH (port 22)    — from My IP
      ✅ Allow HTTP (port 80)   — from Anywhere
      ✅ Custom TCP port 5000   — from Anywhere  (for Flask dev server)
7. Storage: 8 GB gp2 (default is fine)
8. Click: Launch Instance
```

Note your **Public IPv4 address** (e.g. `3.110.xx.xx`)

---

### STEP 2 — Create IAM Role (Security as a Service)

This allows EC2 to access S3 without hardcoding AWS keys.

```
1. AWS Console → IAM → Roles → Create Role
2. Trusted entity: AWS Service → EC2
3. Add permission: AmazonS3FullAccess
4. Role name: cloudvault-ec2-role
5. Click Create Role

6. Go back to EC2 → Select your instance
7. Actions → Security → Modify IAM Role
8. Select: cloudvault-ec2-role → Update
```

---

### STEP 3 — Create S3 Bucket (Storage as a Service)

```
1. AWS Console → S3 → Create Bucket
2. Bucket name: cloudvault-files-[yourname]   ← must be globally unique
3. Region: us-east-1  (or whichever your lab defaults to)
4. Block ALL public access: ✅ ON  (files stay private, served via pre-signed URLs)
5. Click Create Bucket
```

---

### STEP 4 — Create RDS PostgreSQL (DBaaS)

```
1. AWS Console → RDS → Create Database
2. Creation method: Standard create
3. Engine: PostgreSQL
4. Version: PostgreSQL 15.x
5. Template: Free Tier
6. DB instance identifier: cloudvault-db
7. Master username: cloudvault_user
8. Master password: StrongPass123!  (note this down)
9. DB instance class: db.t3.micro
10. Storage: 20 GB (default)
11. Connectivity:
       VPC: Default VPC
       Public access: YES  ← needed so EC2 in same VPC can reach it
       VPC security group: Create new → cloudvault-rds-sg
12. Initial database name: cloudvault_db
13. Click Create Database  (takes ~5 minutes)
```

After creation, note your **RDS Endpoint**:
`cloudvault-db.xxxxxxxxx.us-east-1.rds.amazonaws.com`

**Allow EC2 to connect to RDS:**
```
1. Go to RDS → cloudvault-db → Connectivity & security
2. Click on the VPC security group
3. Inbound Rules → Edit → Add Rule:
   Type: PostgreSQL  Port: 5432  Source: EC2's Security Group (or 0.0.0.0/0 for lab)
```

---

### STEP 5 — SSH into EC2 & Install Dependencies

**On your local machine (terminal / Git Bash / PuTTY):**

```bash
# Fix key permissions (Linux/Mac only)
chmod 400 cloudvault-key.pem

# SSH into EC2
ssh -i cloudvault-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

**On the EC2 instance (run these one by one):**

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python, pip, git, postgres client
sudo apt install -y python3 python3-pip python3-venv git libpq-dev

# Verify Python version
python3 --version   # should be 3.10 or 3.11
```

---

### STEP 6 — Upload & Set Up the App

**Option A — Use Git (if you have a GitHub repo):**
```bash
git clone https://github.com/yourusername/cloudvault.git
cd cloudvault
```

**Option B — SCP upload from your local machine:**
```bash
# Run this on YOUR LOCAL machine (not EC2)
scp -i cloudvault-key.pem -r ./cloudvault ubuntu@YOUR_EC2_IP:~/cloudvault
```

**Then on EC2:**
```bash
cd ~/cloudvault

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### STEP 7 — Configure Environment Variables

```bash
# Create .env file on EC2
nano .env
```

Paste and fill in your values:
```env
SECRET_KEY=any-random-string-like-abc123xyz

# RDS connection string
DATABASE_URL=postgresql://cloudvault_user:StrongPass123!@cloudvault-db.xxxxxxx.us-east-1.rds.amazonaws.com:5432/cloudvault_db

# S3
S3_BUCKET=cloudvault-files-yourname
S3_REGION=us-east-1

# Leave these BLANK — IAM Role handles it automatically on EC2
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
```

Save: `Ctrl+X` → `Y` → `Enter`

---

### STEP 8 — Initialize Database & Run the App

```bash
# Make sure venv is active
source venv/bin/activate

# Load env variables
export $(grep -v '^#' .env | xargs)

# Initialize the database tables
python3 -c "from app import app, db; app.app_context().push(); db.create_all(); print('DB tables created!')"

# Run Flask app
python3 app.py
```

Your app is now running at:
```
http://YOUR_EC2_PUBLIC_IP:5000
```

Open this in your browser — you should see the CloudVault landing page! ✅

---

### STEP 9 — (Optional) Keep App Running After SSH Closes

```bash
# Install screen
sudo apt install screen -y

# Start a persistent session
screen -S cloudvault

# Run the app inside screen
source venv/bin/activate
export $(grep -v '^#' .env | xargs)
python3 app.py

# Detach (app keeps running): Ctrl+A then D
# Reattach later: screen -r cloudvault
```

---

## 🧪 Test Checklist

```
□ Landing page loads at http://EC2_IP:5000
□ Can register a new user account
□ Can log in and see dashboard
□ Can upload a file → check it appears in S3 bucket
□ Can download a file → pre-signed URL works
□ Can toggle file to Public → share link works without login
□ Can delete a file → removed from S3 and dashboard
□ RDS: Check data in AWS Console → RDS → Query Editor
```

---

## 🛑 Common Issues & Fixes

| Problem | Fix |
|---|---|
| `Connection refused` on port 5000 | Check EC2 Security Group has port 5000 open |
| `psycopg2 error` | Check DATABASE_URL and RDS Security Group allows port 5432 |
| `S3 Access Denied` | Verify IAM Role is attached to EC2 instance |
| `No module named flask` | Run `source venv/bin/activate` first |
| App stops when SSH closes | Use `screen` (Step 9) |
| RDS endpoint not found | Wait 5 min after creation, copy exact endpoint |

---

## 📝 What to Write in Your Report

### PaaS Section (even though you used EC2):
> "In a production deployment, the Flask application would be hosted on AWS Elastic Beanstalk,
> which provides Platform as a Service (PaaS) capabilities including automatic load balancing,
> auto-scaling, health monitoring, and zero-downtime deployments. For this lab simulation,
> the application was deployed directly on an EC2 instance (IaaS) to demonstrate the
> underlying infrastructure management that PaaS abstracts away."

### Service Mapping for Report:
- **IaaS** → EC2 t2.micro: raw virtual machine, we manage OS, runtime, app
- **DBaaS** → RDS PostgreSQL: fully managed DB, AWS handles backups, patching, HA
- **Storage aaS** → S3: object storage, unlimited scale, 99.999999999% durability
- **Security aaS** → IAM Role (no hardcoded keys), Security Groups (firewall), pre-signed URLs

---

## 💰 Cost Estimate (AWS Free Tier)

| Service | Free Tier Limit | Your Usage |
|---|---|---|
| EC2 t2.micro | 750 hrs/month | ~a few hours for demo |
| RDS db.t3.micro | 750 hrs/month | ~a few hours for demo |
| S3 | 5 GB storage | <1 MB for testing |
| Data transfer | 15 GB/month | Minimal |
| **Total cost** | | **$0 (within free tier)** |

---

*CloudVault Mini-Project · Cloud Computing Subject · Python Flask + AWS*
