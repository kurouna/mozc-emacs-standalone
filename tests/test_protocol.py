"""Protocol tests for mozc_emacs_helper.exe (run: py -I tests\\test_protocol.py [path-to-exe]).

They check the commands this helper adds to Mozc's protocol (SendCommand convert-reverse, undo and
set-context) and that replies to everything else stay as they were. Each test uses a fresh temp
profile; none touches %USERPROFILE%\\AppData\\LocalLow\\Mozc.

Set MOZC_BASELINE_HELPER to an older helper (for example the previous release) to also compare the
replies of both helpers to the same requests without set-context, line by line.
"""
import os
import shutil
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helper import Helper, default_exe, preedit_text, result  # noqa: E402

EXE = default_exe()


def romaji_keys(text):
    """Printable ASCII as SendKey arguments (decimal char codes; space is `space`)."""
    return ['space' if ch == ' ' else str(ord(ch)) for ch in text]


class Base(unittest.TestCase):
    def setUp(self):
        self.h = Helper(EXE)
        self.h.create()

    def tearDown(self):
        self.h.close()
        shutil.rmtree(self.h.profile, ignore_errors=True)

    def convert(self, romaji):
        """Types romaji, converts it and returns the first conversion (the preedit after Space)."""
        self.h.type(romaji)
        return preedit_text(self.h.key('space'))

    def cancel(self):
        """Escape until nothing is composing (Mozc takes two after a conversion)."""
        for _ in range(3):
            if not self.h.key('escape').get('preedit'):
                return
        self.fail('escape did not end the composition')


class Greeting(Base):
    def test_lists_the_commands(self):
        g = self.h.greeting
        self.assertIs(g['mozc-emacs-helper'], True)
        self.assertEqual(g['config']['preedit-method'], 'roman')
        self.assertEqual(list(g['send-command']), ['convert-reverse', 'undo', 'set-context'])


class SetContext(Base):
    def test_reply_is_an_empty_output_and_the_helper_goes_on(self):
        r = self.h.request(f'SendCommand {self.h.sid} set-context "新聞社の"')
        self.assertEqual(r['emacs-session-id'], self.h.sid)
        self.assertEqual(r['output'], {})
        self.assertEqual(preedit_text(self.h.type('kisha')), 'きしゃ')
        out = self.h.key('space')
        self.assertTrue(preedit_text(out))
        self.assertTrue(result(self.h.key('enter')))

    def test_quotes_backslashes_and_long_text_are_accepted(self):
        for text in ['a"b\\c', 'あ' * 300, '🚂' * 10, 'x']:
            self.assertEqual(self.h.command('set-context', text), {})
        self.assertEqual(preedit_text(self.h.type('a')), 'あ')

    def test_an_unknown_session_id_does_not_end_the_helper(self):
        r = self.h.request('SendCommand 99 set-context "前"')
        self.assertEqual(r['output'], {})
        self.assertEqual(preedit_text(self.h.type('a')), 'あ')

    def test_wrong_forms_end_the_helper_as_other_commands_do(self):
        # Like convert-reverse: a missing or unquoted TEXT is a protocol error.
        for line in ['(1 SendCommand 1 set-context)', '(1 SendCommand 1 set-context abc)']:
            h = Helper(EXE)
            try:
                h.create()
                h.proc.stdin.write(line.encode() + b'\n')
                h.proc.stdin.flush()
                reply = h._read()
                self.assertIn('error', reply)
                self.assertIsNotNone(h.proc.wait(timeout=10))
            finally:
                h.close()
                shutil.rmtree(h.profile, ignore_errors=True)


