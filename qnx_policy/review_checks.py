"""Synthetic CLI regression checks. No datasets, labels or model inference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--executable',type=Path);p.add_argument('--guest',action='store_true');a=p.parse_args()
source=(a.work/'measured52.tsv').read_bytes();checks=[]
def digest(data):return hashlib.sha256(data).hexdigest()
if a.guest:
    import paramiko
    ssh=paramiko.SSHClient();ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect('127.0.0.1',2222,username=os.environ['DMS_QNX_USER'],password=os.environ['DMS_QNX_PASSWORD'],look_for_keys=False,allow_agent=False,timeout=10,
        disabled_algorithms={'macs':[m for m in paramiko.Transport._preferred_macs if m!='hmac-sha2-512']})
    folder='qnx-policy-20261214';ftp=ssh.open_sftp()
    def write(name,data):
        with ftp.open(folder+'/'+name,'wb') as f:f.write(data)
    def read(name):
        with ftp.open(folder+'/'+name,'rb') as f:return f.read()
    def run(args):
        import shlex
        _,out,err=ssh.exec_command('cd '+folder+' && '+' '.join(shlex.quote(x) for x in args));body=out.read().decode()+err.read().decode();return out.channel.recv_exit_status(),body
    exe='./policy_replay'
else:
    def write(name,data):(a.work/name).write_bytes(data)
    def read(name):return (a.work/name).read_bytes()
    def run(args):
        result=subprocess.run(args,cwd=a.work,capture_output=True,text=True);return result.returncode,result.stdout+result.stderr
    exe=str(a.executable.resolve())
try:
    write('review-source.tsv',source)
    for label,command in [('same_path',[exe,'review-source.tsv','review-source.tsv'])]:
        status,body=run(command);assert status!=0 and digest(read('review-source.tsv'))==digest(source),(label,status,body)
        checks.append(dict(check=label,status='PASS',output=body.strip()))
    if a.guest:
        status,_=run(['ln','-f','review-source.tsv','review-hardlink.tsv']);assert status==0
        status,body=run([exe,'review-source.tsv','review-hardlink.tsv']);assert status!=0 and read('review-source.tsv')==source
        checks.append(dict(check='hardlink_alias',status='PASS',output=body.strip()))
        status,body=run(['./policy_publish','review-source.tsv','review-source.tsv']);assert status!=0 and read('review-source.tsv')==source
        checks.append(dict(check='publisher_same_config',status='PASS',output=body.strip()))
        sample=b'{"frame":0,"timestamp_s":0,"eye_state":"open","blink_count":0,"head_move":1}\n'
        write('review-source.jsonl',sample)
        status,body=run(['./policy_publish','--json','review-source.tsv','review-source.jsonl','review-source.jsonl']);assert status!=0 and read('review-source.jsonl')==sample
        checks.append(dict(check='publisher_same_JSON',status='PASS',output=body.strip()))
    for token in [b'x',b'9999999999999999999999999999999999999999']:
        write('review-bad.tsv',source+token)
        status,body=run([exe,'review-bad.tsv','review-bad-output.jsonl']);assert status!=0,(token,status)
        checks.append(dict(check='malformed_EOF_'+token.decode(),status='PASS',output=body.strip()))
    (a.work/('review-cli.guest.json' if a.guest else 'review-cli.host.json')).write_text(json.dumps(checks,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(checks,indent=2))
finally:
    if a.guest:ftp.close();ssh.close()
