#!/usr/bin/env python3
"""Forward the real augment output unchanged; retain only fixture startup text."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

payload = sys.stdin.buffer.read()
event = json.loads(payload)['hook_event_name']
if event == 'SessionStart' and os.environ.get('PROBE_SILENT'):
    if os.environ['PROBE_SILENT'] == 'timeout':
        time.sleep(20)
    sys.exit(0)
reply = subprocess.run([os.environ['AUGMENT']], input=payload, stdout=subprocess.PIPE, check=False)
if event in ('SessionStart', 'SubagentStart') and reply.stdout.strip():
    value = json.loads(reply.stdout)['hookSpecificOutput']['additionalContext']
    (Path(os.environ['PROBE_DIR']) / event).write_text(value)
sys.stdout.buffer.write(reply.stdout)
sys.exit(reply.returncode)
