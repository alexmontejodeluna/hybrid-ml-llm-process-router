// Alejandro Montejo de Luna | MIT
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {parse,aggregate,study}=require('./bounds.cjs');

function render(days,evidence) {
  const {metrics,candidates,daily}=study(days,evidence);
  const names=Object.keys(daily[0]);
  const csv=[names.join(','),...daily.map(r=>names.map(k=>r[k]).join(','))].join('\n')+'\n';
  return {'metrics.json':JSON.stringify(metrics,null,2)+'\n',
          'candidates.json':JSON.stringify(candidates,null,2)+'\n','daily.csv':csv};
}

if (require.main===module) {
  const read=f=>fs.readFileSync(path.join(__dirname,f),'utf8').replace(/\r\n/g,'\n');
  const days=parse(read('data/day.csv'));
  const evidence=read('data/from_hours.csv');
  const files=render(days,evidence);
  const rows=files['daily.csv'].trim().split('\n');
  const names=rows.shift().split(',');
  const test=rows.slice(182).map(line=>Object.fromEntries(line.split(',').map((v,i)=>[names[i],i?Number(v):v])));
  const svg=require('./figure.cjs').figure(test);
  files['limits.svg']=svg;
  files['index.html']=read('viewer.html.in').replace('%%FIGURE%%',svg).replace('%%ROWS%%',JSON.stringify(test));
  const flag=process.argv[2] || '--check';
  if (flag==='--hours') {
    const observed=aggregate(parse(fs.readFileSync(process.argv[3],'utf8'),true));
    if (observed!==evidence) throw Error('hourly evidence differs');
    console.log('Hourly source reproduced the cached counts.');
  }
  if (flag==='--out' && process.argv[3]) {
    fs.mkdirSync(process.argv[3]);
    for (const [name,content] of Object.entries(files)) {
      fs.writeFileSync(path.join(process.argv[3],name),content,{flag:'wx'});
    }
  } else if (flag==='--check' || flag==='--hours') {
    for (const [name,content] of Object.entries(files)) {
      if (read('results/'+name)!==content) throw Error('regression in '+name);
    }
    console.log('Daily forecasts, candidate selection and metrics match.');
  } else throw Error('usage: node run.cjs [--check | --out NEW_DIR | --hours PATH_TO_HOUR_CSV]');
  const scores=JSON.parse(files['metrics.json']).scores;
  console.table(Object.fromEntries(Object.entries(scores).map(([k,s])=>[k,s.all])));
}
module.exports={render};
