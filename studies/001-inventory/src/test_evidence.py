"""Exercise the measured code and its public stdin interface, without a model."""
from pathlib import Path
import json
import random
import subprocess
import sys
import unittest

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
import evidence as e

class Ranking(unittest.TestCase):
    def test_numbers_and_line_endings(self):
        doc = "\n alpha  \r\n  \nalpha beta\r\n\nbeta"
        self.assertEqual(e.search(doc,"BETA alpha",2),
                         [e.Row(2," alpha  "),e.Row(4,"alpha beta")])
        self.assertEqual(e.search(doc,"alpha beta",1)[0].line,4)

    def test_ties_kept_in_source_order(self):
        self.assertEqual([r.line for r in e.search("same\n"*50,"same",3)],[1,2,3])

    def test_word_boundary_and_casefold(self):
        doc="Süß_tag\nsuess\nsweetener\n少数 派\nsweets"
        self.assertEqual(e.search(doc,"SÜSS")[0].line,1)
        self.assertEqual(e.search(doc,"少数")[0].line,4)
        self.assertEqual(e.search(doc,"sweet"),[])
        self.assertEqual(e.search(' \r\n\n...','missing'),[])

    def test_bounds(self):
        for q,n in [('',1),('!!!',8),(' '.join(str(i) for i in range(129)),8),('ok',0),('ok',33)]:
            with self.assertRaises(ValueError): e.search('ok',q,n)
        for doc in ["a\0b", "a\n" + "x"*(e.LINE+1), "é"*(e.LIMIT//2+1)]:
            with self.assertRaises(ValueError): e.search(doc, 'a')
        self.assertEqual(len(e.search("a"*e.LINE,"a"*e.LINE)),1)

    def test_sparse_records(self):
        r=random.Random(101)
        for i in range(100):
            doc=["common text"]*r.randint(16,170)
            target=sorted(r.sample(range(len(doc)),3))
            for j,n in enumerate(target):doc[n]=f"zone {j} approval = {r.randrange(9999)}"
            self.assertEqual([x.line-1 for x in e.search('\n'.join(doc),'approval zone',3)],target)

class Fields(unittest.TestCase):
    def test_order_and_agreement(self):
        s = "age=19\n**town: west**\r\n\nage: 19\n*** site = http://x?a=b ***\n"
        actual=e.assignments(s,['site','town','age'])
        self.assertEqual([r['value'] for r in actual],['http://x?a=b','west','19'])
        self.assertEqual([r['lines'] for r in actual],[[5],[2],[1,4]])

    def test_case_is_literal(self):
        result=e.assignments("AGE=18\nage=17\nmessage says page=2\npagex=2",["age","page"])
        self.assertEqual([r['value'] for r in result],['17',None])
        self.assertEqual([r['state'] for r in result],['verified','missing'])

    def test_late_conflicts_and_blank(self):
        for conflict in ['else','', 'ALPHA']:
            doc="key=alpha\n"*200+'key: '+conflict
            result=e.compare(doc,['key'],['alpha'])[0]
            self.assertEqual(result['state'],'ambiguous')
            self.assertEqual(result['lines'][-1],201)
            self.assertIsNone(result['value'])
            self.assertFalse(result['match'])
        self.assertEqual(e.assignments('key=\nkey:   ',['key'])[0]['state'],'missing')

    def test_exact_answers_only(self):
        for answer in ['case',' Case','Case ',None]:
            self.assertFalse(e.compare('a=Case',['a'],[answer])[0]['match'])
        self.assertFalse(e.compare('a=Case',['b'],[None])[0]['match'])
        with self.assertRaises(ValueError): e.compare('', ['a'], ['a','b'])

    def test_field_constraints(self):
        for keys in [[],['a','a'],list(map(str,range(65))),['a'*257],[''],[' space'],['n\nm'],['a:b'],['k='],['a\0']]:
            with self.assertRaises(ValueError): e.assignments('',keys)

class Command(unittest.TestCase):
    def call(self,data,*args):
        return subprocess.run([sys.executable,'-IB',root/'evidence.py',*args],input=data,
                              env={'LANG':'C.UTF-8'},capture_output=True,timeout=5)

    def test_cli_results(self):
        r=self.call(b'A=1\nB=2','--field','B','--field','A')
        self.assertEqual(r.returncode,0)
        self.assertEqual([x['value'] for x in json.loads(r.stdout)],['2','1'])
        r=self.call(b'\nOne\nTwo','--find','one')
        self.assertEqual(r.returncode,0)
        self.assertEqual(json.loads(r.stdout),[{'line':2,'text':'One'}])

    def test_no_evidence(self):
        for args in [('--field','D'),('--field','A'),('--find','banana')]:
            r=self.call(b'A=1\nA=2',*args)
            self.assertEqual(r.returncode,1)
            self.assertTrue(isinstance(json.loads(r.stdout),list))

    def test_bad_request(self):
        for data,args in [(b'\xff',['--field','a']),(b'\0',['--find','a']),
                          (b'a',['--field','a','--find','a']),(b'a',['--find','a','--limit','0'])]:
            r=self.call(data,*args)
            self.assertEqual(r.returncode,2)
            self.assertFalse(r.stdout)
            self.assertNotIn(b'Traceback',r.stderr)

if __name__=='__main__':unittest.main(verbosity=2)
