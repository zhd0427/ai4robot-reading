"""Run only fixed inventory commands on an opt-in SSH compute node."""
import os
from pathlib import Path
import re
import shutil
import subprocess

COMMANDS = {
    "host":"hostname",
    "disk":"df -Pk /",
    "gpu":"nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu --format=csv,noheader",
}

def configured():
    from services.cloud_runtime import is_public
    if is_public():
        return False
    return os.environ.get("AI4ROBOT_SSH_ENABLED") == "1" and bool(os.environ.get("AI4ROBOT_SSH_HOST"))

def probe(runner=subprocess.run):
    if not configured():
        return {"status":"未配置，未连接"}
    host = os.environ.get("AI4ROBOT_SSH_HOST","")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:@[A-Za-z0-9][A-Za-z0-9.-]*)?",host):
        raise ValueError("SSH 主机格式无效")
    ssh = shutil.which("ssh")
    if not ssh:
        return {"status":"未找到 OpenSSH 客户端"}
    base = [ssh,"-F","none","-o","UpdateHostKeys=no","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=5",
            "-o","ClearAllForwardings=yes","-o","ForwardAgent=no","-o","PermitLocalCommand=no",
            "-o","ProxyCommand=none","-o","ProxyJump=none","-o","UserKnownHostsFile="+str(Path.home()/".ssh/known_hosts"),
            "--",host]
    result = {}
    for field, command in COMMANDS.items():
        try:
            ran = runner([*base,command],capture_output=True,text=True,errors="replace",timeout=8,check=False)
            result[field] = ran.stdout.strip()[:4000] if ran.returncode == 0 else "不可用"
        except (OSError, subprocess.TimeoutExpired):
            result[field] = "不可用"
        if field == "host" and result[field] == "不可用":
            return {"status":"未连接，检查主机公钥、凭据或网络"}
    return dict(status="已完成只读探测",**result)
