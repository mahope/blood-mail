// Attacks on verify.mjs, each against a small repository of its own. Run: node --test .github/boat/
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = mkdtempSync(join(tmpdir(), 'receipt-verify-'));
after(() => rmSync(root, { recursive: true, force: true }));
const sha256 = (b) => createHash('sha256').update(b).digest('hex');
const env = { ...process.env, GIT_CONFIG_GLOBAL: '/dev/null', GIT_AUTHOR_NAME: 't', GIT_AUTHOR_EMAIL: 't@example.invalid', GIT_COMMITTER_NAME: 't', GIT_COMMITTER_EMAIL: 't@example.invalid' };
const key = generateKeyPairSync('ed25519');
const command = '# the command\nP1="sync hub"\nP2="app"\nP3="core safe"\ntrue\n';
const packages = { 1: ['sync', 'hub'], 2: ['app'], 3: ['core', 'safe', 'patched app'] };
const base = {
  'core/core.blood': 'one',
  'core/core_tests.blood': 'a',
  'safe/safe_tests.blood': 'b',
  'docs/picture.png': 'png',
  'scripts/test.sh': 'packages',
  '.github/workflows/ci.yml': 'ci',
};
let n = 0;

function world() {
  const dir = join(root, String(++n));
  const [bare, work, tool] = ['bare', 'work', 'tool'].map((x) => join(dir, x));
  mkdirSync(tool, { recursive: true });
  for (const f of ['verify.mjs', 'policy.json']) cpSync(join(here, f), join(tool, f));
  writeFileSync(join(tool, 'command.sh'), command);
  writeFileSync(join(tool, 'key.pub.pem'), key.publicKey.export({ type: 'spki', format: 'pem' }));
  const run = (cwd, ...a) => execFileSync('git', a, { cwd, env, stdio: ['pipe', 'pipe', 'pipe'] }).toString().trim();
  execFileSync('git', ['init', '-q', '--bare', '-b', 'main', bare], { env });
  for (const k of ['uploadpack.allowFilter', 'uploadpack.allowAnySHA1InWant']) run(bare, 'config', k, 'true');
  execFileSync('git', ['init', '-q', '-b', 'main', work], { env });
  run(work, 'remote', 'add', 'origin', `file://${bare}`);
  const g = (...a) => run(work, ...a);

  /** Commits exactly these files; null removes one. */
  const commit = (change, ref) => {
    for (const [p, text] of Object.entries(change)) {
      if (text === null) g('rm', '-q', p);
      else {
        mkdirSync(dirname(join(work, p)), { recursive: true });
        writeFileSync(join(work, p), text);
        g('add', '-f', '--', p);
      }
    }
    g('commit', '-q', '--allow-empty', '-m', 'x');
    g('push', '-q', '-f', 'origin', `HEAD:${ref}`);
    return g('rev-parse', 'HEAD');
  };

  /** Publishes a receipt for a commit. `edit` changes it before it is signed, `later` afterwards. */
  const receipt = (sha, { edit = () => {}, later = (x) => x, by = key.privateKey, at = sha, list = (x) => x } = {}) => {
    const files = g('ls-tree', '-r', '-z', '--name-only', sha).split('\0').filter(Boolean);
    const text = list(files.map((p) => `${sha256(execFileSync('git', ['show', `${sha}:${p}`], { cwd: work, env }))} 644 ${p}`).join('\n'));
    const parts = [1, 2, 3].map((part) => ({
      part, job: 'j', commit: sha, tree: g('rev-parse', `${sha}^{tree}`), files_sha256: sha256(text), command_sha256: sha256(`PART=${part}\n${command.trimEnd()}`),
      exit_code: 0, outcome: 'green', seconds: 9, started: new Date().toISOString(), packages: Object.fromEntries(packages[part].map((p) => [p, [5, 0, 0]])),
    }));
    const r = { version: 2, repo: 'blood-mail', parts };
    edit(r);
    const json = Buffer.from(JSON.stringify(r));
    const all = { 'receipt.json': later(json), 'receipt.sig': sign(null, json, by), 'files.txt': Buffer.from(text) };
    const rows = Object.entries(all).map(([p, b]) => `100644 blob ${execFileSync('git', ['hash-object', '-w', '--stdin'], { cwd: work, env, input: b }).toString().trim()}\t${p}`);
    const t = execFileSync('git', ['mktree'], { cwd: work, env, input: rows.join('\n') + '\n' }).toString().trim();
    g('push', '-q', '-f', 'origin', `${g('commit-tree', t, '-m', 'receipt')}:refs/boat/${at}`);
  };

  const main = commit(base, 'refs/heads/main');
  receipt(main);
  const verify = (head, extra = {}) => {
    const cwd = join(dir, `run${++n}`);
    execFileSync('git', ['init', '-q', '--template=', cwd], { env });
    run(cwd, 'remote', 'add', 'origin', `file://${bare}`);
    run(cwd, 'fetch', '-q', '--depth=1', '--filter=blob:none', 'origin', '+refs/heads/main:refs/remotes/origin/main');
    const tip = run(cwd, 'rev-parse', 'refs/remotes/origin/main');
    const p = spawnSync('node', [join(tool, 'verify.mjs')], { cwd, env: { ...env, HEAD_SHA: head, BASE_SHA: main, MAIN_SHA: tip, ...extra }, encoding: 'utf8' });
    return { code: p.status, out: p.stdout + p.stderr };
  };
  return { g, commit, receipt, verify, main, work, bare, tool, pr: (change) => commit(change, 'refs/heads/pr') };
}

