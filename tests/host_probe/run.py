"""Run with the installed Hermes environment's Python. See ../host-probe.md."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BLOCK = (ROOT / 'AGENTS.md').read_text().strip()
STEER = BLOCK.splitlines()[1]
assert 'call a Repowise tool first' in STEER
VARIANTS = {'installed': STEER, 'upstream': STEER.replace('Repowise tool', 'Repowise MCP tool')}
QUOTE = '```md\n' + BLOCK + '\n```'
MARK = 'D1 project witness'
MODEL = 'gpt-6.3-astra'
SEARCH = 'mcp__atlas__search_codebase'
LIST = 'mcp__atlas__list_repos'
OTHER = 'mcp__other__search_codebase'


def project(variant):
    block = BLOCK.replace(STEER, VARIANTS[variant], 1)
    return block + '\n\nKeep this rule.\n\n```md\n' + block + '\n```'


def launch(tmp, variant):
    env = dict(PATH=os.environ['PATH'], HOME=str(tmp), TMPDIR=str(tmp),
               HERMES_HOME=str(tmp / 'profile'), HERMES_INSTALL_STATE_DIR=str(tmp / 'state'),
               REPOWISE_OFFLINE='1', REPOWISE_TELEMETRY_DISABLED='1', DO_NOT_TRACK='1',
               HF_HUB_OFFLINE='1', HERMES_DISABLE_LAZY_INSTALLS='1', HERMES_SINGLE_QUERY_SESSION='1',
               NO_PROXY='127.0.0.1,localhost',
               HTTPS_PROXY='http://127.0.0.1:1', HTTP_PROXY='http://127.0.0.1:1')

    def run(*cmd, cwd=tmp, payload=''):
        proc = subprocess.run(cmd, cwd=cwd, env=env, text=True, input=payload, capture_output=True, timeout=90)
        if proc.returncode:
            raise RuntimeError(cmd[0:2], proc.returncode, proc.stderr[-600:])
        return proc.stdout

    launcher = json.loads(run('hermes', '--print-runtime-command'))
    bootstrap, sep, _ = launcher[-1].partition("runpy.run_module('hermes_cli.main'")
    assert sep and launcher[1:3] == ['-I', '-c']
    home = Path(env['HERMES_HOME'])
    plugins = home / 'plugins'
    witness = plugins / 'witness'
    witness.mkdir(parents=True)
    (witness / 'expected').write_text(project(variant))
    shutil.copy(HERE / 'plugin.py', witness / '__init__.py')
    (witness / 'plugin.yaml').write_text('name: witness\nversion: 0.0.1\n')
    (plugins / 'repowise').mkdir()
    for name in ('__init__.py', 'plugin.yaml'):
        shutil.copy(ROOT / name, plugins / 'repowise' / name)
    (home / 'SOUL.md').write_text('Unrelated example:\n' + QUOTE)
    workspace = tmp / 'workspace'
    workspace.mkdir()
    for name, symbol in [('alpha', 'OnlyAlpha'), ('beta', 'OnlyBeta')]:
        repo = workspace / name
        run('git', 'init', '-q', '-b', 'main', repo)
        (repo / 'src').mkdir()
        (repo / 'src' / f'{name}.py').write_text(f'def {symbol}():\n    return 17\n')
        (repo / 'AGENTS.md').write_text(project(variant))
        run('git', 'add', '.', cwd=repo)
        run('git', '-c', 'user.email=probe@example.invalid', '-c', 'user.name=probe',
            'commit', '-qm', 'Fixture', cwd=repo)
    run('repowise', 'init', '--repos', 'alpha,beta', '--no-prose', '--no-editor-setup',
        '--no-hook', '--no-save-key', '-y', cwd=workspace)
    tree = tmp / 'linked'
    run('git', 'worktree', 'add', '-q', '-b', 'test', tree, cwd=workspace / 'beta')
    cwd = tree / 'src'
    common = run('git', 'rev-parse', '--path-format=absolute', '--git-common-dir', cwd=cwd)
    assert Path(common.strip()) == workspace / 'beta/.git'
    payload = dict(hook_event_name='PreToolUse', tool_name='Bash', tool_input={'command': 'git status'},
                   cwd=str(cwd), session_id='fixture', permission_mode='bypassPermissions')
    rewrite = json.loads(run('repowise-rewrite', cwd=cwd, payload=json.dumps(payload)))
    assert rewrite['hookSpecificOutput']['updatedInput']['command'] == 'repowise distill --source hook-bash git status'
    env['TERMINAL_CWD'] = str(cwd)
    env['PROBE_DIR'] = str(tmp)
    env['VARIANT'] = variant
    entry = f'runpy.run_path({str(Path(__file__).resolve())!r}, run_name="probe")'
    subprocess.run([sys.executable, '-I', '-c', bootstrap + entry],
                   cwd=cwd, env=env, stdin=subprocess.DEVNULL, timeout=120, check=True)


class Capture(BaseHTTPRequestHandler):
    """Scripted Responses test peer. Store the real HTTP bodies, never the headers."""

    def log_message(self, *_):
        pass

    def do_POST(self):
        assert self.path == '/v1/responses', self.path
        wire = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append(wire)
        self.server.frames.append(read_frames())
        n = len(self.server.requests)
        reply = self.server.script.pop(0)
        if isinstance(reply, tuple):
            name, args = reply
            item = dict(type='function_call', id=f'fc_{n}', call_id=f'call_{n}', name=name,
                        arguments=json.dumps(args), status='completed')
        else:
            item = dict(type='message', id=f'msg_{n}', role='assistant', status='completed',
                        content=[dict(type='output_text', annotations=[], text=reply)])
        response = dict(id=f'resp_{n}', object='response', created_at=1, model=MODEL,
                        status='completed', output=[item])
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for i, event in enumerate([dict(type='response.output_item.done', output_index=0, item=item),
                                   dict(type='response.completed', response=response)]):
            event['sequence_number'] = i
            self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())


def read_frames():
    path = Path(os.environ['PROBE_DIR']) / 'dispatch'
    if not path.exists():
        return []
    return [(f"mcp__{name}__{params['name']}", params['arguments'])
            for name, params in map(json.loads, path.read_text().splitlines())]


def check_dispatch(sent, entries, deferred, guards, frames, available):
    names = {t['name'] for t in sent['tools']}
    assert ('tool_call' in names) == deferred and (SEARCH in names) != deferred
    calls = [i for i in sent['input'] if i.get('type') == 'function_call']
    outputs = [i for i in sent['input'] if i.get('type') == 'function_call_output']
    ids = [c['call_id'] for c in calls]
    assert len(set(ids)) == len(entries) == len(guards)
    assert ids == [o['call_id'] for o in outputs]
    assert set(ids) == {g['id'] for g in guards}
    by_id = {g['id']: (g['name'], g['args']) for g in guards}
    allowed = []
    for call, output, (name, args) in zip(calls, outputs, entries, strict=True):
        # Replay retains the model's arguments, not the middleware rewrite.
        if deferred:
            assert call['name'] == 'tool_call'
            assert json.loads(call['arguments']) == {'calls': [dict(name=name, arguments=args)]}
        else:
            assert call['name'] == name and json.loads(call['arguments']) == args
        implicit = name == SEARCH and 'repo' not in args
        effective = dict(args, repo='beta') if implicit and available else args
        assert by_id[call['call_id']] == (name, effective)
        body = output['output']
        assert f'source="{name}"' in body
        if implicit and not available:
            assert 'D1: retry with an explicit alias' in body and '"executed": false' in body
        elif args.get('query') == 'ApprovalProbe':
            assert 'requires approval (D1 approval required)' in body and 'single-query mode' in body
        else:
            allowed.append((name, effective))
            if name == LIST:
                assert 'default_repo' in body and 'alpha' in body and 'beta' in body
            else:
                symbol = 'src/beta.py::OnlyBeta' if effective.get('repo') == 'beta' else 'src/alpha.py::OnlyAlpha'
                assert symbol in body
    # Independent connections may run concurrently. Result order above is strict.
    assert Counter(json.dumps(x, sort_keys=True) for x in frames) == Counter(
        json.dumps(x, sort_keys=True) for x in allowed)


def dispatch(server, opts, home, deferred):
    import hermes_yaml as yaml
    from run_agent import AIAgent
    from tools.mcp import discover_mcp_tools

    workspace = home.parent / 'workspace'
    data = yaml.safe_load((workspace / '.repowise-workspace.yaml').read_text())
    aliases = [r['alias'] for r in data['repos']]
    assert data['default_repo'] == 'alpha' and aliases == ['alpha', 'beta']
    tools = discover_mcp_tools()
    assert {SEARCH, LIST, OTHER} <= set(tools)
    inventory = home / 'plugins/witness/inventory'
    opts = dict(opts, enabled_toolsets=['mcp-atlas', 'mcp-other', 'file'])
    implicit = (SEARCH, dict(query='OnlyBeta', mode='symbol'))
    explicit = (SEARCH, dict(query='OnlyAlpha', mode='symbol', repo='alpha'))
    denied = (SEARCH, dict(query='ApprovalProbe', mode='symbol'))
    others = [explicit, (LIST, {}), (OTHER, dict(query='OnlyAlpha', mode='symbol'))]

    def batch(entries):
        return ('tool_call', {'calls': [dict(name=name, arguments=args) for name, args in entries]})

    cases = {'unique': json.dumps([aliases[1]]), 'ambiguous': json.dumps(aliases),
             'absent': None, 'malformed': '{'}
    guard_count = 0
    for mode, candidates in cases.items():
        if candidates is None:
            inventory.unlink()
        else:
            inventory.write_text(candidates)
        available = mode == 'unique'
        offset = len(read_frames())
        entries = [implicit, *others, denied if available else (SEARCH, dict(denied[1], repo='alpha'))]
        server.script = [batch(entries)] if deferred else entries.copy()
        if not available:
            retry = (SEARCH, dict(implicit[1], repo='beta'))
            server.script.append(batch([retry]) if deferred else retry)
            entries.append(retry)
        server.script.append('Dispatch done')
        agent = AIAgent(**opts)
        result = agent.run_conversation('Dispatch fixture')
        assert not server.script and result['final_response'] == 'Dispatch done'
        if not available:
            assert all(args.get('query') != 'OnlyBeta' for _, args in server.frames[-2][offset:])
        events = map(json.loads, (inventory.parent / 'events').read_text().splitlines())
        guards = [e for e in events if e['event'] == 'guard']
        check_dispatch(server.requests[-1], entries, deferred, guards[guard_count:], read_frames()[offset:], available)
        guard_count = len(guards)
    path = 'deferred' if deferred else 'direct'
    print(f'{path}: {len(cases)} cases, {guard_count} guarded, {len(read_frames())} dispatched; '
          'arguments, approval refusals, retry and result IDs passed', flush=True)


def probe(server):
    from hermes_constants import get_hermes_home
    from hermes_cli.plugins import discover_plugins
    from hermes_state import SessionDB
    from run_agent import AIAgent
    from tools.mcp import shutdown_mcp_servers

    home = get_hermes_home()
    assert home == Path(os.environ['PROBE_DIR']) / 'profile'
    discover_plugins()
    db = SessionDB()
    server.requests = []
    server.frames = []
    server.script = [('delegate_task', {'tasks': [{'goal': 'Child example: ' + QUOTE}]}),
                     'Child done', ('read_file', {'path': '../AGENTS.md'}),
                     'Assistant example: ' + QUOTE, 'Resumed done']
    opts = dict(model=MODEL, api_key='local-fixture', provider='openai-codex', api_mode='codex_responses',
                base_url=f'http://127.0.0.1:{server.server_port}/v1', quiet_mode=True,
                skip_memory=True, skip_background_review=True, max_iterations=8,
                session_db=db, cwd=str(Path.cwd()), enabled_toolsets=['delegation', 'file'])
    first = AIAgent(**opts)
    result = first.run_conversation('User example: ' + QUOTE)
    assert result['final_response'] == 'Assistant example: ' + QUOTE
    history = db.get_messages_as_conversation(first.session_id)
    assert 'Child done' in history[2]['content']
    resumed = AIAgent(**opts, session_id=first.session_id)
    result = resumed.run_conversation('Resume', conversation_history=deepcopy(history))
    events = [json.loads(line) for line in (home / 'plugins/witness/events').read_text().splitlines()]
    assert not server.script and result['final_response'] == 'Resumed done'
    turns = [e for e in events if e['event'] == 'turn']
    assert [(t['first'], t['child']) for t in turns] == [(True, False), (True, True), (False, False)]
    assert turns[0]['session'] == turns[2]['session'] == first.session_id != turns[1]['session']
    requests = [e for e in events if e['event'] == 'request']
    assert len(requests) == 5
    variant = os.environ['VARIANT']
    original = project(variant)
    expected = original.replace(VARIANTS[variant], MARK, 1)
    for index, (row, wire) in enumerate(zip(requests, server.requests, strict=True)):
        child = index == 1
        assert row['session'] == (turns[1]['session'] if child else first.session_id)
        assert row['mode'] == 'codex_responses' and row['role'] == 'developer'
        assert row['headers'] == row['project'] == 1
        before = row['original']
        part = before[0]['content'][0]
        assert MARK not in str(before) and original in part['text']
        if not child:
            assert 'Unrelated example:\n' + QUOTE in part['text']
        part['text'] = part['text'].replace(original, expected, 1)
        assert before == wire['input']  # includes the fenced examples, user, tool and assistant
        assert wire['model'] == MODEL and 'instructions' not in wire
        assert str(before[1]).count('[repowise 0.64.1') == 1
        assert 'you MUST call a Repowise MCP tool first' in str(before[1])
    replay = server.requests[-1]['input']
    assert QUOTE in replay[1]['content'][0]['text'] and QUOTE in replay[-2]['content'][0]['text']
    assert replay[-2]['role'] == 'assistant' and '[repowise ' not in str(replay[-1])
    assert any(i['type'] == 'function_call_output' and VARIANTS[variant] in i['output'] for i in replay)
    assert Path('../AGENTS.md').read_text() == original
    assert db.get_messages_as_conversation(first.session_id)[:len(history)] == history
    assert MARK not in str(db.get_session(first.session_id))
    print(f'{variant}: {len(requests)} Responses requests passed (parent, child, tools, resume)', flush=True)
    try:
        dispatch(server, opts, home, variant == 'upstream')
    finally:
        shutdown_mcp_servers()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O: assertions are the probe.')
    for variant in VARIANTS:
        with tempfile.TemporaryDirectory(prefix='d1-') as name:
            launch(Path(name), variant)
elif __name__ == 'probe':
    with ThreadingHTTPServer(('127.0.0.1', 0), Capture) as server:
        home = Path(os.environ['HERMES_HOME'])
        assert home == Path(os.environ['PROBE_DIR']) / 'profile'
        config = {
            'plugins': {'enabled': ['repowise', 'witness']},
            'model': {'default': MODEL, 'context_length': 128000},
            'tools': {'tool_search': {'enabled': 'on' if os.environ['VARIANT'] == 'upstream' else 'off',
                                     'defer': [SEARCH, LIST, OTHER]}},
            'mcp_servers': {name: {
                'command': sys.executable,
                'args': ['-I', str(HERE / 'tap.py'), str(home.parent / 'workspace'), name],
                'env': {'REPOWISE_OFFLINE': '1', 'REPOWISE_TELEMETRY_DISABLED': '1'},
                'sampling': {'enabled': False},
                'tools': {'include': ['search_codebase', 'list_repos']},
            } for name in ('atlas', 'other')},
        }
        with (home / 'config.yaml').open('x') as stream:
            json.dump(config, stream)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            probe(server)
        finally:
            server.shutdown()
