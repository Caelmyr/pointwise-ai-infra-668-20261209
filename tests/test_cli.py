import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


def command(op,**fields):
    return {'op':op,**fields}


def terminal(commands,archive=None):
    arguments = [sys.executable,'-B','-m','thermallink']
    if archive:
        arguments.extend(('--archive',str(archive)))
    data = b''.join(json.dumps(item).encode()+b'\n' for item in commands)
    run = subprocess.run(arguments,cwd=ROOT,input=data,capture_output=True,check=True,timeout=10)
    if run.stderr:
        raise AssertionError(run.stderr.decode())
    return [json.loads(line) for line in run.stdout.splitlines()]


def session():
    return [json.loads(line) for line in (ROOT/'sample_data/session.ndjson').read_text().splitlines()]


class TestCli(unittest.TestCase):
    def test_normal_workbench_certificate_can_be_verified_and_reopened(self):
        commands = session()
        with TemporaryDirectory() as directory:
            archive = Path(directory)/'lab.sqlite3'
            records = terminal(commands,archive)
            restored = terminal([command('read',label='warm-check'),command('audit',label='warm-check'),
                                 command('adopt',ticket='bench'),command('adoption',id='bench')],archive)
        self.assertTrue(all(row['ok'] for row in records+restored))
        self.assertTrue(records[6]['installed'])
        self.assertEqual(records[7]['range'],['0','0'])
        self.assertEqual(records[8]['range'],['-4','4'])
        self.assertEqual(records[-2]['record'],restored[0]['record'])
        self.assertTrue(restored[1]['verified'])
        self.assertTrue(restored[2]['replay'])
        self.assertEqual(restored[3]['record']['physical']['binding']['installation'],1)

    def test_archive_preserves_source_snapshot_after_two_actual_replacements(self):
        commands = session()+[command('replace',standard='warm-local'),command('replace',standard='warm'),
                   command('reading',id='a'),command('fixtures'),command('sources',id='c')]
        responses = terminal(commands)
        self.assertTrue(all(row['ok'] for row in responses))
        self.assertEqual([row['installation'] for row in responses[-5:-3]],[2,3])
        self.assertEqual(responses[-3]['record']['binding']['installation'],1)
        first = responses[-2]['fixtures'][0]
        self.assertEqual(first['installation'],3)
        self.assertEqual(first['labels'],['warm','warm-local'])
        self.assertEqual(responses[-1]['sources'][0],['left-rail',1,'actual'])
        self.assertEqual(responses[-1]['physical_sources'],1)

    def test_exact_tolerance_compares_a_permanent_certificate_id(self):
        setup = session()[:7]
        setup += [command('certify',label='named',left='c',right='a',limit=0),
                  command('certify',label='named',left='c',right='a',limit='0/1'),
                  command('certify',label='named',left='c',right='b',limit=5),command('read',label='named')]
        results = terminal(setup)
        self.assertFalse(results[-4]['replay'])
        self.assertTrue(results[-3]['replay'])
        self.assertFalse(results[-2]['ok'])
        self.assertIn('already issued',results[-2]['reason'])
        self.assertEqual(results[-1]['record']['from'],['c','a'])

    def test_bulk_partial_conflict_adds_no_measurements_and_next_record_is_live(self):
        starter, *_ = session()
        batch = command('bulk',rows=[['a','warm',1,'2/7'],['z','warm',2,4],['a','warm',8,3]])
        valid = {**batch,'rows':batch['rows'][:2]}
        output = terminal([starter,batch,command('inventory'),valid,
                          command('catalog',family='reading',after='',limit=1),command('reading',id='z')])
        self.assertFalse(output[1]['ok'])
        self.assertEqual(output[2]['counts'],{'control':1})
        self.assertEqual(output[3]['saved'],2)
        self.assertEqual(output[4]['next_after'],'a')
        self.assertEqual(output[5]['record']['nominal'],'2')

    def test_archived_preview_replay_keeps_original_proposal_and_limits_public(self):
        planned = session()[:6]
        repeated = {**planned[-1],'nominal':'5/1','coefficient':'4/2'}
        replies = terminal([*planned,command('replace',standard='warm'),repeated,
                            command('ticket',id='bench'),command('limits')])
        self.assertTrue(replies[-3]['preview_replay'])
        self.assertEqual(replies[-3]['alternatives'],replies[5]['alternatives'])
        self.assertEqual(replies[-2]['record']['plan']['capture'],['c','5','2'])
        self.assertEqual(replies[-1]['frame_bytes'],4*1024*1024)
        self.assertEqual(replies[-1]['intent_count'],32)

    def test_unrelated_read_of_absent_data_returns_without_blocking_stream(self):
        packets = [command('reading',id='missing'),command('ticket',id='none'),command('read',label='none'),
                   command('audit',label='none'),command('limits')]
        output = terminal(packets)
        self.assertEqual([row['line'] for row in output],list(range(1,6)))
        self.assertEqual([row['found'] for row in output[:4]],[False]*4)
        self.assertTrue(output[-1]['ok'])

    def test_opaque_old_derived_records_can_be_audited_without_inventing_axes(self):
        import sqlite3

        setup = session()[:5]
        with TemporaryDirectory() as directory:
            archive = Path(directory)/'lab.sqlite3'
            terminal(setup,archive)
            records = [dict(id=name,kind='derived',nominal='0',radius='4',depth=1) for name in ('older','old')]
            with sqlite3.connect(archive) as handle:
                handle.executemany('INSERT INTO entries VALUES (?,?,?)',
                                   [('reading',record['id'],json.dumps(record)) for record in records])
            response = terminal([command('sources',id='older'),
                command('certify',label='strict',left='older',right='old',limit=0),
                command('certify',label='conservative',left='older',right='old',limit=8),
                command('audit',label='conservative'),command('read',label='strict')],archive)
        self.assertEqual(response[0]['archive_only'],1)
        self.assertEqual(response[0]['physical_sources'],0)
        self.assertEqual(response[1]['range'],['-8','8'])
        self.assertFalse(response[1]['eligible'])
        self.assertTrue(response[2]['eligible'])
        self.assertFalse(response[2]['complete_provenance'])
        self.assertTrue(response[3]['verified'])
        self.assertFalse(response[4]['found'])

    def test_normal_terminal_stays_available_while_pipe_is_open(self):
        from select import select

        arguments = [sys.executable,'-B','-m','thermallink']
        with subprocess.Popen(arguments,cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as child:
            try:
                operations = [command('status'),*session()[:5],command('status')]
                for index, operation in enumerate(operations,start=1):
                    child.stdin.write(json.dumps(operation).encode()+b'\n')
                    child.stdin.flush()
                    self.assertTrue(select([child.stdout],[],[],3)[0])
                    reply = json.loads(child.stdout.readline())
                    self.assertEqual(reply['line'],index)
                    self.assertTrue(reply['ok'])
                child.stdin.close()
                self.assertEqual(child.wait(timeout=3),0)
                self.assertEqual(child.stderr.read(),b'')
            finally:
                if child.poll() is None:
                    child.kill()
        self.assertEqual(reply['counts']['reading'],2)
        self.assertEqual(reply['limits']['options'],16)
        self.assertEqual(len(reply['fixtures']),2)

    def test_many_actual_readings_remain_independently_searchable_by_sorted_cursor(self):
        standard = session()[0]
        records = [[f'capture-{i:02d}','warm',str(i),f'{i+5}/7'] for i in reversed(range(54))]
        actual = terminal([standard,command('bulk',rows=records),command('catalog',family='reading',after='',limit=40),
                           command('catalog',family='reading',after='capture-39',limit=40),
                           command('reading',id='capture-53'),command('inventory')])
        self.assertTrue(all(reply['ok'] for reply in actual))
        self.assertEqual(actual[1]['first'],'capture-53')
        self.assertEqual(actual[1]['last'],'capture-00')
        self.assertEqual(len(actual[1]['key_digest']),64)
        self.assertEqual(actual[2]['next_after'],'capture-39')
        self.assertEqual(actual[3]['keys'],[f'capture-{i:02d}' for i in range(40,54)])
        self.assertIsNone(actual[3]['next_after'])
        self.assertEqual(actual[4]['record']['nominal'],'53')
        self.assertEqual(actual[5]['counts']['reading'],54)

    def test_actual_explanation_uses_unaffected_source_and_identifies_common_cancellation(self):
        base = session()[:7]
        explain = command('explain',left='a',right='c',limit=0)
        first, after = terminal([*base,explain,command('replace',standard='warm'),explain])[-3::2]
        self.assertEqual(first['result'],after['result'])
        self.assertEqual(after['shared_sources'],1)
        self.assertEqual(after['attribution'][0]['source'],['left-rail',1,'actual'])
        self.assertEqual(after['attribution'][0]['disposition'],'cancelled')