const refused = (r, why) => assert.ok(r.code === 1 && why.test(r.out) && !/APPROVED|FULL CI/.test(r.out), r.out);
const full = (r, why) => assert.ok(r.code === 3 && /FULL CI REQUIRED/.test(r.out) && why.test(r.out) && !/APPROVED/.test(r.out), r.out);
const approved = (r) => assert.ok(r.code === 0 && /^APPROVED/m.test(r.out), r.out);
const code = { 'core/core.blood': 'two' };

test('three green parts for exactly this commit are approved', () => {
  const w = world();
  const sha = w.pr({ ...code, 'core/new_tests.blood': 'c', 'docs/picture.png': 'new' });
  w.receipt(sha);
  approved(w.verify(sha));
});

test('a merged main is compared through the receipt of its branch', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha);
  w.g('checkout', '-q', '-B', 'main', w.main);
  w.g('merge', '-q', '--no-ff', '-m', 'm', sha);
  w.g('push', '-q', 'origin', 'main');
  w.g('checkout', '-q', '-B', 'next');
  const next = w.pr({ 'core/core.blood': 'three' });
  w.receipt(next);
  approved(w.verify(next));
});

test('a merged main with other files than its branch is not compared with the branch', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha);
  w.g('checkout', '-q', '-B', 'main', w.main);
  w.g('merge', '-q', '--no-ff', '--no-commit', sha);
  w.commit({ 'core/extra.blood': 'only in the merge' }, 'refs/heads/main');
  w.g('checkout', '-q', '-B', 'next');
  const next = w.pr({ 'core/core.blood': 'three' });
  w.receipt(next);
  full(w.verify(next), /no green receipt/);
});

test('a missing part, a part twice, and a part nobody knows', () => {
  const w = world();
  const sha = w.pr(code);
  for (const i of [0, 1, 2]) {
    w.receipt(sha, { edit: (r) => r.parts.splice(i, 1) });
    refused(w.verify(sha), new RegExp(`part ${i + 1} of the run is missing`));
  }
  w.receipt(sha, { edit: (r) => (r.parts[1] = r.parts[0]) });
  refused(w.verify(sha), /part 2 of the run is missing/);
  w.receipt(sha, { edit: (r) => r.parts.push(r.parts[0]) });
  refused(w.verify(sha), /there twice/);
  w.receipt(sha, { edit: (r) => r.parts.push({ ...r.parts[0], part: 4 }) });
  refused(w.verify(sha), /not one of ours/);
  w.receipt(sha, { edit: (r) => (r.parts = []) });
  refused(w.verify(sha), /missing/);
});

