from fractions import Fraction
import unittest

from thermallink.affine.service import Invalid
from thermallink.fixture.contracts import Capture, CapturePath, CapturePlan, Intent
from thermallink.fixture.service import Fixtures, read_plan


class TestFixture(unittest.TestCase):
    def setUp(self):
        self.rails = Fixtures()
        self.rails.configure('red','left')
        self.rails.configure('gray','right')
        self.sample = Capture('compound',Fraction(9,8),Fraction(-3,7))

    # TRAP-58
    def test_old_capture_stays_linked_to_previously_physical_standard(self):
        self.rails.alias('red','alias-red')
        first = self.rails.capture('alias-red',self.sample)
        self.rails.replace('red')
        next_record = self.rails.capture('alias-red',self.sample)
        self.assertEqual(first['binding'],{'slot':'left','installation':1})
        self.assertEqual(next_record['binding'],{'slot':'left','installation':2})
        self.assertEqual(first['terms'],[['left',1,'actual','-3/7']])
        self.assertEqual(next_record['terms'],[['left',2,'actual','-3/7']])

    def test_alias_and_standard_distinguish_display_name_and_slot(self):
        alias = self.rails.alias('gray','new-label')
        self.assertEqual(alias.report(),{'slot':'right','installation':1})
        self.assertEqual(self.rails.locate('new-label'),self.rails.locate('gray'))
        self.assertNotEqual(self.rails.locate('red'),alias)
        with self.assertRaisesRegex(Invalid,'fixture already'):
            self.rails.configure('different','right')
        with self.assertRaisesRegex(Invalid,'name already'):
            self.rails.alias('gray','red')

    def test_state_round_trip_preserves_aliases_and_sorted_position_listing(self):
        self.rails.alias('gray','alt')
        self.rails.replace('gray')
        restored = Fixtures.restore(self.rails.to_dict())
        self.assertEqual(restored.list(),[{'slot':'left','installation':1,'labels':['red']},
                                         {'slot':'right','installation':2,'labels':['alt','gray']}])
        self.assertEqual(restored.capture('alt',self.sample),self.rails.capture('gray',self.sample)|{'label':'alt'})

    def test_signed_record_does_not_require_any_uncertainty_when_coefficient_is_zero(self):
        zero = self.rails.capture('gray',Capture('exact',Fraction(7,5),Fraction()))
        self.assertEqual(zero['terms'],[])
        self.assertEqual(zero['range'],['7/5','7/5'])
        self.assertEqual(zero['binding']['slot'],'right')

    def test_plan_archives_exact_intents_preference_and_request_labels(self):
        plan = CapturePlan('work',self.sample,('red','gray'),(Intent('first','fixture-a',Fraction(3,7)),),'gray')
        copy = read_plan(plan.row())
        self.assertEqual(copy,plan)
        self.assertEqual(copy.capture.coefficient,Fraction(-3,7))
        self.assertEqual(copy.intents[0].row(),('first','fixture-a','3/7'))

    def test_options_preference_breaks_count_tie_and_keeps_support_reasons(self):
        good = CapturePath('red',{'id':'c'},('one',),{'two':'outside_tolerance'})
        weak = CapturePath('gray',{'id':'c'},(),{'one':'outside_tolerance','two':'outside_tolerance'})
        self.assertGreater(good.score('gray'),weak.score('gray'))
        self.assertEqual(good.row()['eligible'],['one'])
        self.assertEqual(good.row()['blocked'],{'two':'outside_tolerance'})
