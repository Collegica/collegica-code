#!/usr/bin/env python3
"""Mock-only lifecycle tests. Run under an OS network-denying sandbox.

All subprocesses inherit a PATH containing only local stubs and selected
non-networking utilities; the tested scripts are copied into a temporary tree.
"""
import json
import os
import signal
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent

STUB = r'''#!/usr/bin/python3
import json, os, pathlib, signal, sys, time
name=pathlib.Path(sys.argv[0]).name
args=sys.argv[1:]
with open(os.environ['MOCK_LOG'],'a') as f: f.write(name+' '+ ' '.join(args)+'\n')
if name=='docker' and os.environ.get('MOCK_ARGV_LOG'):
 with open(os.environ['MOCK_ARGV_LOG'],'a') as f: f.write(json.dumps(args)+'\n')
if name=='nvidia-smi':
 print(os.environ.get('GPU','200')); sys.exit(int(os.environ.get('GPU_STATUS','0')))
if name=='awk':
 if '-v' in args:
  if 'm<1.2' in args[-1]: sys.exit(0 if os.environ.get('LOW_MEMORY')=='1' else 1)
  sys.exit(0)
 print('16.0',end=''); sys.exit(0)
if name=='sleep':
 if args==['5']:
  if os.environ.get('HANG')=='1':
   ready=pathlib.Path(os.environ['MOCK_CHILD_PID'])
   deadline=time.monotonic()+2.0
   while not ready.exists() and time.monotonic()<deadline: time.sleep(0.01)
   if not ready.exists(): sys.exit(91)
  time.sleep(0.05)
 sys.exit(0)
if name=='timeout':
 status=int(os.environ.get('TIMEOUT_STATUS','0'))
 if status==0: pathlib.Path(os.environ['MOCK_OUTPUT']).write_text('synthetic replay complete')
 sys.exit(status)
if name=='curl': sys.exit(0)
if name=='docker':
 if os.environ.get('CLEANUP_FAIL') == ' '.join(args[:2]): sys.exit(29)
 if args[:1]==['ps']: print('app1 app1\napp2 app2'); sys.exit(0)
 if args[:1]==['inspect']: print('ollama-id'); sys.exit(0)
 if args[:1]==['stop'] and args[1:]==['app2'] and os.environ.get('STOP_FAIL')=='1': sys.exit(25)
 if args[:2]==['network','create']:
  if os.environ.get('CONFLICT')=='network': sys.exit(19)
  print('network-id'); sys.exit(0)
 if args[:2]==['network','connect'] and os.environ.get('CONNECT_FAIL')=='1': sys.exit(23)
 if args[:1]==['run']:
  target='carla' if 'col9-carla' in args else 'client'
  if os.environ.get('CONFLICT')==target: sys.exit(19)
  print(target+'-id'); sys.exit(0)
 if args[:1]==['exec'] and 'drive.py' in args:
  if os.environ.get('HANG')=='1':
   signal.signal(signal.SIGTERM, signal.SIG_IGN)
   pathlib.Path(os.environ['MOCK_CHILD_PID']).write_text(str(os.getpid()))
   time.sleep(60)
  if os.environ.get('LOW_MEMORY')=='1': time.sleep(1)
  status=int(os.environ.get('BATCH_STATUS','0'))
  if status==0: pathlib.Path(os.environ['MOCK_OUTPUT']).write_text('synthetic batch complete')
  sys.exit(status)
 if args[:1]==['cp']:
  path=pathlib.Path(args[-1])
  if os.environ.get('FIXTURE'):
   out=path.parent; legacy=out/'recorder-tmp'; legacy.mkdir(exist_ok=True); (legacy/'other.log').write_text('other invocation')
   recorder=out/'recorder'; recorder.mkdir(exist_ok=True); (recorder/'prior.log').write_text('prior result')
   if os.environ['FIXTURE']=='collision': (recorder/'synthetic.log').write_bytes(b'prior\x00bytes')
  if os.environ.get('CLEANUP_FAIL')=='cp': sys.exit(29)
  path.mkdir(parents=True,exist_ok=True); (path/'synthetic.log').write_text('mock recorder'); sys.exit(0)
 sys.exit(0)
sys.exit(99)
'''