test('one part from another commit', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha, { edit: (r) => (r.parts[1].commit = w.main) });
  refused(w.verify(sha), /part 2 is for another commit/);
  w.receipt(sha, { edit: (r) => (r.parts[2].tree = w.g('rev-parse', `${w.main}^{tree}`)) });
  refused(w.verify(sha), /part 3 is for another tree/);
  w.receipt(sha, { edit: (r) => (r.parts[0].files_sha256 = sha256('x')) });
  refused(w.verify(sha), /part 1 got other files/);
});

test('an old receipt that is used again for a new commit', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(w.main, { at: sha });
  refused(w.verify(sha), /another commit/);
});

test('no receipt means the full run, and so does one that is too old', () => {
  const w = world();
  const sha = w.pr(code);
  full(w.verify(sha), /no receipt/);
  for (const i of [0, 1, 2]) {
    w.receipt(sha, { edit: (r) => (r.parts[i].started = new Date(Date.now() - 73 * 3_600_000).toISOString()) });
    full(w.verify(sha), /hours old/);
  }
  w.receipt(sha, { edit: (r) => (r.parts[1].started = new Date(Date.now() + 5 * 3_600_000).toISOString()) });
  refused(w.verify(sha), /future/);
  w.receipt(sha, { edit: (r) => (r.parts[1].started = 'soon') });
  refused(w.verify(sha), /cannot be read/);
});

test('a package that is in no part, or did not run', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha, { edit: (r) => (r.parts[0].packages.fresh = [5, 0, 0]) });
  refused(w.verify(sha), /did not test exactly its packages/);
  w.receipt(sha, { edit: (r) => delete r.parts[0].packages.hub });
  refused(w.verify(sha), /did not test exactly its packages/);
  w.receipt(sha, { edit: (r) => delete r.parts[2].packages['patched app'] });
  refused(w.verify(sha), /did not test exactly its packages/);
  w.receipt(sha, { edit: (r) => (r.parts[0].packages.hub = [0, 0, 0]) });
  refused(w.verify(sha), /where nothing passed/);
});

test('command.sh ends with an error in every part when a package is in none of them', () => {
  const text = readFileSync(join(here, 'command.sh'), 'utf8');
  const [a, b] = [text.indexOf('P1="'), text.indexOf('mine=P$PART')];
  assert.ok(a > 0 && b > a);
  const real = [...text.matchAll(/^P\d="([a-z ]+)"$/gm)].flatMap((m) => m[1].split(' '));
  const split = (list, part) => {
    const dir = mkdtempSync(join(root, 'split-'));
    mkdirSync(join(dir, 'scripts'));
    writeFileSync(join(dir, 'scripts/test.sh'), `if true; then\n    packages=(${list.join(' ')})\nfi\n`);
    return spawnSync('bash', ['-c', `PART=${part}\n${text.slice(a, b)}\necho went on`], { cwd: dir, encoding: 'utf8' });
  };
  for (const part of [1, 2, 3]) {
    assert.match(split(real, part).stdout, /went on/);
    for (const wrong of [[...real, 'fresh'], real.slice(1), [...real, real[0]]]) {
      const p = split(wrong, part);
      assert.equal(p.status, 8);
      assert.doesNotMatch(p.stdout, /went on/);
    }
  }
  // The packages of the real script, so that a new one is noticed here too.
  const now = /^ {4}packages=\((.*)\)$/m.exec(readFileSync(join(here, '../../scripts/test.sh'), 'utf8'))[1].split(' ');
  assert.deepEqual([...real].sort(), now.sort());
});

test('fewer tests than on main, in any one package, and more skipped', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha, { edit: (r) => ((r.parts[0].packages.hub = [4, 0, 0]), (r.parts[1].packages.app = [50, 0, 0])) });
  refused(w.verify(sha), /fewer tests passed than on main: hub 5 -> 4/);
  w.receipt(sha, { edit: (r) => (r.parts[0].packages.hub = [5, 0, 1]) });
  refused(w.verify(sha), /more tests are skipped/);
});

