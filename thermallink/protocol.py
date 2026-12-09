from dataclasses import dataclass
import json
import re

from .affine.service import Invalid, maximum, number
from .fixture.contracts import Capture, CapturePlan, Intent

MAX_FRAME = 4*1024*1024
MAX_BATCH = 16000
MAX_INTENTS = 32
MAX_OPTIONS = 16
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,47}\Z')


@dataclass(frozen=True, slots=True)
class Command:
    op: str
    values: tuple = ()


def label(value):
    if not isinstance(value,str) or not ID.fullmatch(value):
        raise Invalid('invalid identifier')
    return value


def vector(value,least,most):
    if type(value) is not list or not least<=len(value)<=most:
        raise Invalid(f'expected list of length {least} through {most}')
    return value


def integer(value,least,most):
    if type(value) is not int or not least<=value<=most:
        raise Invalid('invalid range for integer')
    return value


def fields(document, required, optional=()):
    expected = set(required)|{'op'}
    if not expected<=document.keys() or document.keys()-expected-set(optional):
        raise Invalid('invalid fields')


def unique_pairs(pairs):
    obj = dict(pairs)
    if len(obj)!=len(pairs):
        raise Invalid('duplicate JSON field')
    return obj


def capture_item(name, nominal, coefficient):
    return Capture(label(name),number(nominal),number(coefficient))


def intents(rows):
    reports = tuple(Intent(label(name),label(reference),maximum(limit))
                    for name,reference,limit in (vector(row,3,3) for row in vector(rows,1,MAX_INTENTS)))
    if len({item.label for item in reports})!=len(reports):
        raise Invalid('duplicate report intent')
    return reports


def plan(obj):
    choices = tuple(label(choice) for choice in vector(obj['options'],2,MAX_OPTIONS))
    if len(set(choices))!=len(choices):
        raise Invalid('duplicate calibration option')
    preference = label(obj['preferred']) if 'preferred' in obj else None
    if preference is not None and preference not in choices:
        raise Invalid('preferred option not offered')
    reading = capture_item(obj['reading'],obj['nominal'],obj['coefficient'])
    return CapturePlan(label(obj['ticket']),reading,choices,intents(obj['wants']),preference)


def parse(frame):
    if frame is None:
        raise Invalid('frame exceeds 4 MiB')
    try:
        item = json.loads(frame.decode('utf-8'),object_pairs_hook=unique_pairs)
    except (ValueError,RecursionError) as error:
        raise Invalid('invalid JSON line') from error
    if type(item) is not dict:
        raise Invalid('expected request object')
    op = item.get('op')
    if op=='standard':
        fields(item,('label','slot'))
        return Command(op,(label(item['label']),label(item['slot'])))
    if op=='alias':
        fields(item,('label','new'))
        return Command(op,(label(item['label']),label(item['new'])))
    one = {'replace':'standard','adopt':'ticket','read':'label','reading':'id','audit':'label','ticket':'id','adoption':'id','sources':'id'}
    if isinstance(op,str) and op in one:
        field = one[op]
        fields(item,(field,))
        return Command(op,(label(item[field]),))
    if op=='measure':
        fields(item,('reading','standard','nominal','coefficient'))
        return Command(op,(label(item['standard']),capture_item(item['reading'],item['nominal'],item['coefficient'])))
    if op=='bulk':
        fields(item,('rows',))
        batch = tuple((label(standard),capture_item(name,nominal,coefficient))
                      for name,standard,nominal,coefficient in (vector(row,4,4) for row in vector(item['rows'],1,MAX_BATCH)))
        return Command(op,(batch,))
    if op=='preview':
        fields(item,('ticket','reading','options','nominal','coefficient','wants'),('preferred',))
        return Command(op,(plan(item),))
    if op=='derive':
        fields(item,('reading','left','right'))
        return Command(op,(label(item['reading']),label(item['left']),label(item['right'])))
    if op=='explain':
        fields(item,('left','right','limit'))
        return Command(op,(label(item['left']),label(item['right']),maximum(item['limit'])))
    if op=='certify':
        fields(item,('label','left','right','limit'))
        return Command(op,(label(item['label']),label(item['left']),label(item['right']),maximum(item['limit'])))
    if op=='catalog':
        fields(item,('family','after','limit'))
        if item['family'] not in ('reading','report','ticket','adoption'):
            raise Invalid('invalid catalog family')
        after = '' if item['after']=='' else label(item['after'])
        return Command(op,(item['family'],after,integer(item['limit'],1,40)))
    if op in ('fixtures','inventory','limits','status'):
        fields(item,())
        return Command(op)
    raise Invalid('unknown operation')


def frames(stream):
    line = 0
    while chunk := stream.readline(MAX_FRAME+1):
        line += 1
        if len(chunk)<=MAX_FRAME:
            yield line,chunk
        else:
            while chunk and not chunk.endswith(b'\n'):
                chunk = stream.readline(MAX_FRAME+1)
            yield line,None
