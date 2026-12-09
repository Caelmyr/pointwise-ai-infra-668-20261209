from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from thermallink.affine.service import Invalid
from thermallink.vault.contracts import Entry, fingerprint
from thermallink.vault.service import Vault, explain


class TestVault(unittest.TestCase):
    # TRAP-57
    def test_partial_batch_failure_rolls_back_all_of_its_entries(self):
        with TemporaryDirectory() as temporary:
            filename = Path(temporary)/'lab.sqlite3'
            with Vault(filename) as ledger:
                with ledger.transaction():
                    ledger.save('reading','existing',{'radius':'1'})
                with self.assertRaisesRegex(Invalid,'already stored'):
                    with ledger.transaction():
                        ledger.save_batch('reading',[('new',{'radius':'2'}),('existing',{'radius':'9'})])
                self.assertFalse(ledger.contains('reading','new'))
            with Vault(filename) as ledger:
                self.assertEqual(ledger.inventory(),{'reading':1})
                self.assertEqual(ledger.require('reading','existing'),{'radius':'1'})
                self.assertIsNone(ledger.get('reading','new'))

    def test_distinct_families_share_identifier_without_overwriting_content(self):
        with Vault(':memory:') as ledger:
            ledger.save('reading','run',{'fixture':'a'})
            ledger.save('ticket','run',{'intents':['c']})
            ledger.update('reading','run',{'fixture':'b'})
            self.assertEqual(ledger.require('reading','run'),{'fixture':'b'})
            self.assertEqual(ledger.require('ticket','run'),{'intents':['c']})
            with self.assertRaisesRegex(Invalid,'unknown report'):
                ledger.require('report','run')

    def test_pages_are_sorted_and_cursor_is_exclusive(self):
        with Vault(':memory:') as ledger:
            for name in ('d','b','a','c'):
                ledger.save('reading',name,{'id':name})
            ledger.save('report','rd',{'id':'rd'})
            first = ledger.page('reading','',3)
            second = ledger.page('reading',first['next_after'],3)
            self.assertEqual(first,{'family':'reading','keys':['a','b','c'],'next_after':'c'})
            self.assertEqual(second,{'family':'reading','keys':['d'],'next_after':None})

    def test_entry_and_fingerprint_use_stable_json(self):
        first = Entry('reading','sample',{'b':[1,3],'a':False})
        key = Entry(first.family,first.name,dict(reversed(list(first.body.items()))))
        self.assertEqual(first.row(),key.row())
        self.assertEqual(fingerprint(first.body),fingerprint(key.body))
        self.assertEqual(Entry.deserialize(*first.row()),first)
        self.assertNotEqual(fingerprint(first.body),fingerprint({**first.body,'a':True}))

    def test_error_mapping_uses_sqlite_categories(self):
        fault = sqlite3.OperationalError('varies by platform')
        fault.sqlite_errorcode = sqlite3.SQLITE_LOCKED | 512
        self.assertEqual(explain(fault),'archive busy')
        fault.sqlite_errorcode = sqlite3.SQLITE_FULL
        self.assertEqual(explain(fault),'archive write unavailable')
        self.assertEqual(explain(sqlite3.DatabaseError('no code')),'archive operation failed')

    def test_non_database_exception_leaves_previous_state_intact(self):
        with Vault(':memory:') as ledger:
            ledger.update('control','cabinet',{'revision':1})
            with self.assertRaisesRegex(ValueError,'bad capture'):
                with ledger.transaction():
                    ledger.update('control','cabinet',{'revision':2})
                    raise ValueError('bad capture')
            self.assertEqual(ledger.require('control','cabinet')['revision'],1)
