import json, os, subprocess, unittest
from unittest.mock import patch
import transport as t

TOOLS = [{'type':'function','function':{'name':'toy_lookup','parameters':{'type':'object','properties':{'color':{'enum':['blue']}},'required':['color'],'additionalProperties':False}}}]
MSG = [{'role':'user','content':'Call toy_lookup once with color blue. After getting the result reply with only its value.'}]

class Tests(unittest.TestCase):
    @patch('transport.subprocess.run')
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
        run.return_value = raw
        msg = t.complete('light', MSG, TOOLS, 'low')['choices'][0]['message']
        self.assertEqual(run.call_args.args[2], 'low')
        call, = msg['tool_calls']
        self.assertEqual(json.loads(call['function']['arguments']), {'color':'blue'})
        result = dict(role='tool', tool_call_id=call['id'], content='PINE837')
        for reply in ['PINE837', '{"answer":42}', 'How to use a tool?']:
            run.return_value = reply
            choice = t.complete('light', MSG+[msg,result], TOOLS)['choices'][0]
            self.assertEqual(choice['message']['content'], reply)
            self.assertIn(b'PINE837', run.call_args.args[1])
        for mixed in ['private '+raw, raw+' private', '```json\n'+raw+'\n```', raw+raw]:
            run.return_value = mixed
            choice = t.complete('light', MSG, TOOLS)['choices'][0]
            self.assertEqual(choice['finish_reason'], 'stop')
            self.assertNotIn('toy_lookup', str(choice))
            self.assertNotIn('private', str(choice))
        for invalid in [raw[:-1], '{"tool":"toy_lookup"}', raw.replace('"blue"', 'NaN')]:
            run.return_value = invalid
            with self.assertRaises(t.TransportError):
                t.complete('light', MSG, TOOLS)

    @patch('transport.subprocess.run')
    def test_invalid_calls(self, run):
        for raw in [b'{"tool":"other","arguments":{}}', b'{"tool":"toy_lookup","arguments":[]}',
                    b'{"tool":"toy_lookup","arguments":{"color":"red"}}',
                    b'{"tool":"toy_lookup","arguments":{},"arguments":{"color":"blue"}}']:
            run.return_value = subprocess.CompletedProcess([], 0, raw)
            with self.assertRaises(t.TransportError):
                t.complete('light', MSG, TOOLS)

    @patch('transport.subprocess.run')
    def test_errors_and_recovery(self, run):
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

    @patch('transport.subprocess.run')
    def test_reject_before_launch(self, run):
        with self.assertRaises(ValueError):
            t.complete('--help', MSG)
        with self.assertRaises(ValueError):
            t.complete('light', MSG, TOOLS + TOOLS)
        with t._SLOTS, t._SLOTS:
            with self.assertRaises(t.TransportError):
                t.complete('light', MSG)
        run.assert_not_called()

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

    @patch('transport.subprocess.run')
    def test_reminder(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b'ok')
        t.complete('light', MSG, TOOLS)
        self.assertIn(b'host functions', run.call_args.kwargs['input'])
        self.assertIn(MSG[0]['content'].encode(), run.call_args.kwargs['input'])
        t.complete('light', MSG)
        self.assertNotIn(b'host functions', run.call_args.kwargs['input'])

    @patch.dict(os.environ, {'UNRELATED_SECRET':'hidden','WSLENV':'UNRELATED_SECRET'})
    @patch('transport.subprocess.run')
    def test_isolation(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, b'ok')
        t.complete('light', MSG)
        args, kwargs = run.call_args
        self.assertFalse(kwargs['shell'])
        self.assertFalse({'WSLENV','UNRELATED_SECRET'} & kwargs.get('env', os.environ).keys())
        self.assertEqual(args[0][-2:], ['light','-'])
        self.assertIn(MSG[0]['content'].encode(), kwargs['input'])
