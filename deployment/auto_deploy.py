import pexpect
import sys
import time

def run_command_with_password(command, password):
    print(f"Running: {command}")
    child = pexpect.spawn(command, encoding='utf-8', timeout=1800) # 30 minute timeout
    child.logfile = sys.stdout

    while True:
        i = child.expect(['(?i)password:', '(?i)are you sure you want to continue connecting', pexpect.EOF, pexpect.TIMEOUT])
        if i == 0:
            child.sendline(password)
        elif i == 1:
            child.sendline('yes')
        elif i == 2:
            child.close()
            print(f"\nCommand finished with status: {child.exitstatus}")
            return child.exitstatus
        elif i == 3:
            print("\nCommand timed out!")
            return -1

def main():
    db_ip = "10.5.13.6"
    db_pass = "HrexzMgj5tcVtVAT"
    
    app_ip = "10.5.13.5"
    app_pass = "EaDuLv4QCgHkttMe"
    
    # 1. DB VM Setup
    print("\n--- Starting DB VM Setup ---")
    status = run_command_with_password(f"scp deployment/setup_db_vm.sh root@{db_ip}:/root/", db_pass)
    if status != 0:
        print("Failed to copy setup script to DB VM")
        return
        
    status = run_command_with_password(f"ssh root@{db_ip} 'chmod +x /root/setup_db_vm.sh && /root/setup_db_vm.sh'", db_pass)
    if status != 0:
        print("Failed to execute setup script on DB VM")
        return
        
    # 2. App VM Setup
    print("\n--- Starting App VM Setup ---")
    # First, ensure target directory exists
    run_command_with_password(f"ssh root@{app_ip} 'mkdir -p /root/chatapp'", app_pass)
    
    # Sync files
    rsync_cmd = f"rsync -avz --delete --exclude='.git' --exclude='backend/venv' --exclude='backend/miniverse_stores' --exclude='backend/vector_store' --exclude='frontend/node_modules' --exclude='__pycache__' ./ root@{app_ip}:/root/chatapp/"
    status = run_command_with_password(rsync_cmd, app_pass)
    if status != 0:
        print("Failed to sync files to App VM")
        return
        
    # Run setup
    status = run_command_with_password(f"ssh root@{app_ip} 'chmod +x /root/chatapp/deployment/setup_app_vm.sh && cd /root/chatapp && ./deployment/setup_app_vm.sh'", app_pass)
    if status != 0:
        print("Failed to execute setup script on App VM")
        return
        
    print("\n--- Deployment Completed Successfully ---")

if __name__ == "__main__":
    main()
