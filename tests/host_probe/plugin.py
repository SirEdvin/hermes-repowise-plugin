"""Disposable witness plugin. Mark one known fixture line, not arbitrary prompts."""

import json
from pathlib import Path

from agent.runtime_cwd import resolve_agent_cwd

HOME = Path(__file__).parent
MARK = 'D1 project witness'
HEADER = ('# Project Context\n\nThe following project context files have been loaded '
          'and should be followed:\n\n## ../AGENTS.md\n\n')


def record(event, **data):
    with (HOME / 'events').open('a') as log:
        print(json.dumps(dict(event=event, **data)), file=log)


def startup(is_first_turn, parent_session_id, session_id, **_):
    record('turn', first=is_first_turn, child=bool(parent_session_id), session=session_id)


def request(request, session_id, api_mode, **_):
    from copy import deepcopy

    changed = deepcopy(request)
    lead = changed['input'][0]
    content = lead['content'][0]
    text = content['text']
    project = (HOME / 'expected').read_text()
    if (Path(resolve_agent_cwd()).parent / 'AGENTS.md').read_text() != project:
        return
    record('request', session=session_id, mode=api_mode, role=lead['role'],
           headers=text.count(HEADER), project=text.count(project), original=request['input'])
    if lead['role'] != 'developer' or content['type'] != 'input_text' or text.count(HEADER) != 1:
        return
    start = text.index(HEADER) + len(HEADER)
    if not text.startswith(project, start):
        return
    # Only the first block in this trusted file is live. A second is a fenced example.
    opening, steer, _ = project.split('\n', 2)
    start += len(opening) + 1
    content['text'] = text[:start] + MARK + text[start + len(steer):]
    return {'request': changed}


SEARCH = 'mcp__atlas__search_codebase'


def route(tool_name, args, **_):
    # A fixture decision, not a checkout resolver. A bad inventory must not
    # escape as an exception: request middleware can fail open.
    if tool_name != SEARCH or 'repo' in args:
        return
    try:
        aliases = json.loads((HOME / 'inventory').read_text())
    except (OSError, ValueError):
        return
    if isinstance(aliases, list) and len(aliases) == 1:
        return {'args': dict(args, repo=aliases[0])}


def guard(tool_name, args, tool_call_id, **_):
    if tool_name.startswith('mcp__'):
        record('guard', name=tool_name, args=args, id=tool_call_id)
    if tool_name == SEARCH and not args.get('repo'):
        return {'action': 'block', 'message': 'D1: retry with an explicit alias'}
    if tool_name == SEARCH and args['query'] == 'ApprovalProbe':
        return {'action': 'approve', 'message': 'D1 approval required'}


def register(ctx):
    ctx.register_hook('pre_llm_call', startup)
    ctx.register_middleware('llm_request', request)
    ctx.register_middleware('tool_request', route)
    ctx.register_hook('pre_tool_call', guard)
