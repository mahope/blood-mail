// Checks the signed receipt for tests that ran outside CI, in fixed parts, against exactly one commit. Usage: node verify.mjs
//
// This file, policy.json, command.sh and key.pub.pem are always the ones on main. The pull request is only read as git
// objects: nothing from it is checked out, imported or run, and no name from it reaches a shell.
// Exit 0: APPROVED. Exit 3: FULL CI REQUIRED, there is no receipt or it is not enough. Exit 1: refused, the receipt is wrong.
// Only exit 0 lets ci.yml leave anything out, so every other end of this script means that CI runs everything.
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash, verify as verifySignature } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const here = import.meta.dirname;
const read = (name) => readFileSync(join(here, name));
const policy = JSON.parse(read('policy.json'));
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');
const isSha = (s) => /^[0-9a-f]{40}$/.test(s ?? '');
const matches = (list) => (path) => list.some((r) => new RegExp(r).test(path));
const controls = matches(policy.control);
const isTest = (path) => path.endsWith('_tests.blood');
// JSON.stringify keeps a file name from starting a line of its own in the log, where the runner reads commands.
const show = (list) => list.map((x) => JSON.stringify(x)).join(', ');

class Refused extends Error {}
class Absent extends Error {}
const demand = (ok, why) => {
  if (!ok) throw new Refused(why);
};
const git = (args, input) => execFileSync('git', args, { input, maxBuffer: 1 << 30, stdio: ['pipe', 'pipe', 'pipe'] });
const fetch = (...what) => spawnSync('git', ['fetch', '-q', '--no-tags', '--depth=1', '--filter=blob:none', 'origin', ...what], { stdio: 'ignore' }).status === 0;

/** path -> { mode, oid } for every file in a commit. */
function tree(commit) {
  const files = new Map();
  for (const line of git(['ls-tree', '-r', '-z', '--full-tree', commit]).toString('utf8').split('\0')) {
    const m = /^(\d{6}) \w+ ([0-9a-f]{40})\t([^]*)$/.exec(line);
    if (m) files.set(m[3], { mode: m[1], oid: m[2] });
  }
  demand(files.size > 0, `${commit} has no files`);
  return files;
}

