// Alejandro Montejo de Luna | MIT
'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const b=require('./bounds.cjs');
const {assess}=require('./gate.cjs');
const read=f=>require('node:fs').readFileSync(require('node:path').join(__dirname,f),'utf8').replace(/\r\n/g,'\n');
const raw=read('data/day.csv'), days=b.parse(raw), evidence=read('data/from_hours.csv');
const {daily,metrics,candidates}=b.study(days,evidence);

test('daily and hourly evidence align across both user groups',()=>{
  assert.deepEqual(metrics.source,{days:731,hours:17379,shortDays:76,trips:3292679});
  assert.throws(()=>b.reconcile(days,evidence.replace('331,654,985','330,655,985')),/mismatch/);
});
test('impossible calendar and broken account totals are rejected',()=>{
  assert.throws(()=>b.parse(raw.replace('2011-01-01','2011-01-02')),/calendar/);
  assert.throws(()=>b.parse(raw.replace('331,654,985','331,654,984')),/identity/);
  assert.throws(()=>b.parse(raw.replace('1,0,6,0,2,','1,0,6,1,2,')),/day type/);
});
test('synthetic shift preserves individual distributions but changes the relationship',()=>{
  assert.deepEqual(metrics.alignment,{originalPP:17.74,syntheticPP:8.82,sameMarginals:true});
});
test('unpenalised intercept and one penalised feature',()=>{
  const w=b.fit([{x:[1,-1],y:1},{x:[1,1],y:5}]);
  assert.ok(Math.abs(w[0]-3)<1e-9 && Math.abs(w[1]-4/3)<1e-9);
});
test('finite rank, ties and insufficient history',()=>{
  assert.equal(b.quantile([1,4,4,2],.6),4);
  assert.throws(()=>b.quantile([1,2],.9),/insufficient/);
});
test('altering all future labels cannot change prior forecasts or the choice',()=>{
  const changed=days.map(d=>d.date<'2012-07-01'?d:{...d,cnt:d.cnt+250,registered:d.registered+250});
  for (const q of [.90,.92,.94,.95]) {
    const before=b.replay(days,q), after=b.replay(changed,q);
    assert.deepEqual(before.slice(0,182),after.slice(0,182));
    assert.deepEqual({...before[182],actual:0},{...after[182],actual:0});
  }
  const altered=candidates.map(c=>({...c,test:Math.PI}));
  assert.equal(b.choose(altered).key,metrics.winner.key);
  assert.equal(b.choose([]),null);
});
test('validation search and locked second half',()=>{
  assert.equal(candidates.length,24);
  assert.equal(metrics.winner.key,'pooled');
  assert.equal(metrics.winner.q,.94);
  assert.equal(daily.filter(r=>r.chosen===null).length,182);
  const {pooled,chosen,byDay}=metrics.scores;
  assert.equal(pooled.all.misses,19);
  assert.equal(chosen.all.misses,8);
  assert.equal(chosen.working.misses,3);
  assert.equal(chosen.off.misses,5);
  assert.ok(byDay.all.coverage>=90 && !b.passes(byDay));
  assert.ok(b.passes(chosen) && !b.passes(pooled));
});
function payload(key) {
  const rows=daily.filter(r=>r.chosen!==null);
  return {from:rows[0].date,through:rows.at(-1).date,
    days:rows.map((r,i)=>({date:r.date,holiday:!!days[547+i].holiday,limit:r[key],actual:r.actual}))};
}
test('batch adapter accepts selected limits and flags both baselines',()=>{
  assert.deepEqual(assess(payload('chosen')),{action:'PASS',metrics:metrics.scores.chosen});
  assert.equal(assess(payload('pooled')).action,'REVIEW');
  assert.equal(assess(payload('byDay')).action,'REVIEW');
});
test('truncation, repeated date, missing outcome and short history',()=>{
  const p=payload('chosen');
  assert.throws(()=>assess({...p,days:p.days.slice(1)}));
  assert.equal(assess({...p,through:p.from,days:p.days.slice(0,1)}).action,'REVIEW');
  p.days[1].date=p.from;
  assert.throws(()=>assess(p));
  const bad=payload('chosen');
  bad.days[0].actual=null;
  assert.throws(()=>assess(bad));
});
