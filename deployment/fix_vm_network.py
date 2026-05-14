import pexpect
import sys

def run_ssh(ip, password, cmd):
    print(f"\n--- Running on {ip}: {cmd} ---")
    child = pexpect.spawn(f"ssh root@{ip} '{cmd}'", encoding='utf-8', timeout=60)
    child.logfile = sys.stdout
    while True:
        i = child.expect(['(?i)password:', '(?i)are you sure you want to continue connecting', pexpect.EOF, pexpect.TIMEOUT])
        if i == 0:
            child.sendline(password)
        elif i == 1:
            child.sendline('yes')
        elif i == 2:
            child.close()
            return child.exitstatus
        elif i == 3:
            print("\nTimeout!")
            return -1

def main():
    cmd = 'echo "nameserver 8.8.8.8" > /etc/resolv.conf && rm -f /etc/apt/sources.list.d/docker.list && apt-get update && apt-get install -y rsync'
    run_ssh("10.5.13.6", "HrexzMgj5tcVtVAT", cmd)
    run_ssh("10.5.13.5", "EaDuLv4QCgHkttMe", cmd)

if __name__ == "__main__":
    main()
