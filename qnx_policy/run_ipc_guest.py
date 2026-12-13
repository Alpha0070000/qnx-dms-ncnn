"""QNX-native IPC equivalence and protocol fault checks; no source media accessed."""
import argparse
import json
import os
from pathlib import Path
import re
import time
import warnings
warnings.filterwarnings('ignore',message='Blowfish has been deprecated')
import paramiko

p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--perception',action='store_true');a=p.parse_args()
ssh=paramiko.SSHClient();ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('127.0.0.1',2222,username=os.environ['DMS_QNX_USER'],password=os.environ['DMS_QNX_PASSWORD'],look_for_keys=False,allow_agent=False,timeout=10,
    disabled_algorithms={'macs':[m for m in paramiko.Transport._preferred_macs if m!='hmac-sha2-512']})
log=[];folder='qnx-policy-20261214';pid=None;service=None
service_log='service-'+str(time.time_ns())+'.log'
def run(cmd):
    print('$',cmd,flush=True);_,out,err=ssh.exec_command(cmd,timeout=600)
    body=out.read().decode()+err.read().decode();status=out.channel.recv_exit_status()
    print(body,'exit_status='+str(status),flush=True);log.append('$ '+cmd+'\n'+body+'exit_status='+str(status))
    (a.work/'guest-ipc.txt').write_text('\n'.join(log)+'\n',encoding='utf-8')
    if status:raise RuntimeError(cmd)
    return body
try:
    with ssh.open_sftp() as ftp:
        for name in ['policy_service','policy_publish','policy_fault_test','policy_input_test']:
            ftp.put(str(a.work/name),folder+'/'+name);ftp.chmod(folder+'/'+name,0o755)
    run('cd '+folder+' && ./policy_input_test')
    run('cd '+folder+' && ./policy_fault_test ./policy_service')
    _,stdout,stderr=ssh.exec_command('cd '+folder+' && exec ./policy_service --name dms-policy-integration --fifo 11 > '+service_log+' 2>&1')
    service=stdout.channel
    for i in range(100):
        with ssh.open_sftp() as ftp:
            try:body=ftp.open(folder+'/'+service_log).read().decode()
            except OSError:body=''
        if 'ready service=' in body:
            pid=int(re.search(r'pid=(\d+)',body)[1]);break
        if service.exit_status_ready():raise RuntimeError('Service exited: '+body)
        time.sleep(.1)
    if not pid:raise RuntimeError('Service readiness timeout')
    for c in json.loads((a.work/'cases.json').read_text()):
        name=c['name'];run(f'cd {folder} && ./policy_publish {name}.tsv {name}.ipc.jsonl dms-policy-integration')
        with ssh.open_sftp() as ftp:ftp.get(folder+'/'+name+'.ipc.jsonl',str(a.work/(name+'.ipc.jsonl')))
    run(f'cd {folder} && ./policy_publish --json measured52.tsv ../demo-recording-20261213/events.jsonl measured52.json_adapter.jsonl dms-policy-integration')
    with ssh.open_sftp() as ftp:ftp.get(folder+'/measured52.json_adapter.jsonl',str(a.work/'measured52.json_adapter.jsonl'))
    if a.perception:
        fifo='perception-'+str(time.time_ns())+'.fifo'
        run(f'cd {folder} && mkfifo {fifo}')
        _,adapter_out,adapter_err=ssh.exec_command(f'cd {folder} && exec ./policy_publish --json measured52.tsv {fifo} measured52.fifo.jsonl dms-policy-integration',timeout=600)
        run(f'cd {folder} && ../submission-clean-20261210/dms_pipeline ../dms-sequence-validation/RFB-320.param ../dms-sequence-validation/RFB-320.bin ../dms-sequence-validation/pfld-sim.param ../dms-sequence-validation/pfld-sim.bin ../dms-sequence-validation/frames.bgr {fifo} 0.291')
        body=adapter_out.read().decode()+adapter_err.read().decode();status=adapter_out.channel.recv_exit_status()
        print('FIFO publisher:',body,'exit_status='+str(status),flush=True)
        log.append('FIFO publisher: '+body+'exit_status='+str(status))
        (a.work/'guest-ipc.txt').write_text('\n'.join(log)+'\n',encoding='utf-8')
        assert status==0
        with ssh.open_sftp() as ftp:ftp.get(folder+'/measured52.fifo.jsonl',str(a.work/'measured52.fifo.jsonl'))
    run('pidin -p '+str(pid)+' threads')
    run('slog2info -b dms_policy')
finally:
    if pid:
        if service and not service.exit_status_ready():run('kill -TERM '+str(pid))
        if service:
            status=service.recv_exit_status();print('service_exit_status='+str(status));assert status==0
        with ssh.open_sftp() as ftp:ftp.get(folder+'/'+service_log,str(a.work/'service.log'))
    ssh.close()
