from fractions import Fraction

from .affine.service import Invalid, record_sources, restore
from .fixture.service import Fixtures, read_plan
from .reports.service import adjudicate, analyze, checks, compare_saved, derived, evaluate, explain_pair
from .vault.contracts import fingerprint


class Laboratory:
    def __init__(self, archive):
        self.archive = archive

    def fixtures(self):
        body = self.archive.get('control','fixtures')
        return Fixtures.restore(body) if body else Fixtures()

    def get(self, name):
        return self.archive.require('reading',name)

    def operations(self, request):
        name, values = request.op,request.values
        mutations = {'standard':self.standard,'alias':self.alias,'replace':self.replace,'measure':self.measure,
                     'bulk':self.bulk,'preview':self.preview,'adopt':self.adopt,'derive':self.derive,
                     'certify':self.certify}
        if name in mutations:
            with self.archive.transaction():
                return mutations[name](*values)
        if name=='explain':
            first,second,cap = values
            return explain_pair(self.get(first),self.get(second),cap)
        if name=='sources':
            observed = self.get(values[0])
            return {'reading':values[0],**record_sources(restore(values[0],observed))}
        if name=='limits':
            return self.limits()
        if name=='status':
            return {'counts':self.archive.inventory(),'fixtures':self.fixtures().list(),'limits':self.limits()}
        if name=='fixtures':
            return {'fixtures':self.fixtures().list()}
        if name=='inventory':
            return {'counts':self.archive.inventory()}
        if name=='catalog':
            return self.archive.page(*values)
        if name=='audit':
            return self.audit(*values)
        family = 'report' if name=='read' else name
        visible = self.archive.get(family,values[0])
        return {'id':values[0], 'found':visible is not None,'record':visible}

    def standard(self,label,slot):
        table = self.fixtures()
        actual = table.configure(label,slot)
        self.archive.update('control','fixtures',table.to_dict())
        return {'standard':label,**actual.report()}

    def alias(self,label,new):
        table = self.fixtures()
        actual = table.alias(label,new)
        self.archive.update('control','fixtures',table.to_dict())
        return {'alias':new,**actual.report()}

    def replace(self,label):
        table = self.fixtures()
        actual = table.replace(label)
        self.archive.update('control','fixtures',table.to_dict())
        return {'standard':label,**actual.report()}

    def measure(self,standard,capture):
        measured = self.fixtures().capture(standard,capture)
        self.archive.save('reading',capture.identifier,measured)
        return {'reading':capture.identifier,'detail':measured}

    def bulk(self,batch):
        table = self.fixtures()
        keys = [sample.identifier for _,sample in batch]
        entries = ((sample.identifier,table.capture(label,sample)) for label,sample in batch)
        self.archive.save_batch('reading',entries)
        return {'saved':len(keys),'first':keys[0],'last':keys[-1],'key_digest':fingerprint(keys)}

    def preview(self,plan):
        saved = self.archive.get('ticket',plan.name)
        if saved:
            if saved['plan']!=plan.row() and fingerprint(saved['plan'])!=fingerprint(plan.row()):
                raise Invalid('ticket already stored')
            return {'ticket':plan.name,**saved['measurement'],'preview_replay':True}
        if self.archive.get('reading',plan.capture.identifier):
            raise Invalid('reading already stored')
        computed = analyze(self.fixtures(),plan,self.get).row()
        record = {'plan':plan.row(),'measurement':computed}
        self.archive.save('ticket',plan.name,record)
        return {'ticket':plan.name,**computed,'preview_replay':False}

    def adopt(self, ticket):
        issued = self.archive.get('adoption',ticket)
        if issued:
            return {**issued,'replay':True}
        stored = self.archive.require('ticket',ticket)
        plan = read_plan(stored['plan'])
        stage = self.fixtures()
        current = analyze(stage,plan,self.get)
        chosen = current.selected
        if not chosen.issued:
            return {'ticket':ticket,'installed':False,'preview':stored['measurement']['preview'],
                    'supported':[],'selected':chosen.row(),'alternatives':[path.row() for path in current.available],
                    'replay':False}
        measured = stage.capture(chosen.rail_label,plan.capture)
        self.archive.save('reading',plan.capture.identifier,measured)
        supported = [name for name,report in checks(measured,plan.intents,self.get) if report.evaluation['eligible']]
        result = {'ticket':ticket,'installed':True,'reading':plan.capture.identifier,
                  'selected':chosen.rail_label,'preview':stored['measurement']['preview'],
                  'physical':measured,'supported':supported}
        self.archive.save('adoption',ticket,result)
        return {**result,'replay':False}

    def derive(self, name, left, right):
        signed = derived(self.get(left),self.get(right),name)
        self.archive.save('reading',name,signed)
        return {'reading':name,'detail':signed}

    def certify(self,name,left,right,limit):
        return adjudicate(self.archive,name,self.get(left),self.get(right),limit)

    def limits(self):
        from .affine.contracts import EXACT_BITS
        from .affine.service import MAX_DEPTH, MAX_FACTORS
        from .protocol import MAX_BATCH, MAX_FRAME, MAX_INTENTS, MAX_OPTIONS

        return {'frame_bytes':MAX_FRAME,'batch_measurements':MAX_BATCH,'intent_count':MAX_INTENTS,
                'options':MAX_OPTIONS,'maximum_factors':MAX_FACTORS,'maximum_derivation_depth':MAX_DEPTH,
                'exact_component_bits':EXACT_BITS}

    def audit(self,name):
        existing = self.archive.get('report',name)
        if not existing:
            return {'id':name,'found':False}
        first,second = existing['from']
        scope = Fraction(existing['limit'])
        new = evaluate(self.get(first),self.get(second),scope)
        proof = compare_saved(existing,new)
        return {'id':name,'found':True,'record':existing,**proof}
