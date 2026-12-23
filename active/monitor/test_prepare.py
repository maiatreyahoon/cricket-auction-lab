from datetime import datetime, timedelta
import json, unittest
from prepare import plan, check, LIVE, IST

class Tests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,24,13,0,tzinfo=IST)
        self.row=dict(at=self.now.isoformat(),bot='on',leader=5400,rival=5400,rank=102,field=201,pnl=220)
        self.source='LEAD = 4500   # score\nASOF = 1797973000\n'
    def test_rival(self):
        proposal,prior=plan(self.source,self.row,self.now)
        self.assertEqual(prior['LEAD'],4500)
        self.assertIn('LEAD = 5400   # score',proposal)
        self.assertNotEqual(check(proposal),check(self.source))
        self.assertEqual(plan(proposal,self.row,self.now)[0],proposal)
        proposal,_=plan(self.source,dict(self.row,rank=1,pnl=5400,rival=4991),self.now)
        self.assertIn('LEAD = 4991',proposal)
    def test_invalid(self):
        for k,v in [('at',(self.now-timedelta(minutes=16)).isoformat()),('at',(self.now+timedelta(minutes=1)).isoformat()),('bot','off'),('rank',1),('rival',3000),('rival',6000)]:
            with self.subTest(k=k,v=v),self.assertRaises(ValueError):
                plan(self.source,dict(self.row,**{k:v}),self.now)
        halt=datetime(2026,12,27,19,55,tzinfo=IST)
        with self.assertRaises(ValueError):
            plan(self.source,dict(self.row,at=halt.isoformat()),halt)
if __name__=='__main__':unittest.main()