/** The contents of many blobs, fetched in one request. */
function blobs(oids) {
  const all = [...new Set(oids)];
  if (all.length === 0) return new Map();
  // Blobs that are already here cost nothing; a failed fetch shows up below as a missing blob.
  spawnSync('git', ['-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '-q', '--no-tags', '--no-write-fetch-head', '--filter=blob:none', '--stdin', 'origin'], { input: all.join('\n') + '\n', stdio: ['pipe', 'ignore', 'ignore'] });
  const out = git(['cat-file', '--batch'], all.join('\n') + '\n');
  const found = new Map();
  let at = 0;
  for (const oid of all) {
    const end = out.indexOf(10, at);
    const head = out.subarray(at, end).toString().split(' ');
    demand(head[0] === oid && head[1] === 'blob', `blob ${oid} is missing`);
    const size = Number(head[2]);
    found.set(oid, out.subarray(end + 1, end + 1 + size));
    at = end + 1 + size + 1;
  }
  return found;
}

const treeId = (commit) => git(['rev-parse', '--verify', `${commit}^{tree}`]).toString().trim();

const template = read('command.sh').toString('utf8').replace(/\n+$/, '');
const commandOf = (part) => sha256(`PART=${part}\n${template}`);
/** Which packages each part tests, read from the command itself, so there is one list only. */
const parts = new Map([...template.matchAll(/^P(\d)="([a-z ]+)"$/gm)].map((m) => [Number(m[1]), m[2].split(' ')]));

/** The receipt for a commit: signed, and every part of it from that commit, those files and these commands. */
function receipt(commit) {
  const ref = `refs/boat/${commit}`;
  if (!fetch(`+${ref}:${ref}`)) throw new Absent(`there is no receipt for ${commit}`);
  const files = tree(ref);
  for (const name of ['receipt.json', 'receipt.sig', 'files.txt']) demand(files.has(name), `the receipt has no ${name}`);
  const body = blobs([...files.values()].map((f) => f.oid));
  const file = (name) => body.get(files.get(name).oid);
  const json = file('receipt.json');
  demand(verifySignature(null, json, read('key.pub.pem'), file('receipt.sig')), 'the signature does not match the key on main');
  const r = JSON.parse(json);
  demand(r.version === 2 && r.repo === policy.repo, 'the receipt is for another repository');
  const list = file('files.txt');
  const got = r.parts.map((p) => p.part);
  const missing = [...parts.keys()].filter((n) => !got.includes(n));
  demand(parts.size > 0 && missing.length === 0, `part ${missing.join(' and ')} of the run is missing`);
  demand(got.length === parts.size, 'a part is there twice, or is not one of ours');
  const packages = {};
  for (const p of r.parts) {
    demand(p.commit === commit, `part ${p.part} is for another commit`);
    demand(p.tree === treeId(commit), `part ${p.part} is for another tree`);
    demand(p.files_sha256 === sha256(list), `part ${p.part} got other files than the list`);
    demand(p.command_sha256 === commandOf(p.part), `part ${p.part} ran another command than the one on main`);
    const red = Object.values(p.packages).filter((c) => c[1] !== 0).length;
    demand(p.exit_code === 0 && p.outcome === 'green' && red === 0, `part ${p.part} was red: exit ${p.exit_code}, ${red} packages with failures`);
    const want = [...parts.get(p.part), ...(p.part === policy.patchedAppPart ? ['patched app'] : [])].sort();
    demand(JSON.stringify(Object.keys(p.packages).sort()) === JSON.stringify(want), `part ${p.part} did not test exactly its packages`);
    Object.assign(packages, p.packages);
  }
  const empty = Object.keys(packages).filter((n) => !(packages[n][0] > 0));
  demand(empty.length === 0, `packages where nothing passed: ${show(empty)}`);
  const sum = (i) => Object.values(packages).reduce((n, c) => n + c[i], 0);
  const times = r.parts.map((p) => Date.parse(p.started));
  demand(times.every(Number.isFinite), 'the time of a part cannot be read');
  return { packages, passed: sum(0), skipped: sum(2), list: list.toString('utf8'), first: Math.min(...times), last: Math.max(...times), seconds: Math.max(...r.parts.map((p) => p.seconds)) };
}

/** Every file of the commit was sent, unchanged. */
function checkFiles(r, files) {
  const sent = new Map();
  for (const line of r.list.split('\n').filter(Boolean)) {
    const m = /^([0-9a-f]{64}) (644|755) ([^]+)$/.exec(line);
    demand(m, `a line in the list of files cannot be read: ${show([line.slice(0, 200)])}`);
    sent.set(m[3], { sum: m[1], mode: `100${m[2]}` });
  }
  const extra = [...sent.keys()].filter((p) => !files.has(p));
  demand(extra.length === 0, `the run got files that are not in the commit: ${show(extra.slice(0, 5))}`);
  const missing = [...files.keys()].filter((p) => !sent.has(p));
  demand(missing.length === 0, `files are missing from the run: ${show(missing.slice(0, 5))}`);
  const body = blobs([...sent.keys()].map((p) => files.get(p).oid));
  const changed = [...sent].filter(([p, s]) => files.get(p).mode !== s.mode || sha256(body.get(files.get(p).oid)) !== s.sum);
  demand(changed.length === 0, `the run had other contents than the commit has: ${show(changed.slice(0, 5).map(([p]) => p))}`);
  return sent.size;
}

/** The green run that main itself passed: its own receipt, or that of the merged branch when the tree is the same. */
function mainReceipt(main) {
  const parents = [...git(['cat-file', 'commit', main]).toString().split('\n\n')[0].matchAll(/^parent ([0-9a-f]{40})$/gm)].map((m) => m[1]);
  for (const commit of [main, ...parents.slice(1)]) {
    try {
      if (commit !== main) demand(fetch(commit), 'gone');
      const r = receipt(commit);
      if (treeId(commit) === treeId(main)) return r;
    } catch (e) {
      if (!(e instanceof Refused || e instanceof Absent)) throw e;
    }
  }
  throw new Absent(`main (${main}) has no green receipt to compare with`);
}

function check({ head, base, main, now = Date.now() }) {
  demand(isSha(head) && isSha(base) && isSha(main), 'head, base and main must be full commit ids');
  demand(fetch(head) && fetch(base), 'the commits cannot be read');
  const [files, before, onMain] = [head, base, main].map(tree);
  const differs = (a, b) => [...new Set([...a.keys(), ...b.keys()])].filter((p) => a.get(p)?.oid !== b.get(p)?.oid || a.get(p)?.mode !== b.get(p)?.mode);
  const changed = differs(before, files);

  const checks = (p) => /^\.(forgejo|github|gitea)\//.test(p);
  const own = changed.filter(checks);
  demand(own.length === 0, `the pull request changes the checks themselves, so they cannot approve it: ${show(own)}`);
  const links = [...files].filter(([, f]) => !f.mode.startsWith('100')).map(([p]) => p);
  demand(links.length === 0, `links and submodules are not supported: ${show(links)}`);

  const [tests, mainTests] = [files, onMain].map((t) => [...t.keys()].filter(isTest));
  const gone = mainTests.filter((p) => !files.has(p));
  const added = tests.filter((p) => !onMain.has(p));
  console.log(`test files: ${tests.length} here, ${mainTests.length} on main`);
  for (const p of gone) {
    const to = added.find((q) => files.get(q).oid === onMain.get(p).oid);
    console.log(`  ${to ? 'RENAMED' : 'DELETED'} ${show([p])}${to ? ` -> ${show([to])}` : ''}`);
  }
  for (const p of added) console.log(`  new ${show([p])}`);

  // An older branch has an older ci.yml, and that one decides what CI leaves out.
  const older = differs(onMain, files).filter(checks);
  if (older.length > 0) return { full: `the checks on main are newer than here; merge main into the branch: ${show(older)}` };
  // The branch may lack a change to these that is on main, so both comparisons count.
  const ruling = [...new Set([...changed, ...differs(onMain, files)])].filter(controls);
  if (ruling.length > 0) return { full: `these decide what the tests do: ${show(ruling)}` };

  const r = receipt(head);
  demand((r.last - now) / 3_600_000 <= 0.1, 'the receipt is from the future');
  const age = (now - r.first) / 3_600_000;
  if (!(age <= policy.maxAgeHours)) return { full: `the receipt is ${age.toFixed(1)} hours old` };
  const sent = checkFiles(r, files);

  const m = mainReceipt(main);
  const fewer = Object.keys(m.packages).filter((n) => !(r.packages[n]?.[0] >= m.packages[n][0]));
  demand(fewer.length === 0, `fewer tests passed than on main: ${fewer.map((n) => `${n} ${m.packages[n][0]} -> ${r.packages[n]?.[0] ?? 0}`).join(', ')}`);
  demand(r.skipped <= m.skipped, `more tests are skipped than on main: ${r.skipped} against ${m.skipped}`);
  return { ok: `${r.passed} passed, ${r.skipped} skipped, ${Object.keys(r.packages).length} test runs in ${parts.size} parts (main: ${m.passed}, ${m.skipped} skipped); ${sent} files equal to the commit; the longest part took ${r.seconds} s` };
}

try {
  const { HEAD_SHA: head, BASE_SHA: base, MAIN_SHA: main } = process.env;
  const result = check({ head, base, main });
  console.log(result.ok ? `APPROVED ${head}: ${result.ok}` : `FULL CI REQUIRED: ${result.full}`);
  process.exitCode = result.ok ? 0 : 3;
} catch (e) {
  // Anything unexpected is refused too, never a pass.
  if (e instanceof Absent) console.log(`FULL CI REQUIRED: ${e.message}`);
  else console.log(`REFUSED: ${e instanceof Refused ? e.message : `${e.name}: ${String(e.message).split('\n')[0]}`}`);
  process.exitCode = e instanceof Absent ? 3 : 1;
}
