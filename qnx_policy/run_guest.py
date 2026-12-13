"""Upload only retained/synthetic policy vectors and run QNX equivalence checks.

Guest credentials come from environment variables, never from repository files.
"""
import argparse
import json
import os
from pathlib import Path
import time
import warnings
warnings.filterwarnings('ignore',message='Blowfish has been deprecated')
import paramiko

p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);a=p.parse_args()
user=os.environ['DMS_QNX_USER'];password=os.environ['DMS_QNX_PASSWORD']
ssh=paramiko.SSHClient();ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
for i in range(20):
    try:
        ssh.connect('127.0.0.1',2222,username=user,password=password,look_for_keys=False,allow_agent=False,timeout=3,
            disabled_algorithms={'macs':[m for m in paramiko.Transport._preferred_macs if m!='hmac-sha2-512']})
        break
    except Exception:
        if i==19:raise
        time.sleep(1)
log=[]
def run(cmd):
    print('$',cmd,flush=True)
    _,out,err=ssh.exec_command(cmd,timeout=30)
    body=out.read().decode()+err.read().decode();status=out.channel.recv_exit_status()
    print(body, 'exit_status='+str(status),flush=True)
    log.append('$ '+cmd+'\n'+body+'exit_status='+str(status))
    (a.work/'guest-replay.txt').write_text('\n'.join(log)+'\n',encoding='utf-8')
    if status:raise RuntimeError(cmd)
    return body
try:
    run('uname -a');run('mkdir -p qnx-policy-20261214')
    with ssh.open_sftp() as ftp:
        ftp.put(str(a.work/'policy_replay'),'qnx-policy-20261214/policy_replay');ftp.chmod('qnx-policy-20261214/policy_replay',0o755)
        for c in json.loads((a.work/'cases.json').read_text()):ftp.put(str(a.work/(c['name']+'.tsv')),'qnx-policy-20261214/'+c['name']+'.tsv')
    for c in json.loads((a.work/'cases.json').read_text()):
        name=c['name'];run(f'cd qnx-policy-20261214 && ./policy_replay {name}.tsv {name}.qnx.jsonl')
        with ssh.open_sftp() as ftp:ftp.get('qnx-policy-20261214/'+name+'.qnx.jsonl',str(a.work/(name+'.qnx.jsonl')))
finally:ssh.close()
