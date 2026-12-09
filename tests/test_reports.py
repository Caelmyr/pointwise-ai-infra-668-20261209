from fractions import Fraction
import unittest

from thermallink.fixture.contracts import Capture, CapturePlan, Intent
from thermallink.fixture.service import Fixtures
from thermallink.reports.service import analyze, compare_saved, derived, evaluate, explain_pair, summarize


class TestReports(unittest.TestCase):
    def setUp(self):
        self.registry = Fixtures()
        self.registry.configure('warm','left')
        self.registry.configure('cool','right')
        self.references = {name:self.registry.capture(standard,Capture(name,Fraction(5),Fraction(2)))
                           for name,standard in [('a','warm'),('b','cool')]}

    def test_two_leaders_are_eligible_for_different_requested_certificates(self):
        wants = (Intent('warm-check','a',Fraction()),Intent('cool-check','b',Fraction()))
        plan = CapturePlan('ticket',Capture('c',Fraction(5),Fraction(2)),('warm','cool'),wants,'cool')
        result = analyze(self.registry,plan,self.references.__getitem__)
        self.assertEqual(result.row()['preview'],'cool')
        self.assertEqual(result.row()['supported'],['cool-check'])
        self.assertEqual(result.available[0].issued,('warm-check',))
        self.assertEqual(result.available[1].issued,('cool-check',))

    def test_analysis_with_current_real_calibration_changes_in_which_comparison_is_supported(self):
        wants = (Intent('warm-check','a',Fraction()),Intent('cool-check','b',Fraction()))
        plan = CapturePlan('ticket',Capture('c',Fraction(5),Fraction(2)),('warm','cool'),wants,'warm')
        before = analyze(self.registry,plan,self.references.__getitem__)
        self.registry.replace('warm')
        after = analyze(self.registry,plan,self.references.__getitem__)
        self.assertEqual(before.selected.rail_label,'warm')
        self.assertEqual(after.selected.rail_label,'cool')
        self.assertEqual(after.available[0].blocked['warm-check'],'outside_tolerance')
        self.assertEqual(after.available[1].detail['binding']['installation'],1)

    # TRAP-60
    def test_conservative_scalar_history_and_full_history_have_different_valid_bounds(self):
        a,b = self.references['a'],self.references['b']
        left = derived(a,b,'ab-one')
        right = derived(a,b,'ab-two')
        authentic = evaluate(left,right,Fraction())
        old = evaluate(summarize(left),summarize(right),Fraction())
        self.assertTrue(authentic.evaluation['eligible'])
        self.assertEqual(authentic.evaluation['range'],['0','0'])
        self.assertFalse(old.evaluation['eligible'])
        self.assertEqual(old.evaluation['range'],['-8','8'])
        self.assertFalse(old.source_complete)

    def test_explanation_finds_common_and_new_calibration_sources(self):
        self.registry.replace('warm')
        new = self.registry.capture('warm',Capture('c',Fraction(5),Fraction(2)))
        base = derived(self.references['a'],self.references['b'],'original')
        correction = derived(new,self.references['b'],'corrected')
        explained = explain_pair(base,correction,Fraction(4))
        classes = {tuple(term['source']):term['disposition'] for term in explained['attribution']}
        self.assertEqual(classes[('right',1,'actual')],'cancelled')
        self.assertEqual(classes[('left',1,'actual')],'left_only')
        self.assertEqual(classes[('left',2,'actual')],'right_only')
        self.assertEqual(explained['result']['evaluation']['range'],['-4','4'])
        self.assertEqual(explained['shared_sources'],1)

    def test_audit_identifies_changed_record_fields_without_overwriting_old_evidence(self):
        a,b = self.references.values()
        measured = evaluate(a,b,Fraction(4))
        historical = measured.public()
        altered = {**historical,'evaluation':{**historical['evaluation'],'radius':'2'}}
        self.assertTrue(compare_saved(historical,measured)['verified'])
        delta = compare_saved(altered,measured)
        self.assertEqual(delta['changed'],['evaluation'])
        self.assertEqual(altered['evaluation']['radius'],'2')
        self.assertEqual(delta['current']['evaluation']['radius'],'4')
