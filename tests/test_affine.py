from fractions import Fraction
import unittest

from thermallink.affine.contracts import Signal, Source, Term, Tolerance
from thermallink.affine.service import Invalid, captured, decompose, difference, maximum, number, restore, sources


class TestAffine(unittest.TestCase):
    # TRAP-24
    def test_opposite_signs_on_same_bank_reinforce_exact_boundary(self):
        first = captured('rail',1,Fraction(1,8),Fraction(3,7))
        second = captured('rail',1,Fraction(-1,8),Fraction(-3,7))
        observed = difference(first,second)
        self.assertEqual(observed.position,Fraction(1,4))
        self.assertEqual(observed.interval(),(Fraction(-17,28),Fraction(31,28)))
        self.assertTrue(Tolerance(Fraction(31,28)).permits(observed))
        self.assertFalse(Tolerance(Fraction(30,28)).permits(observed))
        self.assertEqual(decompose(observed),[{'calibration':['rail',1,'actual'],'coefficient':'6/7'}])

    def test_joint_shared_source_cancels_but_replaced_installation_does_not(self):
        aged = captured('rail',1,Fraction(7),Fraction(2))
        unchanged = difference(aged,aged)
        fresh = difference(aged,captured('rail',2,Fraction(7),Fraction(2)))
        self.assertEqual(unchanged.report(),{'nominal':'0','radius':'0','range':['0','0']})
        self.assertEqual(fresh.report(),{'nominal':'0','radius':'4','range':['-4','4']})
        self.assertEqual(sources(fresh),[['rail',1,'actual'],['rail',2,'actual']])

    def test_report_summaries_use_distinct_opaque_uncertainty_and_same_id_can_cancel(self):
        record = {'nominal':'0','radius':'4','depth':1}
        old = restore('old',record)
        same = difference(old,restore('old',record))
        other = difference(old,restore('other',record))
        self.assertEqual(same.half_width(),0)
        self.assertEqual(other.half_width(),8)
        self.assertEqual(old.terms[0].source.channel,'archive-summary')

    def test_large_translation_does_not_change_signed_difference(self):
        first = captured('first',1,Fraction(7,17),Fraction(1,9))
        second = captured('second',1,Fraction(5,19),Fraction(1,11))
        offset = 10**17
        moved = difference(Signal(first.position+offset,first.terms),Signal(second.position+offset,second.terms))
        self.assertEqual(moved,difference(first,second))
        self.assertEqual(moved.half_width(),Fraction(20,99))

    def test_term_manufacturing_errors_are_rejected_in_an_archive(self):
        item = captured('rail',1,Fraction(5),Fraction(2)).row()
        self.assertEqual(restore('now',item).position,5)
        invalid = [({**item,'depth':65535},'depth'),({**item,'radius':'-1'},'width'),
                   ({**item,'terms':item['terms']*2},'sources'),({'radius':'-1','nominal':'0'},'width')]
        for record,reason in invalid:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(Invalid,reason):
                    restore('x',record)

    def test_protocol_exact_integers_strings_and_fraction_bound(self):
        self.assertEqual(number('+1.2500'),Fraction(5,4))
        self.assertEqual(maximum('05/010'),Fraction(1,2))
        self.assertEqual(number(10**18),Fraction(10**18))
        for value in (True,0.5,'5/0','1e17',10**18+1):
            with self.subTest(value=value):
                with self.assertRaises(Invalid):
                    number(value)
        with self.assertRaises(Invalid):
            maximum('-1/4')

    def test_factor_and_depth_caps_do_not_mutate_valid_material(self):
        left = Signal(Fraction(),tuple(Term(Source(f's{i}',1),Fraction(1)) for i in range(128)),128)
        empty = Signal(Fraction(),())
        self.assertEqual(difference(left,left),Signal(Fraction(),(),128))
        with self.assertRaisesRegex(Invalid,'too deep'):
            difference(left,empty,count_depth=True)
        with self.assertRaisesRegex(Invalid,'too many'):
            difference(left,captured('unseen',1,Fraction(),Fraction(1)))
        self.assertEqual(left.half_width(),128)

    def test_numeric_archive_rejects_expansion_past_exact_component_limit(self):
        from thermallink.affine.contracts import EXACT_BITS

        numerator = (1<<EXACT_BITS)-1
        edge = Signal(Fraction(numerator),())
        self.assertEqual(edge.interval()[0].numerator,numerator)
        with self.assertRaisesRegex(Invalid,'precision capacity'):
            difference(edge,Signal(Fraction(-1),()),count_depth=True)
        with self.assertRaisesRegex(Invalid,'precision capacity'):
            Signal(Fraction(),(Term(Source('synthetic',1),Fraction(1,1<<EXACT_BITS)),)).interval()
