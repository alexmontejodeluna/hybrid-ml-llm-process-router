// Alejandro Montejo de Luna | MIT
'use strict';
const sum = a => a.reduce((x,y) => x+y,0);
const avg = a => sum(a)/a.length;
const round = n => Number(n.toFixed(2));
const check = (ok, why) => { if (!ok) throw Error(why); };
const DAY = 86400000;
const fields = 'instant,dteday,season,yr,mnth,holiday,weekday,workingday,weathersit,temp,atemp,hum,windspeed,casual,registered,cnt';

function parse(text, hourly=false) {
  const lines = text.trimEnd().split(/\r?\n/);
  const header = hourly ? fields.replace('mnth,','mnth,hr,') : fields;
  check(lines.shift()===header && lines.length, 'unexpected UCI layout');
  const keys = header.split(',');
  let last = null;
  return lines.map((line,i) => {
    const values = line.split(','), r = {};
    check(values.length===keys.length, 'width');
    keys.forEach((k,j) => {
      const v = values[j];
      if (k==='dteday') { r.date = v; return; }
      const continuous = ['temp','atemp','hum','windspeed'].includes(k);
      check((continuous ? /^\d+(\.\d+)?$/ : /^\d+$/).test(v), 'numeric field '+k);
      r[k] = Number(v);
      check(continuous ? r[k]<=1 : Number.isSafeInteger(r[k]), 'range '+k);
    });
    const d = new Date(r.date+'T00:00:00Z');
    check(Number.isFinite(+d) && d.toISOString().slice(0,10)===r.date, 'date');
    check(r.instant===i+1 && r.yr===d.getUTCFullYear()-2011 &&
      r.mnth===d.getUTCMonth()+1 && r.weekday===d.getUTCDay(), 'calendar');
    check(r.holiday<=1 && r.workingday===Number(r.weekday>0 && r.weekday<6 && !r.holiday), 'day type');
    check(r.season>=1 && r.season<=4 && r.weathersit>=1 && r.weathersit<=4, 'category');
    check(r.casual+r.registered===r.cnt, 'count identity');
    if (hourly) check(r.hr<24, 'hour');
    const time = +d + (hourly ? r.hr*3600000 : 0);
    check(last===null || (hourly ? time>last : time-last===DAY), 'timeline');
    last = time;
    return r;
  });
}

// Rebuild the compact daily evidence from the separate hourly source.
function aggregate(hours) {
  const map = new Map();
  for (const h of hours) {
    if (!map.has(h.date)) map.set(h.date,[h.date,h.workingday,0,0,0,0]);
    const a = map.get(h.date);
    check(a[1]===h.workingday,'hourly day type');
    a[2]++; a[3]+=h.casual; a[4]+=h.registered; a[5]+=h.cnt;
  }
  return 'date,work,hours,casual,registered,total\n'+[...map.values()].map(a=>a.join(',')).join('\n')+'\n';
}

function reconcile(days, text) {
  const rows = text.trimEnd().split(/\r?\n/);
  check(rows.shift()==='date,work,hours,casual,registered,total' && rows.length===days.length,'evidence');
  const hours = rows.map((row,i) => {
    const d=days[i], n=Number(row.split(',')[2]);
    check(Number.isInteger(n) && n>0 && n<=24 &&
      row===[d.date,d.workingday,n,d.casual,d.registered,d.cnt].join(','),'hourly mismatch '+d.date);
    return n;
  });
  return {days:days.length,hours:sum(hours),shortDays:hours.filter(n=>n<24).length,trips:sum(days.map(d=>d.cnt))};
}

function gap(rows) {
  const share = w => {
    const g=rows.filter(d=>d.workingday===w);
    return sum(g.map(d=>d.casual))/sum(g.map(d=>d.cnt));
  };
  return round(100*(share(0)-share(1)));
}

function stress(rows) {
  // Synthetic date-join error. Rotate the three counts together by one day.
  const shifted=rows.map((d,i)=>{
    const {casual,registered,cnt}=rows.at(i-1);
    return {...d,casual,registered,cnt};
  });
  for (const k of ['casual','registered','cnt']) {
    const sorted = a=>a.map(d=>d[k]).sort((x,y)=>x-y).join(',');
    check(sorted(rows)===sorted(shifted),'marginal changed');
  }
  check(shifted.every(d=>d.casual+d.registered===d.cnt),'broken counts');
  return {originalPP:gap(rows),syntheticPP:gap(shifted),sameMarginals:true};
}

// Calendar known at issue time. Only prior closes supply volume features.
function features(history,{date,weekday,holiday}) {
  check(history.length===28,'history');
  const lag=n=>history.at(-n).cnt/1000;
  const level=n=>avg(history.slice(-n).map(r=>r.cnt))/1000;
  const a=2*Math.PI*(Date.parse(date)/DAY)/365.25;
  return [1,level(7),level(28),lag(1),lag(7),Math.cos(a),Math.sin(a),holiday,
    ...[1,2,3,4,5,6].map(k=>Number(weekday===k))];
}

