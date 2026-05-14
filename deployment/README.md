# ChatApp Deployment Documentation

This directory contains all the necessary scripts and configurations to deploy the ChatApp in a distributed environment using two Virtual Machines.

## 🚀 Quick Start (Automated Deployment)

If you are on a machine with access to the project and `pexpect` installed, you can run the automated deployment script:

```bash
python3 deployment/auto_deploy.py
```

This script will:
1. Fix DNS issues on both VMs.
2. Install Docker and Docker Compose.
3. Sync all project files to the Application VM.
4. Launch Database services on the DB VM.
5. Launch Application services on the App VM.

---

## 📁 Directory Structure

| File | Description |
| :--- | :--- |
| `auto_deploy.py` | Python script to automate the entire deployment process via SSH. |
| `docker-compose.db.yml` | Docker Compose file for the Database VM (Postgres, Qdrant). |
| `docker-compose.app.yml` | Docker Compose file for the Application VM (Backend, Frontend, Nginx). |
| `setup_db_vm.sh` | Shell script to prepare and start the Database VM. |
| `setup_app_vm.sh` | Shell script to prepare, build, and start the Application VM. |
| `fix_vm_network.py` | Utility script to fix DNS and install rsync on target VMs. |
| `.env.production` | Environment variables optimized for the production environment. |

---

## 📖 Detailed Documentation

- [Architecture Overview](./docs/ARCHITECTURE.md) - How the system is split across two VMs.
- [Database Services](./docs/DATABASE.md) - Details on PostgreSQL and Qdrant setup.
- [Application Services](./docs/APPLICATION.md) - Details on Backend, Frontend, and Nginx.
- [Network & Security](./docs/NETWORK.md) - Port mappings, DNS, and credential management.

---

## 🌐 Production URLs
- **Frontend/Nginx**: [http://10.5.13.5](http://10.5.13.5)
- **Backend API**: [http://10.5.13.5:11002](http://10.5.13.5:11002)
- **PostgreSQL**: `10.5.13.6:5432`
- **Qdrant**: `10.5.13.6:6333`
