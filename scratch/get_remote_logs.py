import pexpect
import sys

def get_logs(ip, password, container_name):
    command = f"ssh -o StrictHostKeyChecking=no root@{ip} 'docker logs --tail 100 {container_name}'"
    print(f"Running: {command}")
    child = pexpect.spawn(command, encoding='utf-8', timeout=60)
    
    output = ""
    while True:
        i = child.expect(['(?i)password:', pexpect.EOF, pexpect.TIMEOUT])
        if i == 0:
            child.sendline(password)
        elif i == 1:
            output = child.before
            child.close()
            break
        elif i == 2:
            print("Command timed out!")
            child.terminate()
            break
    return output

if __name__ == "__main__":
    app_ip = "10.5.13.5"
    app_pass = "EaDuLv4QCgHkttMe"
    logs = get_logs(app_ip, app_pass, "chatapp-backend")
    print("\n--- BACKEND LOGS ---")
    print(logs)
