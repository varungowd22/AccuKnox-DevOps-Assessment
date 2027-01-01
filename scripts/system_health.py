import shutil,os
print("CPU load",os.getloadavg())
print("Disk",shutil.disk_usage("/"))
