"""Synthetic snapshot checks for I08.3."""
from copy import deepcopy
import json
import unittest

from scripts import aois, dossiers, records


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((aois.ROOT / 'tests/fixtures/research-example.json').read_bytes())
        g = self.graph = self.data['records']
        self.day = g['run1']['as_of']
        g['visit']['retrieved'] = g['opening']['verified'] = g['available']['verified'] = self.day
        g['due'] = dict(g['opening'], predicate='deadline', value='2027-01-01')

    def view(self):
        return dossiers.project(self.data, evidence=True)

    def test_actionable_and_private(self):
        g = self.graph
        g['run1'].update(profile='secretID', scope='secretScope', queue=['secretQueue'])
        g['branch']['cursor'] = 'secretCursor'
        g['biography'] = dict(g['bio'], passage='secretIdentity')
        g['decision']['evidence'] = ['biography']
        g['ad']['passage'] = '</script><img src=x>'
        g['call']['funding'] = ['fund']
        snap = self.view()
        self.assertEqual(snap['calls'][0]['state'], 'actionable')
        self.assertTrue(snap['unfinished'])
        html = aois.report(snap)
        for value in ('secretID', 'secretScope', 'secretQueue', 'secretCursor', 'secretIdentity',
                      'investigators', '</script><img'):
            self.assertNotIn(value, html)
        self.data['records'] = g = dict(reversed(g.items()))
        self.assertEqual(self.view(), snap)
        g['source']['url'] += '?token=secretQuery'
        g['visit']['resolved'] += '#secretFragment'
        changed = self.view()
        self.assertNotIn('secret', json.dumps(changed))
        self.assertEqual(changed['calls'][0]['state'], 'uncertain')
        self.assertNotEqual(changed['revision'], snap['revision'])

    def test_links_withheld_without_losing_dossier(self):
        graph = self.graph
        safe = 'https://www.example.org:8443/نمونه/%E5%AD%A6%20course'
        graph['source']['url'] = graph['visit']['resolved'] = safe
        clean = self.view()
        self.assertEqual(clean['calls'][0]['state'], 'actionable')
        for url in ('https://bad%zz.example.org/lab', 'https://example.org/lab\ufeff',
                    'https://example.org/\u200d', 'https://example.org/%EF%BB%BF',
                    'http://999.1.1.1', 'https://example.org:80:/', 'https://example.org:',
                    'https://xn--bad.example.org', 'https://example.org/a/%2e%2E/b',
                    'https://example.org/%zz', 'https://example.org/\u202e'):
            for key, name in [('source', 'url'), ('visit', 'resolved')]:
                with self.subTest(url=url, key=key):
                    self.assertIsNone(dossiers.visible_link(url))
                    if ':80:/' not in url:  # The storage contract already rejects this port.
                        graph[key][name] = url
                        view = self.view()
                        self.assertEqual(view['calls'][0]['state'], 'uncertain')
                        item = next(r for r in view['evidenceRows'] if r['id'] == key)
                        self.assertIsNone(item[name])
                        aois.report(view)
                        graph[key][name] = safe
                    bad = deepcopy(clean)
                    next(r for r in bad['evidenceRows'] if r['id'] == key)[name] = url
                    del bad['revision']
                    bad['revision'] = dossiers.revision(bad)
                    with self.assertRaises(records.Invalid):
                        aois.report(bad)

    def test_assessments_follow_id_order(self):
        self.graph['other'] = dict(self.graph['call'])
        snap = self.view()
        snap['findings'].reverse()
        del snap['revision']
        snap['revision'] = dossiers.revision(snap)
        self.assertEqual([r['id'] for r in snap['calls']], ['call', 'other'])
        aois.report(snap)

    def test_recheck(self):
        g = self.graph
        for key, change in [('due', dict(value=self.day)), ('due', dict(value='2026-12-13')),
                            ('due', dict(status='unverified')), ('opening', dict(status='unverified')),
                            ('due', dict(route='other')), ('opening', dict(verified='2026-12-14')),
                            ('visit', dict(captured='2020-01-01')),
                            ('cycle', dict(start='2026-12-16')), ('visit', dict(retrieved='2026-12-14'))]:
            with self.subTest(key=key, change=change):
                original = g[key]
                g[key] = dict(original, **change)
                if 'verified' in change:
                    g['visit']['retrieved'] = '2026-12-14'
                self.assertEqual(self.view()['calls'][0]['state'], 'uncertain')
                g[key] = original
                g['visit']['retrieved'] = self.day
        del g['due']
        self.assertEqual(self.view()['calls'][0]['reason'], 'deadline unknown')
        del g['opening']
        self.assertEqual(self.view()['calls'][0]['reason'], 'opening unknown')
        g['cycle']['end'] = '2026-12-14'
        self.assertEqual(self.view()['calls'][0]['state'], 'historical')

    def test_conflicts(self):
        g = self.graph
        g['ad']['subjects'].append('cycle')
        g['second'] = dict(g['due'], subject='cycle', timezone='Europe/Oslo', value='2026-12-30')
        call = self.view()['calls'][0]
        self.assertEqual(call['deadlines'], ['due', 'second'])
        self.assertEqual(call['state'], 'uncertain')
        g['second']['value'] = '2026-12-14'
        self.assertIn('passed', self.view()['calls'][0]['reason'])
        del g['second']
        g['negative'] = dict(g['opening'], value='closed')
        self.assertEqual(self.view()['calls'][0]['reason'], 'conflicting evidence')
        del g['opening']
        self.assertEqual(self.view()['calls'][0]['state'], 'historical')
        g['counter'] = dict(g['ad'], passage='Refutation')
        g['negative'].update(status='disputed', refutes=['counter'])
        self.assertEqual(self.view()['calls'][0]['state'], 'uncertain')

    def test_revalidate(self):
        snap = self.view()
        for key, change in [('source', dict(url='javascript:alert(1)')), ('visit', dict(depth='snippet')),
                            ('ad', dict(subjects=['person1'])), ('opening', dict(verified=None)),
                            ('branch', dict(cursor='private')), ('fund', dict(amount='-1')),
                            ('call', dict(state='historical'))]:
            bad = deepcopy(snap)
            next(r for r in bad['evidenceRows'] + bad['calls'] if r['id'] == key).update(change)
            del bad['revision']
            bad['revision'] = dossiers.revision(bad)
            with self.assertRaises(records.Invalid):
                aois.report(bad)
