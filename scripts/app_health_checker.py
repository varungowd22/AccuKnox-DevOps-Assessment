import sys,urllib.request
url=sys.argv[1] if len(sys.argv)>1 else "http://localhost:4499"
try:
 print(urllib.request.urlopen(url,timeout=5).status,"up")
except Exception as e: print("down",e)
