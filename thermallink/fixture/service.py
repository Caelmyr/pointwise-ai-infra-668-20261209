from fractions import Fraction

from .contracts import Capture, CapturePlan, Intent, Position
from ..affine.service import Invalid, captured


class Fixtures:
    def __init__(self, aliases=None, installations=None):
        self.aliases = aliases if aliases is not None else {}
        self.installations = installations if installations is not None else {}

    def to_dict(self):
        return {'aliases':self.aliases,'installed':self.installations}

    @classmethod
    def restore(cls, body):
        return cls(body['aliases'],body['installed'])

    def configure(self, label, slot):
        if label in self.aliases:
            raise Invalid('name already registered')
        if slot in self.installations:
            raise Invalid('fixture already registered')
        self.aliases[label] = slot
        self.installations[slot] = 1
        return Position(slot,1)

    def alias(self, old, new):
        if new in self.aliases:
            raise Invalid('name already registered')
        position = self.locate(old)
        self.aliases[new] = position.name
        return position

    def locate(self, label):
        if label not in self.aliases:
            raise Invalid('unknown calibration label')
        slot = self.aliases[label]
        return Position(slot,self.installations[slot])

    def replace(self, label):
        advanced = self.locate(label).advance()
        self.installations[advanced.name] = advanced.generation
        return advanced

    def capture(self, label, reading):
        position = self.locate(label)
        signal = captured(position.name,position.generation,reading.nominal,reading.coefficient)
        return {'id':reading.identifier,'kind':'capture','label':label,'binding':position.report(),**signal.row()}

    def list(self):
        ordered = sorted(self.installations)
        return [{'slot':slot,'installation':self.installations[slot],
                 'labels':sorted(label for label,name in self.aliases.items() if name==slot)} for slot in ordered]


def read_plan(body):
    identifier,nominal,coefficient = body['capture']
    capture = Capture(identifier,Fraction(nominal),Fraction(coefficient))
    requested = tuple(Intent(label,reference,Fraction(limit)) for label,reference,limit in body['intents'])
    return CapturePlan(body['ticket'],capture,tuple(body['options']),requested,body['preference'])