class ContextEffect(unittest.TestCase):
    """Mozc reads the context on the key that starts a composition: a number before the cursor turns
    じ into 時 (it rebuilds its conversion history from a trailing number), and text that does not end
    with that history drops it again."""

    def run_steps(self, *steps):
        """Runs steps on a fresh helper: a str is a set-context, a tuple a key, None converts じ."""
        h = Helper(EXE)
        try:
            h.create()
            got = []
            for st in steps:
                if isinstance(st, str):
                    self.assertEqual(h.command('set-context', st), {})
                elif isinstance(st, tuple):
                    h.request(f'{st[0]} {h.sid} {st[1]}')
                else:
                    h.type('ji')
                    got.append(preedit_text(h.key('space')))
                    for _ in range(3):
                        if not h.key('escape').get('preedit'):
                            break
            return got
        finally:
            h.close()
            shutil.rmtree(h.profile, ignore_errors=True)

    def test_a_number_before_the_cursor_changes_the_conversion(self):
        self.assertEqual(self.run_steps(None), ['地'])
        self.assertEqual(self.run_steps('3', None), ['時'])
        self.assertEqual(self.run_steps('今日は3', None), ['時'])

    def test_the_context_is_for_the_next_key_only(self):
        self.assertEqual(self.run_steps('3', ('SendKey', 'left'), None), ['地'])
        self.assertEqual(self.run_steps('3', ('SendCommand', 'undo'), None), ['地'])

    def test_a_context_that_does_not_end_with_the_history_drops_it(self):
        self.assertEqual(self.run_steps('3', None, None), ['時', '時'])
        self.assertEqual(self.run_steps('3', None, 'あ', None), ['時', '地'])


class Baseline(unittest.TestCase):
    """Without set-context, replies are the same as the given older helper's."""

    SCRIPT = [
        'CreateSession',
        *[f'SendKey 1 {k}' for k in romaji_keys('kisha')], 'SendKey 1 space', 'SendKey 1 enter',
        *[f'SendKey 1 {k}' for k in romaji_keys('aiu')], 'SendKey 1 enter',
        *[f'SendKey 1 {k}' for k in romaji_keys('kana')], 'SendKey 1 backspace', 'SendKey 1 enter',
        *[f'SendKey 1 {k}' for k in romaji_keys('nihon')], 'SendKey 1 space', 'SendKey 1 escape', 'SendKey 1 escape',
        'SendKey 1 off', 'SendKey 1 97', 'SendKey 1 on',
        'SendCommand 1 convert-reverse "漢字"', 'SendKey 1 escape', 'SendKey 1 escape',
        *[f'SendKey 1 {k}' for k in romaji_keys('kanji')], 'SendKey 1 space', 'SendKey 1 enter', 'SendCommand 1 undo',
        'SendKey 1 escape', 'SendKey 1 escape',
        'DeleteSession 1',
    ]

    def run_script(self, exe):
        h = Helper(exe)
        try:
            lines = [h.greeting]
            for i, body in enumerate(self.SCRIPT, 1):
                reply = h.raw(f'({i} {body})')
                # The engine's session id is random.
                if isinstance(reply.get('output'), dict):
                    reply['output'].pop('id', None)
                lines.append(reply)
            return lines
        finally:
            h.close()
            shutil.rmtree(h.profile, ignore_errors=True)

    maxDiff = None

    @unittest.skipUnless(os.environ.get('MOZC_BASELINE_HELPER'), 'MOZC_BASELINE_HELPER is not set')
    def test_replies_match_the_baseline(self):
        # The first run of an exe on a cold machine gave other suggestions for the first key (on CI the
        # old helper offered か… for k, which it does not on a second run): compare second runs.
        base_exe = os.environ['MOZC_BASELINE_HELPER']
        self.run_script(base_exe)
        self.run_script(EXE)
        base = self.run_script(base_exe)
        new = self.run_script(EXE)
        # The greeting only gains commands at the end of send-command (the version may change).
        old_cmds, new_cmds = list(base[0].get('send-command', [])), list(new[0]['send-command'])
        self.assertEqual(new_cmds[:len(old_cmds)], old_cmds)
        for g in (base[0], new[0]):
            g.pop('send-command', None)
            g.pop('version', None)
        self.assertEqual(new[0], base[0])
        for body, b, n in zip(self.SCRIPT, base[1:], new[1:]):
            self.assertEqual(n, b, body)


if __name__ == '__main__':
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        EXE = os.path.abspath(sys.argv.pop(1))  # CreateProcess does not take a relative path with forward slashes
    unittest.main(verbosity=2)
