from fractions import Fraction
from io import BytesIO
import json
import unittest

from thermallink.affine.service import Invalid
from thermallink.protocol import MAX_FRAME, frames, parse


def decode(body):
    return parse(json.dumps(body).encode()+b'\n')


def ticket():
    return {'op':'preview','ticket':'run','reading':'new','options':['first','second'],
            'nominal':'5/4','coefficient':'-0.25','wants':[['pass','existing','5/8']],'preferred':'second'}


class TestProtocol(unittest.TestCase):
    def test_real_plan_contains_exact_decimals_and_actual_option_labels(self):
        request = decode(ticket()).values[0]
        self.assertEqual(request.preference,'second')
        self.assertEqual(request.options,('first','second'))
        self.assertEqual(request.capture.nominal,Fraction(5,4))
        self.assertEqual(request.capture.coefficient,Fraction(-1,4))
        self.assertEqual(request.intents[0].limit,Fraction(5,8))
        self.assertEqual(request.row()['capture'],('new','5/4','-1/4'))

    def test_preview_rejects_duplicate_names_and_unavailable_preference(self):
        valid = ticket()
        for fields in ({'preferred':'absent'},{'options':['first','first']},
                       {'wants':valid['wants']*2},{'nominal':False},{'reading':'unusable id'}):
            with self.subTest(fields=fields):
                with self.assertRaises(Invalid):
                    decode({**valid,**fields})

    def test_bulk_applies_packet_and_exact_scalar_shape(self):
        commands = [['x','calibration',1,'-4/9'],['y','second','-0.5',4]]
        receipt = decode({'op':'bulk','rows':commands})
        self.assertEqual(receipt.op,'bulk')
        self.assertEqual(receipt.values[0][0][0],'calibration')
        self.assertEqual(receipt.values[0][0][1].coefficient,Fraction(-4,9))
        self.assertEqual(receipt.values[0][1][1].nominal,Fraction(-1,2))
        with self.assertRaises(Invalid):
            decode({'op':'bulk','rows':[]})

    def test_full_frame_is_one_message_then_extra_byte_dropped(self):
        body = b'{"op":"limits"}'
        correct = body+b' '*(MAX_FRAME-1-len(body))+b'\n'
        too_large = correct[:-1]+b' \n'
        end = b'{"op":"fixtures"}\n'
        messages = list(frames(BytesIO(correct+too_large+end)))
        self.assertEqual(len(messages),3)
        self.assertEqual(messages[1],(2,None))
        self.assertEqual(parse(messages[0][1]).op,'limits')
        self.assertEqual(parse(messages[2][1]).op,'fixtures')

    def test_catalog_and_audit_fields_remain_unambiguous(self):
        self.assertEqual(decode({'op':'catalog','family':'report','after':'','limit':40}).values,('report','',40))
        self.assertEqual(decode({'op':'audit','label':'one'}).values,('one',))
        for message in ({'op':'catalog','family':'control','after':'','limit':3},
                        {'op':'catalog','family':'reading','after':'','limit':41},{'op':'audit','id':'one'}):
            with self.subTest(message=message):
                with self.assertRaises(Invalid):
                    decode(message)

    def test_invalid_wire_or_wrong_shape_yields_one_invalid_request(self):
        for raw in [b'{}',b'[]',b'{"op":"read","op":"reading"}', b'\xee\xee',
                    b'{"op":"limits","undocumented":null}']:
            with self.subTest(raw=raw):
                with self.assertRaises(Invalid):
                    parse(raw)
