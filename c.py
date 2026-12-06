"""One tool call through the bridge. Usage: c.py TOOL [json_args] | c.py --tools | c.py --schema NAME"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I leaves the script's folder out
from autopilot import config  # noqa: E402

B = config.BRIDGE_URL
sys.stdout.reconfigure(encoding="utf-8")
if len(sys.argv) < 2:
    print(__doc__)
elif sys.argv[1] == "--tools":
    print(urllib.request.urlopen(B + "/tools").read().decode())
elif sys.argv[1] == "--schema":
    print(urllib.request.urlopen(B + "/schema?name=" + sys.argv[2]).read().decode())
else:
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    req = urllib.request.Request(B + "/call", data=json.dumps({"tool": sys.argv[1], "args": args}).encode(),
                                 headers={"Content-Type": "application/json"})
    print(urllib.request.urlopen(req, timeout=config.CALL_TIMEOUT).read().decode())
