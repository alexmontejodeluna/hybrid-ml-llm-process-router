// Alejandro Montejo de Luna | MIT
'use strict';
const {split,passes}=require('./bounds.cjs');

// Local batch adapter. Require the declared period in full and refuse duplicates.
// Only output aggregate performance, never the raw payload or exception text.
function assess({from,through,days}) {
  function midnight(date) {
    if (typeof date!=='string' || !/^\d{4}-\d\d-\d\d$/.test(date)) throw Error('date');
    const t=Date.parse(date);
    if (!Number.isFinite(t) || new Date(t).toISOString().slice(0,10)!==date) throw Error('date');
    return t;
  }
  const start=midnight(from), end=midnight(through);
  if (!Array.isArray(days) || !days.length || 1+(end-start)/86400000!==days.length) {
    throw Error('incomplete date range');
  }
  const rows=days.map(({date,holiday,limit,actual},i)=>{
    const t=midnight(date);
    if (t!==start+i*86400000 || typeof holiday!=='boolean') throw Error('calendar');
    if (![actual,limit].every(n=>Number.isSafeInteger(n) && n>=0 && n<=1e9)) throw Error('count');
    const w=new Date(t).getUTCDay();
    return {work:Number(!holiday && w>0 && w<6),limit,actual};
  });
  const work=rows.filter(r=>r.work).length;
  if (Math.min(work,rows.length-work)<20) return {action:'REVIEW',reason:'short sample'};
  const metrics=split(rows,'limit');
  return {action:passes(metrics)?'PASS':'REVIEW',metrics};
}

if (require.main===module) {
  try {
    const result=assess(JSON.parse(require('node:fs').readFileSync(0,'utf8')));
    console.log(JSON.stringify(result));
    process.exitCode=result.action==='PASS'?0:2;
  } catch {
    console.log(JSON.stringify({action:'INVALID'}));
    process.exitCode=1;
  }
}
module.exports={assess};