class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.bin = root / 'bin'; self.bin.mkdir()
        self.setup = root / 'setup'; self.setup.mkdir()
        for name in ('run.sh', 'replay.sh'):
            shutil.copyfile(HERE / name, self.setup / name)
        for name in ('docker', 'curl', 'nvidia-smi', 'awk', 'sleep', 'timeout'):
            p = self.bin / name; p.write_text(STUB); p.chmod(0o755)
        for name, target in {'dirname':'/usr/bin/dirname', 'grep':'/usr/bin/grep',
                             'mkdir':'/bin/mkdir', 'chmod':'/bin/chmod',
                             'rm':'/bin/rm', 'mv':'/bin/mv', 'ln':'/bin/ln', 'mktemp':'/usr/bin/mktemp'}.items():
            os.symlink(target, self.bin / name)
        self.log = root / 'calls'; self.output = root / 'output'; self.child_pid = root / 'child.pid'; self.run_count = 0; self.replay_count = 0

    def run_script(self, script, replay_label=None, **extra):
        env = {'PATH': str(self.bin), 'MOCK_LOG': str(self.log), 'MOCK_OUTPUT': str(self.output), 'MOCK_CHILD_PID': str(self.child_pid),
               'PAUSE_REGEX': '^app', **extra}
        args = ['/bin/bash', str(self.setup / script)]
        if script == 'run.sh':
            self.run_count += 1
            label = 'synthetic' if self.run_count == 1 else f'synthetic-{self.run_count}'
            self.current_out = self.setup / 'out' / label
            args += [label, '--example']
        elif script == 'replay.sh':
            self.replay_count += 1
            if replay_label is not None:
                args.append(replay_label)
            elif self.replay_count > 1:
                args.append(f'shots-mock-{self.replay_count}')
        proc = subprocess.Popen(args, env=env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, start_new_session=True)
        try:
            stdout, stderr = proc.communicate(timeout=6 if extra.get('HANG') else 15)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            self.fail('script failed to cancel a hung mock command within 6 seconds')
        result = subprocess.CompletedProcess(args, proc.returncode, stdout, stderr)
        return result, self.log.read_text().splitlines() if self.log.exists() else []

    def test_invalid_gpu_refuses_without_mutations(self):
        for script in ('run.sh', 'replay.sh'):
            for val, status in (('', '0'), ('200\n300', '0'), ('200', '1')):
                with self.subTest(script=script, gpu=val, status=status):
                    if self.log.exists(): self.log.unlink()
                    result, log = self.run_script(script, GPU=val, GPU_STATUS=status)
                    self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertFalse(any(x.startswith(('docker ', 'curl ')) for x in log), log)

    def test_network_conflict_only_restores_successfully_stopped(self):
        for script in ('run.sh', 'replay.sh'):
            with self.subTest(script=script):
                if self.log.exists(): self.log.unlink()
                result, log = self.run_script(script, CONFLICT='network')
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('docker network rm col9net', log)
                self.assertFalse(any(x.startswith('docker rm -f') for x in log), log)
                self.assertIn('docker start app1', log); self.assertIn('docker start app2', log)
                self.assertFalse(any(x.startswith('curl ') for x in log), log)

    def test_partial_stop_restores_only_successful(self):
        for script in ('run.sh', 'replay.sh'):
            with self.subTest(script=script):
                if self.log.exists(): self.log.unlink()
                result, log = self.run_script(script, STOP_FAIL='1')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('docker start app1', log); self.assertNotIn('docker start app2', log)
                self.assertFalse(any(x.startswith('docker network create') for x in log), log)

    def test_partial_startup_only_owned_resources(self):
        for script in ('run.sh', 'replay.sh'):
            with self.subTest(script=script):
                if self.log.exists(): self.log.unlink()
                result, log = self.run_script(script, CONFLICT='client')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('docker rm -f carla-id', log)
                self.assertNotIn('docker rm -f col9-client', log)
                self.assertNotIn('docker rm -f client-id', log)
                self.assertIn('docker network rm network-id', log)

    def test_carla_name_conflict_does_not_remove_existing_container(self):
        for script in ('run.sh', 'replay.sh'):
            with self.subTest(script=script):
                if self.log.exists(): self.log.unlink()
                result, log = self.run_script(script, CONFLICT='carla')
                self.assertEqual(result.returncode, 19)
                self.assertFalse(any(x.startswith('docker rm -f') for x in log), log)
                self.assertIn('docker network rm network-id', log)

    def test_batch_failure_preserved_and_watchdog_cancelled(self):
        result, log = self.run_script('run.sh', BATCH_STATUS='17')
        self.assertEqual(result.returncode, 17, result.stdout + result.stderr)
        self.assertIn('docker rm -f client-id', log); self.assertIn('docker rm -f carla-id', log)
        self.assertEqual(log.count('docker rm -f client-id'), 1)
        self.assertFalse(any(x.startswith('curl ') for x in log), log)

    def test_replay_timeout_preserved(self):
        result, log = self.run_script('replay.sh', TIMEOUT_STATUS='124')
        self.assertEqual(result.returncode, 124, result.stdout + result.stderr)
        self.assertIn('docker rm -f client-id', log); self.assertIn('docker network rm network-id', log)

    def test_watchdog_signal_has_single_owner_cleanup(self):
        result, log = self.run_script('run.sh', LOW_MEMORY='1')
        self.assertEqual(result.returncode, 143, result.stdout + result.stderr)
        self.assertEqual(log.count('docker rm -f client-id'), 1)
        self.assertEqual(log.count('docker rm -f carla-id'), 1)

    def test_watchdog_cancels_hung_foreground(self):
        result, log = self.run_script('run.sh', LOW_MEMORY='1', HANG='1')
        self.assertEqual(result.returncode, 143, result.stdout + result.stderr)
        self.assertTrue(self.child_pid.exists(), 'hung mock never started')
        with self.assertRaises(ProcessLookupError): os.kill(int(self.child_pid.read_text()), 0)
        self.assertEqual(log.count('docker rm -f client-id'), 1)
        self.assertIn('docker start app2', log)

    def test_watchdog_cancels_hung_child_without_parent_term_delivery(self):
        # Simulate the observed symptom, without assuming why Linux lost the trap.
        shell_env = self.setup / 'suppress-parent-term.bash'
        shell_env.write_text(
            'kill() {\n'
            '  if [[ "$1" == -TERM && "$2" == "$$" ]]; then return 0; fi\n'
            '  builtin kill "$@"\n'
            '}\n'
        )
        result, calls = self.run_script('run.sh', LOW_MEMORY='1', HANG='1',
                                        BASH_ENV=str(shell_env))
        self.assertEqual(result.returncode, 143, result.stdout + result.stderr)
        self.assertTrue(self.child_pid.exists())
        with self.assertRaises(ProcessLookupError):
            os.kill(int(self.child_pid.read_text()), 0)
        for action in ('docker rm -f client-id', 'docker rm -f carla-id',
                       'docker network rm network-id', 'docker start app1', 'docker start app2'):
            self.assertEqual(calls.count(action), 1, calls)

    def test_cleanup_failures_surface_without_masking_primary(self):
        for script, failure in (('run.sh', 'cp'), ('run.sh', 'network disconnect'), ('run.sh', 'rm -f'),
                                ('run.sh', 'network rm'), ('run.sh', 'start app1'),
                                ('replay.sh', 'rm -f'), ('replay.sh', 'network rm'),
                                ('replay.sh', 'start app1')):
            for primary in (False, True):
                with self.subTest(script=script, failure=failure, primary=primary):
                    if self.log.exists(): self.log.unlink()
                    extra = {'CLEANUP_FAIL': failure}
                    if primary: extra['BATCH_STATUS' if script == 'run.sh' else 'TIMEOUT_STATUS'] = '17' if script == 'run.sh' else '124'
                    result, log = self.run_script(script, **extra)
                    self.assertEqual(result.returncode, (17 if script == 'run.sh' else 124) if primary else 1, result.stderr)
                    self.assertIn('cleanup', result.stderr.lower())
                    self.assertIn('docker start app2', log)

    def test_used_output_label_refused_before_services_or_evidence_writes(self):
        out = self.setup / 'out' / 'synthetic'
        recorder = out / 'recorder'; recorder.mkdir(parents=True)
        episode = out / 'episode.jsonl'; episode.write_bytes(b'old episode\x00bytes')
        recording = recorder / 'drive.log'; recording.write_bytes(b'old recording\x00bytes')
        before = {p.relative_to(out): p.read_bytes() for p in out.rglob('*') if p.is_file()}
        result, calls = self.run_script('run.sh')
        after = {p.relative_to(out): p.read_bytes() for p in out.rglob('*') if p.is_file()}
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(after, before)
        self.assertFalse(any(x.startswith(('docker ', 'curl ', 'nvidia-smi ')) for x in calls), calls)
        self.assertIn('already', result.stderr.lower())

    def test_replay_refuses_existing_output_without_service_calls(self):
        shots = self.setup / 'out' / 'shots'; shots.mkdir(parents=True)
        evidence = shots / 'old.png'; evidence.write_bytes(b'untouched\x00fixture')
        result, calls = self.run_script('replay.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already exists', result.stderr)
        self.assertEqual(evidence.read_bytes(), b'untouched\x00fixture')
        self.assertEqual(calls, [])

    def test_replay_rejects_symlink_and_invalid_label_before_services(self):
        paths = self.setup / 'out'; paths.mkdir()
        (paths / 'shots').symlink_to(paths / 'not-created')
        for label in (None, '../main', 'shots/other'):
            with self.subTest(label=label):
                result, calls = self.run_script('replay.sh', replay_label=label if label is not None else 'shots')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, [])
        self.assertTrue((paths / 'shots').is_symlink())
        self.assertFalse((paths / 'not-created').exists())

    def test_replay_uses_new_explicit_output_without_modifying_old(self):
        shots = self.setup / 'out' / 'shots'; shots.mkdir(parents=True)
        evidence = shots / 'old.png'; evidence.write_bytes(b'prior')
        result, calls = self.run_script('replay.sh', replay_label='shots-second')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(evidence.read_bytes(), b'prior')
        self.assertTrue((self.setup / 'out' / 'shots-second').is_dir())
        self.assertTrue(any(str(self.setup / 'out' / 'shots-second') + ':/shots' in x for x in calls), calls)

    def test_bind_mounts_stay_single_arguments_with_spaces_in_checkout_path(self):
        setup = Path(self.tmp.name) / 'checkout with spaces' / 'setup'
        setup.mkdir(parents=True)
        for name in ('run.sh', 'replay.sh'):
            shutil.copyfile(self.setup / name, setup / name)
        self.setup = setup
        argv_log = Path(self.tmp.name) / 'docker-argv'
        icd = f'{setup}/nvidia_icd.json:/etc/vulkan/icd.d/nvidia_icd.json:ro'
        for script in ('run.sh', 'replay.sh'):
            with self.subTest(script=script):
                if argv_log.exists(): argv_log.unlink()
                result, _ = self.run_script(script, MOCK_ARGV_LOG=str(argv_log))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                if script == 'run.sh':
                    expected = [[icd], [f'{setup}:/col9:ro', f'{self.current_out}:/out']]
                else:
                    expected = [[icd, f'{setup}/out/main/recorder:/replay:ro'],
                                [f'{setup}:/col9:ro', f'{setup}/out/main:/run:ro', f'{setup}/out/shots:/shots']]
                calls = [json.loads(line) for line in argv_log.read_text().splitlines()]
                mounts = [[call[i + 1] for i, arg in enumerate(call) if arg == '-v']
                          for call in calls if call[:1] == ['run']]
                self.assertEqual(mounts, expected)

    def test_recorder_staging_preserves_existing_output_and_reports_errors(self):
        stages = []
        for extra, expected in (({}, 0), ({'CLEANUP_FAIL': 'cp'}, 1),
                                ({'CLEANUP_FAIL': 'cp', 'BATCH_STATUS': '17'}, 17)):
            if self.log.exists(): self.log.unlink()
            result, log = self.run_script('run.sh', FIXTURE='prior', **extra)
            out = self.current_out; legacy = out / 'recorder-tmp'; recorder = out / 'recorder'
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual((legacy / 'other.log').read_text(), 'other invocation')
            self.assertEqual((recorder / 'prior.log').read_text(), 'prior result')
            cp = next(line for line in log if line.startswith('docker cp '))
            stage = Path(cp.rsplit(' ', 1)[-1])
            self.assertNotEqual(stage, legacy)
            self.assertFalse(stage.exists(), 'current invocation staging was not removed')
            stages.append(stage)
            if expected: self.assertIn('cleanup failed', result.stderr)
        self.assertEqual(len(set(stages)), 3)

    def test_recorder_name_collision_preserves_bytes_and_primary_status(self):
        for extra, expected in (({}, 1), ({'BATCH_STATUS': '17'}, 17)):
            if self.log.exists(): self.log.unlink()
            result, log = self.run_script('run.sh', FIXTURE='collision', **extra)
            previous = self.current_out / 'recorder' / 'synthetic.log'
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual(previous.read_bytes(), b'prior\x00bytes')
            self.assertIn('cleanup failed', result.stderr)
            self.assertIn('docker rm -f client-id', log)
            self.assertIn('docker start app2', log)
            stage = Path(next(line for line in log if line.startswith('docker cp ')).rsplit(' ', 1)[-1])
            self.assertFalse(stage.exists())

    def test_failed_connection_does_not_disconnect(self):
        result, log = self.run_script('run.sh', CONNECT_FAIL='1')
        self.assertEqual(result.returncode, 23)
        self.assertFalse(any(x.startswith('docker network disconnect') for x in log), log)
        self.assertIn('docker network rm network-id', log)

    def test_success_cleanup(self):
        for script in ('run.sh', 'replay.sh'):
            with self.subTest(script=script):
                if self.log.exists(): self.log.unlink()
                result, log = self.run_script(script)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(self.output.read_text(), 'synthetic batch complete' if script == 'run.sh' else 'synthetic replay complete')
                for line in ('docker rm -f client-id', 'docker rm -f carla-id',
                             'docker network rm network-id', 'docker start app1', 'docker start app2'):
                    self.assertIn(line, log)
                if script == 'run.sh': self.assertIn('docker network disconnect network-id ollama-id', log)
                self.assertFalse(any(x.startswith('curl ') for x in log), log)

if __name__ == '__main__': unittest.main(verbosity=2)
