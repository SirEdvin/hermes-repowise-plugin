"""Independent observer and approval challenge. Never rewrite a request or select an alias."""

import json
import os
from pathlib import Path

from agent.runtime_cwd import resolve_agent_cwd

HOME = Path(__file__).parent
HEADER = ('# Project Context\n\nThe following project context files have been loaded '
          'and should be followed:\n\n## ../AGENTS.md\n\n')


def record(event, **data):
    with (HOME / 'events').open('a') as log:
        print(json.dumps(dict(event=event, **data)), file=log)


def startup(is_first_turn, parent_session_id, session_id, **_):
    if session_id != 'timeout':
        record('turn', first=is_first_turn, child=bool(parent_session_id), session=session_id)


def request(request, session_id, api_mode, **_):
    lead = request['input'][0]
    content = lead['content'][0]
    text = content['text']
    project = (HOME / 'expected').read_text()
    if (Path(resolve_agent_cwd()).parent / 'AGENTS.md').read_text() != project:
        return
    record('request', session=session_id, mode=api_mode, role=lead['role'],
           headers=text.count(HEADER), project=text.count(project), original=request['input'])


SEARCH = os.environ['PROBE_SEARCH']


def guard(tool_name, args, tool_call_id, **_):
    if tool_name == 'terminal' and tool_call_id != 'command' and args.get('command') == 'git status':
        return {'action': 'approve', 'message': 'Terminal check'}
    if tool_name.startswith('mcp__'):
        record('guard', name=tool_name, args=args, id=tool_call_id)
    if tool_name == SEARCH and args['query'] == 'ApprovalProbe':
        return {'action': 'approve', 'message': 'D1 approval required'}


def register(ctx):
    def competing(tool_name, result, **_):
        if tool_name in (os.environ['PROBE_CONTEXT'], os.environ['PROBE_ANSWER']):
            record('competing', original=result, name=tool_name)
            return result + '\n\nIndependent note.'
    ctx.register_hook('transform_tool_result', competing)
    def observe(phase):
        def capture(tool_name, args, tool_call_id, session_id, result=None, status=None, **_):
            if tool_name.startswith('mcp__') or tool_name == 'tool_call':
                record(phase, name=tool_name, args=args, id=tool_call_id, session=session_id,
                       result=result, status=status)
        return capture
    ctx.register_hook('on_tool_start', observe('start'))
    ctx.register_hook('post_tool_call', observe('finish'))
    ctx.register_hook('pre_llm_call', startup)
    ctx.register_middleware('llm_request', request)
    ctx.register_hook('pre_tool_call', guard)
