// Alejandro Montejo de Luna | MIT
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const b = require('../bounds.cjs');
const {issue} = require('./issue.cjs');
const {sample} = require('./example.cjs');
const {replay, gaps, strategies, report, vector} = require('./experiment.cjs');
const file = s => fs.readFileSync(path.join(__dirname, '..', s), 'utf8');
const days = b.parse(file('data/day.csv'));
const {trace, results} = report();
const july = days.findIndex(d => d.date === '2012-07-01');
const scenario = (gap, method) => trace.filter(r => r.method === method && r.gap === gap);

test('all no-delay controls reproduce every original point and selected limit', () => {
  const csv = file('results/daily.csv').trim().split(/\r?\n/).slice(183).map(s => s.split(','));
  for (const method of strategies) {
    const rows = scenario(0, method);
    assert.deepEqual(rows.map(r => [r.date, r.point, r.limit]),
      csv.map(r => [r[0], Number(r[2]), Number(r[10])]));
  }
});

test('withheld counts cannot be read, even during a month-boundary refit', () => {
  for (const gap of gaps) {
    const sealed = days.slice(0, july+1).map((r, i) => {
      if (i < july-gap) return r;
      const hidden = {...r};
      for (const k of ['cnt','registered','casual']) {
        Object.defineProperty(hidden, k, {get(){throw Error('withheld outcome');}});
      }
      return hidden;
    });
    for (const method of strategies) {
      const row = replay(sealed, gap, method).at(-1);
      const full = scenario(gap, method)[0];
      assert.deepEqual([row.point, row.limit, row.knownThrough], [full.point, full.limit, full.knownThrough]);
    }
  }
});

test('same weekday fill uses only closed observations and keeps the target calendar', () => {
  const available = Array.from({length:35}, (_,k) => ({cnt:1000*k}));
  const t = {date:'2012-07-01', weekday:0, holiday:1};
  const v = vector(available,t,2,'train_fill',false);
  assert.equal(v[3], 29);
  assert.equal(v[4], 30);
  assert.equal(v[7], 1);
  assert.deepEqual(v.slice(8), [0,0,0,0,0,0]);
  assert.equal(vector(available,t,7,'shift',false)[3], 34);
});

test('selection excludes late June closes and holds a separate 90% target per group', () => {
  assert.deepEqual(results.filter(r => r.selected).map(r => [r.gap,r.method,r.cutoff]), [
    [0,'serve_fill','2012-06-30'], [1,'train_fill','2012-06-29'],
    [2,'train_fill','2012-06-28'], [7,'serve_fill','2012-06-23']]);
  const [base, aligned, shift] = results.filter(r => r.gap === 2).map(r => r.julDec);
  assert.deepEqual([base.all.misses, aligned.all.misses, shift.all.misses], [15,11,12]);
  assert.deepEqual([base.off.misses, aligned.off.misses, shift.off.misses], [4,5,6]);
  assert.ok(shift.mae < aligned.mae && shift.off.coverage < 90 && shift.action === 'REVIEW');
  assert.ok(aligned.action === 'PASS' && base.action === 'PASS');
});

test('paired outcomes show improvements and regressions, not only net change', () => {
  const a = scenario(2,'serve_fill'), c = scenario(2,'train_fill');
  const pairs = [[0,0],[0,0]];
  a.forEach((v,i) => {
    assert.equal(v.date,c[i].date);
    assert.equal(v.actual,c[i].actual);
    pairs[Number(v.actual > v.limit)][Number(c[i].actual > c[i].limit)]++;
  });
  assert.deepEqual(pairs, [[166,3],[7,8]]);
});

test('closed history and future calendar alone reproduce live-style snapshots', () => {
  for (const gap of gaps) for (const method of strategies) {
    const rows = scenario(gap, method);
    for (const row of [rows[0],rows[35],rows.at(-1)]) {
      const input = sample(row.date,gap,method);
      assert.ok(input.calendar.every(r => !Object.hasOwn(r, 'count')));
      const {actual, holiday, ...issued} = row;
      assert.deepEqual(issue(input), {action:'SHADOW', ...issued});
    }
  }
});

test('reject date shifts, invalid flags, future counts, wrong horizons and unknown keys', () => {
  for (const mutate of [
    p => {p.closed[1].date = p.closed[0].date;},
    p => {p.calendar[1].date = '2012-02-30';},
    p => {p.calendar[0].count = 7;},
    p => {p.closed[0].holiday = '0';},
    p => {p.closed[100].count = -1;},
    p => {p.target = p.calendar[0].date;},
    p => {p.method = 'invented';},
    p => {p.note = 'private';},
    p => {p.calendar.unshift(p.closed.pop());}
  ]) {
    const p = sample();
    mutate(p);
    assert.throws(() => issue(p));
  }
});

test('exit codes are safe to automate and do not echo raw inputs', () => {
  for (const [input, code, action] of [
    [JSON.stringify(sample()),0,'SHADOW'], [JSON.stringify(sample('2011-07-01')),2,'REVIEW'],
    ['{"private":"SYNTHETIC_MARKER"}',1,'INVALID'], ['{',1,'INVALID'],
    [' '.repeat(1024*1024+1),1,'INVALID']
  ]) {
    const child = spawnSync(process.execPath,[path.join(__dirname,'issue.cjs')],{input,encoding:'utf8',timeout:15000});
    assert.equal(child.status,code);
    assert.equal(JSON.parse(child.stdout).action,action);
    assert.doesNotMatch(child.stdout + child.stderr,/SYNTHETIC_MARKER|stack|Error:|holiday/);
  }
});
