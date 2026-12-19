import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch, Mock
import benchmark as b


def reply(content=None, calls=None):
    return {'choices': [{'finish_reason': 'tool_calls' if calls else 'stop', 'message': dict(role='assistant', content=content, tool_calls=calls)}]}


class BenchmarkTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with patch.object(b.transport, 'invoke', return_value=Mock(returncode=0, stdout=b'  pplx_a  A\n  pplx_b  B\n  pplx_a  A\nsecret')) as cli, redirect_stdout(out):
            code = b.main(list(args))
            cli.assert_called_once_with(['models'], b'', 10)
        self.assertNotIn('secret', out.getvalue())
        return code, json.loads(out.getvalue())

    @patch.object(b.transport, 'complete')
    def test_plan_and_limits(self, complete):
        self.assertEqual(self.run_cli()[1]['models'], ['pplx_a', 'pplx_b'])
        for args in [('--max-requests', '5'), ('--model', 'secret'), ('--trials', '0'), ('--max-requests', '99999')]:
            self.assertEqual(self.run_cli('--live', *args)[0], 2)
        complete.assert_not_called()

    @patch.object(b.transport, 'complete')
    def test_roundtrip(self, complete):
        results = []
        def fake(model, messages, tools=None, reasoning_effort=None):
            if not tools:
                return reply('READY')
            if len(messages) == 1:
                return reply(calls=[dict(id='test', type='function', function=dict(name='sample', arguments='{}'))])
            self.assertEqual(messages[-1]['tool_call_id'], 'test')
            results.append(messages[-1]['content'])
            return reply(results[-1])
        complete.side_effect = fake
        code, data = self.run_cli('--live', '--reasoning-effort', 'low')
        self.assertEqual(code, 0)
        self.assertEqual(len(set(results)), 2)
        self.assertEqual(data['requests'], 6)
        self.assertTrue(all(c.kwargs['reasoning_effort'] == 'low' for c in complete.call_args_list))
        for metrics in data['results'].values():
            self.assertEqual(metrics['tool']['passed'], 1)
            self.assertGreaterEqual(metrics['plain']['mean_ms'], 0)

    @patch.object(b.transport, 'complete')
    def test_fail_closed(self, complete):
        complete.side_effect = [TimeoutError('secret'), reply(calls=[dict(id='x', type='function', function=dict(name='secret', arguments='{}'))]), reply('secret'), b.transport.TransportError('secret')]
        code, data = self.run_cli('--live')
        self.assertEqual(code, 1)
        self.assertEqual(data['requests'], 4)
        self.assertEqual(data['results']['pplx_a']['plain']['failures'], {'timeout': 1})
        self.assertEqual(data['results']['pplx_a']['tool']['failures'], {'invalid_call': 1})
