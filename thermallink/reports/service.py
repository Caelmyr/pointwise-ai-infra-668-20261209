from ..affine.contracts import Tolerance
from ..affine.service import Invalid, decompose, difference, restore
from ..fixture.contracts import CapturePath
from .contracts import Decision, Preview


def evaluate(first, second, cap):
    left = restore(first['id'],first)
    right = restore(second['id'],second)
    diff = difference(left,right)
    provenance = all(term.source.channel=='actual' for term in (*left.terms,*right.terms))
    result = {**diff.report(),'eligible':Tolerance(cap).permits(diff)}
    return Decision((first['id'],second['id']),str(cap),result,decompose(diff),provenance)


def checks(captured, intents, get):
    for request in intents:
        result = evaluate(captured,get(request.reference),request.limit)
        yield request.label,result


def analyze(fixtures, plan, get):
    ranked = []
    for label in plan.options:
        applied = fixtures.capture(label,plan.capture)
        supported = []
        blocked = {}
        for request in plan.intents:
            reference = get(request.reference)
            try:
                result = evaluate(applied,reference,request.limit)
            except Invalid as problem:
                blocked[request.label] = str(problem)
                continue
            if result.evaluation['eligible']:
                supported.append(request.label)
            else:
                blocked[request.label] = 'outside_tolerance'
        ranked.append(CapturePath(label,applied,tuple(supported),blocked))
    preferred = max(ranked,key=lambda item:item.score(plan.preference))
    return Preview(preferred,tuple(ranked))


def derived(first, second, name):
    left = restore(first['id'],first)
    right = restore(second['id'],second)
    measured = difference(left,right,count_depth=True)
    return {'id':name,'kind':'derived','parents':[first['id'],second['id']],**measured.row()}


def summarize(measured):
    compact = ('id','kind','nominal','radius','range','depth')
    return {key:measured[key] for key in compact}


def compare_saved(stored, recalculated):
    current = recalculated.public()
    changed = sorted(key for key in stored if stored[key]!=current.get(key))
    return {'verified':not changed,'changed':changed,'current':current}


def explain_pair(first, second, cap):
    left = restore(first['id'],first)
    right = restore(second['id'],second)
    left_factors = {term.source:term.weight for term in left.terms}
    right_factors = {term.source:term.weight for term in right.terms}
    attribution = []
    for source in sorted(left_factors.keys()|right_factors.keys()):
        a = left_factors.get(source,0)
        b = right_factors.get(source,0)
        if a and b:
            disposition = 'combined' if a!=b else 'cancelled'
        elif a:
            disposition = 'left_only'
        else:
            disposition = 'right_only'
        attribution.append({'source':source.row(),'left':str(a),'right':str(b),
                            'remainder':str(a-b),'disposition':disposition})
    result = evaluate(first,second,cap)
    return {'attribution':attribution,'result':result.public(),
            'preliminary_widths':[str(left.half_width()),str(right.half_width())],
            'shared_sources':sum(item['disposition'] in ('combined','cancelled') for item in attribution),
            'uncertain_archive_summaries':sum(item['source'][2]=='archive-summary' for item in attribution)}


def adjudicate(archive, name, left, right, cap):
    result = evaluate(left,right,cap)
    existing = archive.get('report',name)
    if existing and existing!=result.public():
        raise Invalid('certificate label already issued')
    if result.evaluation['eligible'] and existing is None:
        archive.save('report',name,result.public())
    return {'certificate':name,**result.visible(),'replay':existing is not None}