// Ridge, lambda=1. An augmented QR solve by Givens rotations avoids matrix inversion.
function fit(rows) {
  const p=rows[0].x.length;
  const R=Array.from({length:p},(_,i)=>Array.from({length:p+1},(_,j)=>Number(i===j && i>0)));
  for (const {x,y} of rows) {
    const v=[...x,y];
    for (let i=0;i<p;i++) {
      if (!v[i]) continue;
      const norm=Math.hypot(R[i][i],v[i]), c=R[i][i]/norm, s=v[i]/norm;
      for (let j=i;j<=p;j++) {
        const old=R[i][j];
        R[i][j]=c*old+s*v[j];
        v[j]=c*v[j]-s*old;
      }
    }
  }
  const b=Array(p).fill(0);
  for (let i=p-1;i>=0;i--) {
    let v=R[i][p];
    for (let k=i+1;k<p;k++) v-=R[i][k]*b[k];
    b[i]=v/R[i][i];
  }
  return b;
}

function quantile(a,q) {
  const rank=Math.ceil((a.length+1)*q);
  check(q>0 && q<1 && rank<=a.length,'insufficient calibration');
  return [...a].sort((x,y)=>x-y)[rank-1];
}

const rules=['fixed','pooled','byDay','relative','relativeByDay','mean7Relative'];
function replay(days,q=0.90) {
  check(days[0]?.date==='2011-01-01' && days[243]?.date==='2011-09-01' &&
        days[365]?.date==='2012-01-01','unexpected split');
  const train=[], errors=[], out=[];
  let weights;
  for (let i=28;i<days.length;i++) {
    const {date,weekday,holiday,workingday:work}=days[i];
    const x=features(days.slice(i-28,i),{date,weekday,holiday});
    if (i>=243) {
      if (date.endsWith('-01')) weights=fit(train);
      const point=Math.max(1,Math.round(sum(weights.map((b,k)=>b*x[k]))));
      const naive=Math.max(1,Math.round(x[1]*1000));
      if (i>=365) {
        const recent=errors.slice(-90), same=recent.filter(r=>r.work===work);
        const upper=(pool,key='error',base=point,scale=1)=>{
          const margin=quantile(pool.map(r=>r[key]),q)*scale;
          return Math.max(0,Math.ceil(base+margin-1e-9));
        };
        const limits={
          point, fixed:upper(errors.slice(0,122)), pooled:upper(recent), byDay:upper(same),
          relative:upper(recent,'rate',point,point), relativeByDay:upper(same,'rate',point,point),
          mean7Relative:upper(recent,'naiveRate',naive,naive)
        };
        out.push({date,work,...limits,actual:days[i].cnt});
      }
      // Today's observation is made available only after today's forecast.
      const y=days[i].cnt;
      errors.push({work,error:y-point,rate:(y-point)/point,naiveRate:(y-naive)/naive});
    }
    train.push({x,y:days[i].cnt});
  }
  return out;
}

function score(rows,k) {
  check(rows.length,'empty segment');
  const diff=rows.map(r=>r[k]-r.actual);
  const n=diff.length, misses=diff.filter(d=>d<0).length;
  const spare=sum(diff.map(d=>Math.max(0,d))), short=sum(diff.map(d=>Math.max(0,-d)));
  return {days:n,misses,coverage:round(100*(n-misses)/n),meanSpare:round(spare/n),
    meanShort:round(short/n),pinball90:round((spare+9*short)/(10*n))};
}
function split(rows,k) {
  return {all:score(rows,k),working:score(rows.filter(r=>r.work),k),off:score(rows.filter(r=>!r.work),k)};
}
const passes=s=>[s.working,s.off].every(g=>g.misses*10<=g.days);
function choose(candidates) {
  return candidates.filter(c=>passes(c.validation))
    .sort((a,b)=>a.validation.all.meanSpare-b.validation.all.meanSpare)[0] || null;
}

function study(days,evidence) {
  const source=reconcile(days,evidence);
  check(days.at(-1).date==='2012-12-31','incomplete evaluation');
  const candidates=[], runs=new Map();
  for (const q of [.90,.92,.94,.95]) {
    const rows=replay(days,q);
    runs.set(q,rows);
    const validation=rows.filter(r=>r.date<'2012-07-01');
    for (const key of rules) candidates.push({q,key,validation:split(validation,key)});
  }
  const winner=choose(candidates);
  check(winner,'no feasible policy');
  const daily=runs.get(.90).map((r,i)=>({...r,chosen:r.date<'2012-07-01'?null:runs.get(winner.q)[i][winner.key]}));
  const test=daily.filter(r=>r.chosen!==null);
  const scores=Object.fromEntries(['point',...rules,'chosen'].map(k=>[k,split(test,k)]));
  const monthly={};
  for (const m of new Set(test.map(r=>r.date.slice(0,7)))) {
    const rows=test.filter(r=>r.date.startsWith(m));
    monthly[m]={pooled:split(rows,'pooled'),chosen:split(rows,'chosen')};
  }
  return {metrics:{source,alignment:stress(days.slice(365)),winner,scores,monthly},candidates,daily};
}
module.exports={parse,aggregate,reconcile,stress,features,fit,quantile,replay,score,split,passes,choose,study};
