import unittest
from unittest.mock import Mock, patch

import transport


class EffortTests(unittest.TestCase):
    @patch('transport.invoke')
    def test_model_specific(self, invoke):
        catalog = Mock(returncode=0, stdout=b'{"models":[{"model":"pplx_a","efforts":["low","xhigh"],"speeds":[{"model":"pplx_a_fast"}]}]}')
        invoke.side_effect = [catalog, Mock(returncode=0, stdout=b'ok'), catalog]
        self.assertEqual(transport._run('pplx_a_fast', b'data', 'xhigh'), 'ok')
        self.assertEqual(invoke.call_args.args, (transport._CMD + ['pplx_a_fast', '--effort', 'xhigh', '-'], b'data', 110))
        with self.assertRaisesRegex(ValueError, 'Unsupported'):
            transport._run('pplx_a', b'data', 'max')
        self.assertEqual(invoke.call_count, 3)

    def test_settings(self):
        from effort import requested
        for settings in [{'reasoning_effort': 'high'}, {'reasoning': {'effort': 'high'}},
                         {'extra_body': {'reasoning': {'enabled': True, 'effort': 'high'}}}]:
            self.assertEqual(requested(settings), 'high')
        self.assertIsNone(requested({}))
        for config in [{'enabled': False}, {'effort': 'bogus'}, {'max_tokens': 100}]:
            with self.assertRaises(ValueError):
                requested({'reasoning': config})
