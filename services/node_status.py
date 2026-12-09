"""Local, read-only status. No remote commands."""
import os,platform,shutil,socket
from pathlib import Path

def local_status():
    disk=shutil.disk_usage(Path.home())
    return {'hostname':socket.gethostname(),'platform':platform.platform(),'cpu_count':os.cpu_count(),'disk_total':disk.total,'disk_free':disk.free,'remote':'未配置，未连接'}
