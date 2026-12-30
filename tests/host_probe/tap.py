"""Record fixture tools/call frames on the way into the real stdio server."""

import json
import subprocess
import sys
from pathlib import Path

workspace, server = sys.argv[1:]
with subprocess.Popen(['repowise', 'mcp', workspace, '--transport', 'stdio'], stdin=subprocess.PIPE) as child:
    with child.stdin:
        for frame in sys.stdin.buffer:
            request = json.loads(frame)
            if request.get('method') == 'tools/call':
                with (Path(workspace).parent / 'dispatch').open('a') as log:
                    print(json.dumps([server, request['params']]), file=log)
            child.stdin.write(frame)
            child.stdin.flush()
