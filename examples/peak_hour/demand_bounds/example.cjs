// Alejandro Montejo de Luna | MIT
'use strict';
const fs=require('node:fs'), path=require('node:path');
const {parse}=require('./bounds.cjs');
const read=f=>fs.readFileSync(path.join(__dirname,f),'utf8');
const holidays=new Map(parse(read('data/day.csv')).map(d=>[d.date,!!d.holiday]));
const lines=read('results/daily.csv').trim().split(/\r?\n/);
const header=lines.shift().split(',');
const key=process.argv[2] || 'chosen';
if (!['chosen','pooled','byDay'].includes(key)) throw Error('choose chosen, pooled or byDay');
const days=lines.map(line=>line.split(',')).filter(v=>v[0]>='2012-07-01').map(v=>({
  date:v[0], holiday:holidays.get(v[0]), limit:Number(v[header.indexOf(key)]),
  actual:Number(v[header.indexOf('actual')])
}));
console.log(JSON.stringify({from:days[0].date,through:days.at(-1).date,days}));