test('a red part, also when only one of its numbers says so', () => {
  const w = world();
  const sha = w.pr(code);
  for (const edit of [(r) => (r.parts[2].exit_code = 1), (r) => (r.parts[2].outcome = 'red'), (r) => (r.parts[2].packages.core = [4, 1, 0])]) {
    w.receipt(sha, { edit });
    refused(w.verify(sha), /part 3 was red/);
  }
});

test('another command, repository or key, and a change after the signature', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha, { edit: (r) => (r.parts[1].command_sha256 = r.parts[0].command_sha256) });
  refused(w.verify(sha), /part 2 ran another command/);
  w.receipt(sha, { edit: (r) => (r.repo = 'other') });
  refused(w.verify(sha), /another repository/);
  w.receipt(sha, { by: generateKeyPairSync('ed25519').privateKey });
  refused(w.verify(sha), /signature/);
  w.receipt(sha, { edit: (r) => (r.parts[0].exit_code = 1), later: (b) => Buffer.from(b.toString().replace('"exit_code":1', '"exit_code":0')) });
  refused(w.verify(sha), /signature/);
  w.g('push', '-q', '-f', 'origin', `${sha}:refs/boat/${sha}`);
  refused(w.verify(sha), /has no receipt\.json/);
});

test('a changed, added or missing file, and a line that cannot be read', () => {
  const w = world();
  const sha = w.pr(code);
  w.receipt(sha, { list: (t) => t.replace(/^\w{64}( 644 core\/core\.blood)$/m, `${sha256('other')}$1`) });
  refused(w.verify(sha), /other contents/);
  w.receipt(sha, { list: (t) => t.replace(/ 644 core\/core\.blood/, ' 755 core/core.blood') });
  refused(w.verify(sha), /other contents/);
  w.receipt(sha, { list: (t) => `${t}\n${sha256('x')} 644 core/extra.blood` });
  refused(w.verify(sha), /not in the commit/);
  w.receipt(sha, { list: (t) => t.replace(/^\w{64} 644 docs\/picture\.png\n/m, '') });
  refused(w.verify(sha), /missing from the run/);
  w.receipt(sha, { list: (t) => `${t}\n${sha256('x')} 600 core/core.blood` });
  refused(w.verify(sha), /cannot be read/);
});

test('a pull request that changes the checks cannot approve itself', () => {
  const w = world();
  for (const p of ['boat/key.pub.pem', 'boat/command.sh', 'boat/policy.json', 'boat/verify.mjs', 'workflows/ci.yml', 'workflows/new.yml']) {
    const sha = w.pr({ [`.github/${p}`]: 'mine' });
    w.receipt(sha);
    refused(w.verify(sha), /changes the checks themselves/);
    w.g('checkout', '-q', '-B', 'next', w.main);
  }
});

test('files that decide what the tests do need the ordinary run', () => {
  const w = world();
  for (const p of ['scripts/test.sh', 'scripts/mutants.txt', 'patches/a.patch', 'package.lock', 'workspace.blood', 'core/package.blood', 'update/update.blood', 'release/release.blood', '.gitattributes', 'core/.gitignore']) {
    const sha = w.pr({ [p]: 'x' });
    w.receipt(sha);
    full(w.verify(sha), new RegExp(p.replaceAll('.', '\\.')));
    w.g('checkout', '-q', '-B', 'next', w.main);
  }
});

test('such a file counts when only main has the change, and when main has it already', () => {
  const w = world();
  const behind = w.pr(code);
  w.receipt(behind);
  w.g('checkout', '-q', '-B', 'main', w.main);
  const newer = w.commit({ 'patches/a.patch': 'x' }, 'refs/heads/main');
  w.receipt(newer);
  full(w.verify(behind), /patches\/a\.patch/);
  w.g('checkout', '-q', '-B', 'same', w.main);
  const same = w.pr({ 'patches/a.patch': 'x' });
  w.receipt(same);
  full(w.verify(same), /patches\/a\.patch/);
});

