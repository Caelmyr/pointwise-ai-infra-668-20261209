from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Position:
    name: str
    generation: int

    def report(self):
        return {'slot':self.name,'installation':self.generation}

    def advance(self):
        return Position(self.name,self.generation+1)


@dataclass(frozen=True, slots=True)
class Capture:
    identifier: str
    nominal: Fraction
    coefficient: Fraction

    def row(self):
        return (self.identifier,str(self.nominal),str(self.coefficient))


@dataclass(frozen=True, slots=True)
class Intent:
    label: str
    reference: str
    limit: Fraction

    def row(self):
        return (self.label,self.reference,str(self.limit))


@dataclass(frozen=True, slots=True)
class CapturePlan:
    name: str
    capture: Capture
    options: tuple
    intents: tuple
    preference: str | None

    def row(self):
        return {'ticket':self.name,'capture':self.capture.row(),'options':list(self.options),
                'intents':[item.row() for item in self.intents],'preference':self.preference}


@dataclass(frozen=True, slots=True)
class CapturePath:
    rail_label: str
    detail: dict
    issued: tuple
    blocked: dict

    def score(self, preference):
        return (len(self.issued),self.rail_label==preference)

    def row(self):
        return {'label':self.rail_label,'reading':self.detail,'eligible':list(self.issued),'blocked':self.blocked}
