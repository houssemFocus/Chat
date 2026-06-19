import pexpect
import sys
import time

def run_command_with_password(command, password, ip_address=""):
    print(f"Running: {command}")
    child = pexpect.spawn(command, encoding='utf-8', timeout=1800) # 30 minute timeout
    child.logfile = sys.stdout

    while True:
        i = child.expect(['(?i)password', '(?i)mot de passe', '(?i)are you sure you want to continue connecting', '(?i)verification code', pexpect.EOF, pexpect.TIMEOUT])
        if i == 0 or i == 1:
            child.sendline(password)
        elif i == 2:
            child.sendline('yes')
        elif i == 3:
            code = input(f"\n[!] Enter Verification Code for {ip_address}: ")
            child.sendline(code)
        elif i == 4:
            child.close()
            print(f"\nCommand finished with status: {child.exitstatus}")
            return child.exitstatus
        elif i == 5:
            print("\nCommand timed out!")
            return -1

def main():
    db_ip = "10.5.13.6"
    db_pass = "FOCUSfocus2026*+"
    
    app_ip = "10.5.13.5"
    app_pass = "FOCUSfocus2026*+"
    
    ssh_opts = "-o ControlMaster=auto -o ControlPath=/tmp/ssh_mux_%h_%p_%r -o ControlPersist=10m"

    # 1. App VM Setup (.5)
    print("\n--- Starting App VM Setup ---")
    # First, ensure target directory exists
    run_command_with_password(f"ssh {ssh_opts} uid1833@{app_ip} 'mkdir -p /home/uid1833/chatapp'", app_pass, app_ip)
    
    # Sync files
    rsync_cmd = f"rsync -avz --delete -e \"ssh {ssh_opts}\" --exclude='.git' --exclude='backend/venv' --exclude='backend/miniverse_stores' --exclude='backend/vector_store' --exclude='frontend/node_modules' --exclude='__pycache__' ./ uid1833@{app_ip}:/home/uid1833/chatapp/"
    status = run_command_with_password(rsync_cmd, app_pass, app_ip)
    if status != 0:
        print("Failed to sync files to App VM")
        return
        
    # Run setup
    status = run_command_with_password(f"ssh {ssh_opts} -t uid1833@{app_ip} 'chmod +x /home/uid1833/chatapp/deployment/setup_app_vm.sh && cd /home/uid1833/chatapp && sudo ./deployment/setup_app_vm.sh'", app_pass, app_ip)
    if status != 0:
        print("Failed to execute setup script on App VM")
        return
        
    # 2. DB VM Setup (.6)
    print("\n--- Starting DB VM Setup ---")
    status = run_command_with_password(f"scp {ssh_opts} deployment/setup_db_vm.sh uid1833@{db_ip}:/home/uid1833/", db_pass, db_ip)
    if status != 0:
        print("Failed to copy setup script to DB VM")
        return
        
    status = run_command_with_password(f"ssh {ssh_opts} -t uid1833@{db_ip} 'chmod +x /home/uid1833/setup_db_vm.sh && sudo /home/uid1833/setup_db_vm.sh'", db_pass, db_ip)
    if status != 0:
        print("Failed to execute setup script on DB VM")
        return
        
    print("\n--- Deployment Completed Successfully ---")

if __name__ == "__main__":
    main()
