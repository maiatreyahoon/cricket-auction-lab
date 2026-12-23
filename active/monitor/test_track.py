import io
import unittest
from unittest.mock import patch
from datetime import datetime
from contextlib import redirect_stderr
from tempfile import TemporaryDirectory
from pathlib import Path

import track


class TestClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026,12,27,21,30,tzinfo=tz)


class TestTracker(unittest.TestCase):
    def valid(self, *changes):
        args = '--at 2026-12-23T02:00:00+05:30 --lots 2 --traders 2 --days 1 --pnl -0.5 --rank 100 --field 200 --leader 4500 --rival 4500 --verification pending --bot on'.split()
        with patch.object(track, "datetime", TestClock):
            return track.parse(args+list(changes))

    def test_create_and_replay(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            x=self.valid('--note','<script>bad()</script>')
            report=track.record(x,root)
            self.assertIn('4,500.5',report.read_text())
            self.assertNotIn('<script>',report.read_text())
            self.assertIn('13 more filled lots',report.read_text())
            track.record(x,root)
            with self.assertRaises(ValueError):
                track.record(dict(x,bot='off'),root)
            self.assertEqual(len(list(root.glob('observations/*.json'))),1)
            y=self.valid('--at','2026-12-22T20:35:00Z','--lots','3','--pnl','2.25')
            track.record(y,root)
            self.assertIn('P&L +2.75 points',report.read_text())
            self.assertIn('23 Dec 2026 · 02:05:00 IST',report.read_text())
            self.assertEqual(len(list(root.glob('observations/*.json'))),2)
            track.record(x,root)
            self.assertIn('P&L +2.75 points',report.read_text())

    def test_validation(self):
        for args in [('--at','2026-12-23'),('--pnl','nan'),('--rival','5000'),('--qual',),
                     ('--rank','201'),('--days','9'),('--traders','3'),('--lots','-1')]:
            with self.subTest(args=args),redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
                self.valid(*args)

    def test_qualified(self):
        x=self.valid('--at','2026-12-25T15:00:00+05:30','--rank','1','--leader','-1','--rival','-9','--lots','15','--days','2','--traders','3','--qual','--verification','verified')
        page=track.render([x])
        self.assertIn('Trading criteria confirmed by Priors',page)
        self.assertIn('University email verified',page)
        self.assertIn('-8.5',page)


if __name__=='__main__':
    unittest.main()
