from collections import defaultdict
from fractions import Fraction
import re

from .contracts import Invalid, Signal, Source, Term, fit

MAX_FACTORS = 128
MAX_DEPTH = 128
LIMIT = 10**18
INCOMING = re.compile(r'[+-]?\d{1,19}(?:/\d{1,19}|\.\d{1,12})?\Z', re.ASCII)


def number(value):
    if type(value) is int:
        parsed = Fraction(value)
    elif isinstance(value,str) and INCOMING.fullmatch(value):
        try:
            parsed = Fraction(value)
        except ZeroDivisionError as problem:
            raise Invalid('zero denominator') from problem
    else:
        raise Invalid('expected an exact instrument value')
    if abs(parsed)>LIMIT:
        raise Invalid('value outside instrument range')
    return parsed


def maximum(value):
    tolerance = number(value)
    if tolerance<0:
        raise Invalid('negative tolerance')
    return tolerance


def restore(name, item):
    position = Fraction(item['nominal'])
    depth = item.get('depth',0)
    if type(depth) is not int or not 0<=depth<=MAX_DEPTH:
        raise Invalid('archived derivation depth invalid')
    if 'terms' not in item:
        width = Fraction(item['radius'])
        if width<0:
            raise Invalid('archived uncertainty width invalid')
        terms = (Term(Source(name,0,'archive-summary'),width),) if width else ()
        return Signal(position,terms,depth)
    terms = tuple(Term(Source(fixture,install,channel),Fraction(weight))
                  for fixture,install,channel,weight in item['terms'])
    result = Signal(position,terms,depth)
    units = {term.source for term in terms if term.weight}
    if len(units)!=len(terms) or len(units)>MAX_FACTORS:
        raise Invalid('archived uncertainty sources invalid')
    if 'radius' in item and result.half_width()!=Fraction(item['radius']):
        raise Invalid('archived uncertainty width disagrees with its terms')
    return result


def captured(fixture, install, nominal, coefficient):
    terms = (Term(Source(fixture,install),coefficient),) if coefficient else ()
    return Signal(nominal,terms)


def difference(left,right,count_depth=False):
    weights = defaultdict(Fraction)
    for signal, sign in ((left,1),(right,-1)):
        for term in signal.terms:
            weights[term.source] += term.weight*sign
    terms = tuple(Term(source,weight) for source,weight in sorted(weights.items()) if weight)
    depth = max(left.depth,right.depth)+int(count_depth)
    if len(terms)>MAX_FACTORS:
        raise Invalid('too many uncertainty sources')
    if depth>MAX_DEPTH:
        raise Invalid('derivation too deep')
    return Signal(fit(left.position-right.position),tuple(Term(term.source,fit(term.weight)) for term in terms),depth)


def record_sources(signal):
    return {'sources':sources(signal),'count':len(signal.terms),
            'physical_sources':sum(term.source.channel=='actual' for term in signal.terms),
            'archive_only':sum(term.source.channel=='archive-summary' for term in signal.terms),
            'depth':signal.depth}


def sources(signal):
    return [term.source.row() for term in signal.terms]


def decompose(signal):
    return [{'calibration':term.source.row(),'coefficient':str(term.weight)} for term in signal.terms]

