import json, os, subprocess, unittest
from unittest.mock import patch
import transport as t

TOOLS = [{'type':'function','function':{'name':'toy_lookup','parameters':{'type':'object','properties':{'color':{'enum':['blue']}},'required':['color'],'additionalProperties':False}}}]
MSG = [{'role':'user','content':'Call toy_lookup once with color blue. After getting the result reply with only its value.'}]


def ok(text, **kw):
    """A completed run: exit 0, status completed."""
    return t.Result(text=text, status='completed', exit=0, code=None, message=None,
                    usage=kw.get('usage'), url=kw.get('url'))


def ndjson(*events):
    return b'\n'.join(json.dumps(e).encode() for e in events) + b'\n'


class Tests(unittest.TestCase):
    @patch('transport._run')
    def test_replay(self, run):
        call = dict(role='assistant', tool_calls=[dict(id='one')])
        result = dict(role='tool', tool_call_id='one', content='ok')
        for history in ([result], [call], [call,result,result], [call,result,call,result]):
            with self.assertRaises(ValueError):
                t.complete('light', MSG+history, TOOLS)
        run.assert_not_called()

    @patch('transport._run')
    def test_protocol(self, run):
        raw = '{"arguments":{"color":"blue"},"tool":"toy_lookup"}'
        run.return_value = ok(raw)
        msg = t.complete('light', MSG, TOOLS, 'low')['choices'][0]['message']
        call, = msg['tool_calls']
        self.assertEqual(json.loads(call['function']['arguments']), {'color':'blue'})
        result = dict(role='tool', tool_call_id=call['id'], content='PINE837')
        for reply in ['PINE837', '{"answer":{"x":1}}', 'How to use a tool?']:
            run.return_value = ok(reply)
            choice = t.complete('light', MSG+[msg,result], TOOLS)['choices'][0]
            self.assertEqual(choice['message']['content'], reply)
            self.assertIn(b'PINE837', run.call_args.args[1])
        for mixed in ['private '+raw, raw+' private', '```json\n'+raw+'\n```', raw+raw]:
            run.return_value = ok(mixed)
            choice = t.complete('light', MSG, TOOLS)['choices'][0]
            self.assertEqual(choice['finish_reason'], 'stop')
            self.assertNotIn('toy_lookup', str(choice))
            self.assertNotIn('private', str(choice))
        for invalid in [raw[:-1], '{"tool":"toy_lookup"}', raw.replace('"blue"', 'NaN')]:
            run.return_value = ok(invalid)
            with self.assertRaises(t.TransportError):
                t.complete('light', MSG, TOOLS)

    @patch('transport.subprocess.run')
    def test_invalid_calls(self, run):
        for raw in [b'{"tool":"other","arguments":{}}', b'{"tool":"toy_lookup","arguments":[]}',
                    b'{"tool":"toy_lookup","arguments":{"color":"red"}}',
                    b'{"tool":"toy_lookup","arguments":{},"arguments":{"color":"blue"}}']:
            run.return_value = subprocess.CompletedProcess([], 0, ndjson(
                {"type": "item.completed", "item": {"kind": "answer_markdown", "markdown": raw.decode()}}))
            with self.assertRaises(t.TransportError):
                t.complete('light', MSG, TOOLS)

    @patch('transport._auth_detail', return_value='Sign-in not confirmed.')
    @patch('transport.subprocess.run')
    def test_errors_and_recovery(self, run, _auth):
        run.side_effect = [subprocess.TimeoutExpired('private', 110), OSError('private'),
                           subprocess.CompletedProcess([], 1, b'private'),
                           subprocess.CompletedProcess([], 0, b''),
                           subprocess.CompletedProcess([], 0, b'hello')]
        for _ in range(4):
            with self.assertRaises(t.TransportError) as caught:
                t.complete('light', MSG)
            self.assertNotIn('private', str(caught.exception))
        response = t.complete('light', MSG)
        self.assertEqual(response['choices'][0]['message']['content'], 'hello')
        self.assertEqual(run.call_args.kwargs['timeout'], 110)
        self.assertIn('--incognito', run.call_args.args[0])

    @patch('transport._run')
    def test_reject_before_launch(self, run):
        with self.assertRaises(ValueError):
            t.complete('--help', MSG)
        with self.assertRaises(ValueError):
            t.complete('light', MSG, TOOLS + TOOLS)
        with self.assertRaises(ValueError):
            t.complete('light', [{'role': 'narrator', 'content': 'x'}])
        with t._SLOTS, t._SLOTS:
            with self.assertRaises(t.TransportError):
                t.complete('light', MSG)
        run.assert_not_called()

    @patch('transport._run')
    def test_reminder(self, run):
        run.return_value = ok('ok')
        t.complete('light', MSG, TOOLS)
        self.assertIn(b'host functions', run.call_args.args[1])
        self.assertIn(MSG[0]['content'].encode(), run.call_args.args[1])
        t.complete('light', MSG)
        self.assertNotIn(b'host functions', run.call_args.args[1])

    def test_json_events(self):
        out = ndjson(
            {"type": "session.started", "web_url": "https://example/task/1"},
            {"type": "turn.started"},
            {"type": "item.started", "item": {"kind": "step", "title": "Searching"}},
            {"type": "item.completed", "item": {"kind": "answer_markdown", "markdown": "ANSWER"}},
            {"type": "turn.completed", "status": "completed"},
            {"type": "turn.usage", "credits": 3.5, "turn_credits": 1.0, "reads": 2})
        text, status, code, message, usage, url = t._parse(out)
        self.assertEqual((text, status, code), ('ANSWER', 'completed', None))
        self.assertEqual(url, 'https://example/task/1')
        self.assertEqual(usage['reads'], 2)

    def test_json_failure_event(self):
        out = ndjson({"type": "turn.failed", "status": "exhausted",
                      "error": {"code": "credits_exhausted", "message": "no credits"}})
        text, status, code, message, *_ = t._parse(out)
        self.assertEqual((status, code, message), ('failed', 'credits_exhausted', 'no credits'))

    def test_plain_fallback(self):
        self.assertEqual(t._parse(b'plain answer\n'), ('plain answer', 'plain', None, None, None, None))

    @patch('transport._run')
    def test_exit_codes(self, run):
        cases = {2: 'bad arguments', 3: 'not signed in', 4: 'sign-in', 5: 'waiting for input',
                 6: 'not enabled', 8: 'perplexity update', 9: 'credits', 124: 'timed out'}
        for code, expected in cases.items():
            run.reset_mock()
            run.return_value = t.Result(None, 'error', code, None, None, None, None)
            with self.assertRaises(t.TransportError) as caught:
                t.complete('light', MSG)
            self.assertIn(expected, str(caught.exception).lower(), msg=str(code))
            self.assertEqual(run.call_count, 1, msg=str(code))

    @patch('transport._run')
    def test_failure_message_is_sanitized_and_linked(self, run):
        run.return_value = t.Result(None, 'error', 2, 'invalid_arguments',
                                    'refusing to use /home/test/x or C:\\Users\\Test\\y', None,
                                    'https://example/task/9')
        with self.assertRaises(t.TransportError) as caught:
            t.complete('light', MSG)
        text = str(caught.exception)
        self.assertNotIn('/home/test', text)
        self.assertNotIn('C:\\Users', text)
        self.assertIn('<path>', text)
        self.assertIn('https://example/task/9', text)

    @patch('transport._auth_detail', return_value='Sign-in not confirmed. Run perplexity login')
    @patch('transport._run')
    def test_auth_probe_only_after_failure(self, run, auth):
        run.return_value = ok('fine')
        t.complete('light', MSG)
        auth.assert_not_called()
        run.return_value = t.Result(None, 'error', 1, None, None, None, None)
        with self.assertRaises(t.TransportError):
            t.complete('light', MSG)
        self.assertEqual(auth.call_count, 1)

    @patch('transport.balance', return_value='')
    @patch('transport.subprocess.run')
    def test_auth_probe_cache(self, run, _balance):
        run.return_value = subprocess.CompletedProcess([], 0, b'{"state":"authenticated"}')
        t._AUTH.update(at=0.0, detail='')
        with patch('transport.time.time', return_value=1000.0):
            t._auth_detail()
            t._auth_detail()
        self.assertEqual(run.call_count, 1)

    @patch('transport.time.sleep')
    @patch('transport._run')
    def test_retry_with_feedback(self, run, _sleep):
        valid = '{"tool":"toy_lookup","arguments":{"color":"blue"}}'
        run.side_effect = [ok('{"tool":"missing","arguments":{}}'), ok(valid)]
        choice = t.complete('light', MSG, TOOLS)['choices'][0]
        self.assertEqual(choice['finish_reason'], 'tool_calls')
        self.assertEqual(run.call_count, 2)
        self.assertIn(b'previous response was rejected', run.call_args.args[1])

    @patch('transport._run')
    def test_retry_is_bounded(self, run):
        run.return_value = ok('{"tool":"missing","arguments":{}}')
        with self.assertRaisesRegex(t.TransportError, 'after 3 attempts'):
            t.complete('light', MSG, TOOLS)
        self.assertEqual(run.call_count, 3)

    @patch('transport.time.sleep')
    @patch('transport._run')
    def test_transient_retries_once(self, run, sleep):
        run.side_effect = [t.Result(None, 'error', 7, None, None, None, None), ok('fine')]
        self.assertEqual(t.complete('light', MSG)['choices'][0]['message']['content'], 'fine')
        sleep.assert_called_once()

    def test_timeout_env_parsing(self):
        self.assertEqual(t._duration('90s'), 90)
        self.assertEqual(t._duration('2m'), 120)
        self.assertEqual(t._duration('1h'), 3600)
        self.assertEqual(t._duration('nonsense'), 90)
        self.assertEqual(t._duration('2'), 2 and 90)  # too small -> default
        self.assertEqual(t._duration('4h'), 90)       # too large -> default

    @patch('transport.subprocess.run')
    def test_models_rows(self, run):
        payload = {"modes": [{"mode": "light", "label": "Light", "description": "fast"}],
                   "models": [{"model": "pplx_a", "label": "A", "default_effort": "low",
                               "speeds": [{"model": "pplx_a_fast", "label": "Fast"}]}]}
        run.return_value = subprocess.CompletedProcess([], 0, json.dumps(payload).encode())
        rows = t.models()
        self.assertEqual([r['id'] for r in rows], ['light', 'pplx_a', 'pplx_a_fast'])
        self.assertIn('default effort: low', rows[1]['note'])

    @patch('transport.subprocess.run')
    def test_balance_in_setup_status(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, b'{"state":"authenticated"}'),
            subprocess.CompletedProcess([], 0, b'{"balance":{"credits":0.0,"pool_depleted":true}}'),
        ]
        t._BALANCE.update(at=0.0, text='')
        status = t.setup_status()
        self.assertTrue(status['logged_in'])
        self.assertIn('credit pool 0', status['detail'])
        self.assertIn('exhausted', status['detail'])

    @patch('transport.subprocess.run')
    def test_balance_commands_and_cache(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b'{"balance":{"credits":12.5}}')
        t._BALANCE.update(at=0.0, text='')
        self.assertEqual(t.balance(), 'credit pool 12.5')
        argv = run.call_args.args[0]
        self.assertIn('computer', argv)               # `perplexity computer usage`, not the account prefix
        self.assertEqual(argv[-2:], ['usage', '--json'])
        self.assertEqual(t.balance(), 'credit pool 12.5')
        self.assertEqual(run.call_count, 1)           # cached

    @patch.dict(os.environ, {'UNRELATED_SECRET':'hidden','WSLENV':'UNRELATED_SECRET'})
    @patch('transport.subprocess.run')
    def test_isolation(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b'ok')
        t.complete('light', MSG)
        args, kwargs = run.call_args
        self.assertFalse(kwargs['shell'])
        self.assertFalse({'WSLENV','UNRELATED_SECRET'} & kwargs.get('env', os.environ).keys())
        self.assertEqual(args[0][-2:], ['light','-'])
        for flag in ('--json', '--usage', '--no-project', '--incognito', '--no-save-assets'):
            self.assertIn(flag, args[0])
        self.assertIn(MSG[0]['content'].encode(), kwargs['input'])

    @unittest.skipUnless(os.getenv('LIVE_LIGHT') == '1', 'subscription opt-in')
    def test_live(self):
        first = t.complete('light', MSG, TOOLS)['choices'][0]
        self.assertEqual(first['finish_reason'], 'tool_calls')
        msg = first['message']
        call = msg['tool_calls'][0]
        self.assertEqual(call['function']['name'], 'toy_lookup')
        self.assertEqual(json.loads(call['function']['arguments']), {'color':'blue'})
        result = dict(role='tool', tool_call_id=call['id'], content='{"value":"PINE837"}')
        last = t.complete('light', MSG+[msg,result], TOOLS)['choices'][0]
        self.assertEqual(last['finish_reason'], 'stop')
        self.assertEqual(last['message']['content'], 'PINE837')
