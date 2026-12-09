from dataclasses import dataclass
from fractions import Fraction

EXACT_BITS = 9600


class Invalid(ValueError):
    pass


def fit(value):
    if max(value.numerator.bit_length(),value.denominator.bit_length())>EXACT_BITS:
        raise Invalid('exact value exceeds archive precision capacity')
    return value


@dataclass(frozen=True, order=True, slots=True)
class Source:
    fixture: str
    installation: int
    channel: str = 'actual'

    def row(self):
        return [self.fixture,self.installation,self.channel]


@dataclass(frozen=True, slots=True)
class Term:
    source: Source
    weight: Fraction

    def row(self):
        return [*self.source.row(),str(self.weight)]


@dataclass(frozen=True, slots=True)
class Signal:
    position: Fraction
    terms: tuple
    depth: int = 0

    def half_width(self):
        return fit(sum((abs(item.weight) for item in self.terms),Fraction()))

    def interval(self):
        amount = self.half_width()
        return fit(self.position-amount),fit(self.position+amount)

    def report(self):
        low,high = self.interval()
        return {'nominal':str(self.position),'radius':str(self.half_width()),'range':[str(low),str(high)]}

    def row(self):
        return {**self.report(),'terms':[item.row() for item in self.terms],'depth':self.depth}


@dataclass(frozen=True, slots=True)
class Tolerance:
    maximum: Fraction

    def permits(self, signal):
        lo,hi = signal.interval()
        return -self.maximum<=lo and hi<=self.maximum