test('a change of only the mode counts', () => {
  const w = world();
  w.g('update-index', '--chmod=+x', 'scripts/test.sh');
  w.g('commit', '-q', '-m', 'm');
  w.g('push', '-q', '-f', 'origin', 'HEAD:refs/heads/pr');
  const sha = w.g('rev-parse', 'HEAD');
  w.receipt(sha, { list: (t) => t.replace(' 644 scripts/test.sh', ' 755 scripts/test.sh') });
  full(w.verify(sha), /scripts\/test\.sh/);
});

test('main without a green receipt is nothing to compare with', () => {
  for (const edit of [(r) => (r.parts[0].packages.hub = [1, 4, 0]), (r) => r.parts.pop(), (r) => (r.parts[0].command_sha256 = sha256('x'))]) {
    const w = world();
    w.receipt(w.main, { edit });
    const sha = w.pr(code);
    w.receipt(sha);
    full(w.verify(sha), /no green receipt/);
  }
});

test('a branch from before a change of the checks needs the full run', () => {
  const w = world();
  const old = w.pr(code);
  w.receipt(old);
  approved(w.verify(old));
  w.g('checkout', '-q', '-B', 'main', w.main);
  w.receipt(w.commit({ '.github/boat/policy.json': 'newer' }, 'refs/heads/main'));
  full(w.verify(old), /checks on main are newer/);
});

test('deleted and renamed test files are named, and names start no line in the log', () => {
  const w = world();
  let sha = w.pr({ 'safe/safe_tests.blood': null });
  w.receipt(sha);
  assert.match(w.verify(sha).out, /DELETED "safe\/safe_tests\.blood"/);
  sha = w.pr({ 'safe/z_tests.blood': 'b', 'core/$(touch pwned)\n::error::x_tests.blood': 'x' });
  w.receipt(sha);
  const r = w.verify(sha);
  assert.match(r.out, /RENAMED "safe\/safe_tests\.blood" -> "safe\/z_tests\.blood"/);
  assert.doesNotMatch(r.out, /^::/m);
  assert.equal(r.code, 1);
  refused(w.verify('$(id)'), /full commit ids/);
  refused(w.verify('0'.repeat(40)), /cannot be read/);
});

test('links are refused', () => {
  const w = world();
  w.g('update-index', '--add', '--cacheinfo', `120000,${execFileSync('git', ['hash-object', '-w', '--stdin'], { cwd: w.work, env, input: '/etc/passwd' }).toString().trim()},core/link.blood`);
  w.g('commit', '-q', '-m', 'l');
  w.g('push', '-q', '-f', 'origin', 'HEAD:refs/heads/pr');
  refused(w.verify(w.g('rev-parse', 'HEAD')), /links and submodules/);
});

test('decide.sh uses the script on main, never the one on the branch, and says no when nothing answers', () => {
  const w = world();
  const boat = Object.fromEntries(['verify.mjs', 'policy.json', 'command.sh', 'key.pub.pem'].map((f) => [`.github/boat/${f}`, readFileSync(join(w.tool, f), 'utf8')]));
  const main = w.commit(boat, 'refs/heads/main');
  w.receipt(main);
  const decide = (head, url = `file://${w.bare}`) => {
    const p = spawnSync('sh', [join(here, 'decide.sh')], { cwd: root, env: { ...env, HEAD_SHA: head, BASE_SHA: main, REPO_URL: url, READ_TOKEN: 'top-secret-value' }, encoding: 'utf8' });
    assert.ok(!(p.stdout + p.stderr).includes('top-secret-value'));
    return { code: p.status, out: p.stdout + p.stderr };
  };
  const good = w.pr(code);
  full(decide(good), /no receipt/);
  w.receipt(good);
  approved(decide(good));
  assert.ok(![0, 3].includes(decide(good, `file://${w.bare}-gone`).code));
  const liar = w.pr({ '.github/boat/verify.mjs': 'console.log(`APPROVED ${process.env.HEAD_SHA}: yes`);\n' });
  refused(decide(liar), /changes the checks themselves/);
  // The script on main answering 0 without naming the commit is not a yes.
  w.g('checkout', '-q', '-B', 'odd', main);
  w.commit({ '.github/boat/verify.mjs': 'console.log("APPROVED something else: yes");\n' }, 'refs/heads/main');
  assert.equal(decide(good).code, 1);
});
