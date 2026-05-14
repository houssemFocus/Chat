# Network & Security

This document outlines the networking requirements and security configuration for the distributed ChatApp deployment.

## 🌐 Network Ports

### Publicly Exposed (App VM - 10.5.13.5)
| Port | Protocol | Service | Description |
| :--- | :--- | :--- | :--- |
| **80** | TCP | HTTP | Main Web Interface |
| **443** | TCP | HTTPS | Secure Web Interface |
| **11002**| TCP | Backend API | Direct access to REST API |
| **11001**| TCP | Websearch | Search service status |

### Internal / Cross-VM (DB VM - 10.5.13.6)
| Port | Protocol | Service | Accessible From |
| :--- | :--- | :--- | :--- |
| **5432** | TCP | PostgreSQL | 10.5.13.5 |
| **6333** | TCP | Qdrant | 10.5.13.5 |

## 🛡️ Security

### Authentication
- **Active Directory**: The app is configured to use AD for user login. Admin users are defined in `.env.production` via `AD_ADMIN_USERS`.
- **Database**: Both Postgres and Qdrant use password authentication.

### VM Credentials
- **App VM**: `root` / `EaDuLv4QCgHkttMe`
- **DB VM**: `root` / `HrexzMgj5tcVtVAT`

### Firewall Configuration (Recommended)
If a firewall (like `ufw` or `iptables`) is active on the **Database VM**, you must allow incoming traffic from the App VM IP:

```bash
# On 10.5.13.6
ufw allow from 10.5.13.5 to any port 5432
ufw allow from 10.5.13.5 to any port 6333
```

## 🛠️ DNS Fix
If the VMs lose internet access for updates or image pulling, ensure that a valid nameserver is present in `/etc/resolv.conf`:
```bash
echo "nameserver 8.8.8.8" > /etc/resolv.conf
```
This is automatically handled by the `fix_vm_network.py` script.
