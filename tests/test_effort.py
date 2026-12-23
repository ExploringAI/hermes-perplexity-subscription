import unittest
from unittest.mock import Mock, patch

import transport
from effort import levels


CATALOG = Mock(returncode=0,
               stdout=b'{"models":[{"model":"pplx_a","efforts":["low","xhigh"],'
                      b'"speeds":[{"model":"pplx_a_fast"}]}]}')


class EffortTests(unittest.TestCase):
    @patch('transport.invoke')
    def test_model_specific(self, invoke):
        invoke.return_value = CATALOG
        self.assertEqual(levels('pplx_a', invoke), ('low', 'xhigh'))
        self.assertEqual(levels('pplx_a_fast', invoke), ('low', 'xhigh'))
        with self.assertRaisesRegex(ValueError, 'Cannot verify'):
            levels('pplx_unknown', invoke)

    @patch('transport.invoke')
    def test_run_forwards_verified_effort(self, invoke):
        invoke.side_effect = [CATALOG, Mock(returncode=0, stdout=b'{"type":"turn.completed"}')]
        result = transport._run('pplx_a_fast', b'data', 'xhigh')
        self.assertEqual(result.status, 'completed')
        argv = invoke.call_args.args[0]
        self.assertIn('--effort', argv)
        self.assertEqual(argv[argv.index('--effort') + 1], 'xhigh')
        self.assertEqual(argv[-2:], ['pplx_a_fast', '-'])

    @patch('transport.invoke')
    def test_run_rejects_unverified_effort(self, invoke):
        invoke.return_value = CATALOG
        with self.assertRaisesRegex(ValueError, 'Unsupported reasoning effort'):
            transport._run('pplx_a', b'data', 'max')
        self.assertEqual(invoke.call_count, 1)  # catalog probe only, no request spent

    @patch('transport.invoke')
    def test_no_effort_flag_when_unset(self, invoke):
        invoke.return_value = Mock(returncode=0, stdout=b'{"type":"turn.completed"}')
        transport._run('pplx_a', b'data')
        self.assertEqual(invoke.call_count, 1)
        self.assertNotIn('--effort', invoke.call_args.args[0])

    def test_settings(self):
        from effort import requested
        for settings in [{'reasoning_effort': 'high'}, {'reasoning': {'effort': 'high'}},
                         {'extra_body': {'reasoning': {'enabled': True, 'effort': 'high'}}}]:
            self.assertEqual(requested(settings), 'high')
        self.assertIsNone(requested({}))
        for config in [{'enabled': False}, {'effort': 'bogus'}, {'max_tokens': 100}]:
            with self.assertRaises(ValueError):
                requested({'reasoning': config})
