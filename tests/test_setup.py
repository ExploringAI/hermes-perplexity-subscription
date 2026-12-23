import unittest
from unittest.mock import patch
from subprocess import CompletedProcess, TimeoutExpired
import transport as t


class Setup(unittest.TestCase):
    @patch('transport.balance', return_value='')
    @patch('transport.subprocess.run')
    def test_status(self, run, _balance):
        for code, state, expected in [(0, 'authenticated', True), (0, 'signed_out', False), (1, 'authenticated', False)]:
            run.return_value = CompletedProcess([], code, ('{"state":"%s","email":"private"}' % state).encode())
            result = t.setup_status()
            self.assertEqual(result['logged_in'], expected)
            self.assertNotIn('private', str(result))
            self.assertEqual(run.call_args.args[0][-2:], ['login', '--status'])
        self.assertIn('--account-only', t.guide())

    @patch('transport.subprocess.run')
    def test_unavailable(self, run):
        for error in (FileNotFoundError(), TimeoutExpired('cli', 8)):
            run.side_effect = error
            result = t.setup_status()
            self.assertFalse(result['available'])
            self.assertIn('https://www.perplexity.ai/', result['detail'])

    @patch('transport.balance', return_value='credit pool 0 (exhausted)')
    @patch('transport.subprocess.run')
    def test_ready_reports_credit_pool(self, run, _balance):
        run.return_value = CompletedProcess([], 0, b'{"state":"authenticated"}')
        result = t.setup_status()
        self.assertTrue(result['logged_in'])
        self.assertIn('credit pool 0', result['detail'])
        self.assertIn('exhausted', result['detail'])

    @patch('transport.balance', return_value='')
    @patch('transport.subprocess.run')
    def test_signed_out_gives_action(self, run, _balance):
        run.return_value = CompletedProcess([], 0, b'{"state":"signed_out"}')
        result = t.setup_status()
        self.assertFalse(result['logged_in'])
        self.assertIn('login --account-only', result['detail'])
