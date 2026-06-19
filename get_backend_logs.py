import pexpect
import sys

child = pexpect.spawn("ssh -o StrictHostKeyChecking=no root@10.5.13.5 'cd /root/chatapp && docker logs chatapp-backend --tail 1000'", encoding='utf-8')
i = child.expect(['(?i)password:', '(?i)are you sure you want to continue connecting', pexpect.EOF, pexpect.TIMEOUT])
if i == 0:
    child.sendline('EaDuLv4QCgHkttMe')
elif i == 1:
    child.sendline('yes')
    child.expect(['(?i)password:'])
    child.sendline('EaDuLv4QCgHkttMe')
print(child.read())
