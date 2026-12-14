// Alejandro Montejo de Luna | MIT
'use strict';
const {parse} = require('../bounds.cjs');
const {gaps, strategies} = require('./experiment.cjs');
const fs = require('node:fs');
const path = require('node:path');
const days = parse(fs.readFileSync(path.join(__dirname, '../data/day.csv'), 'utf8'));

function sample(target='2012-07-01', gap=2, method='train_fill') {
  const end = days.findIndex(d => d.date === target);
  if (!gaps.includes(gap) || !strategies.includes(method) || end <= gap) throw Error('unsupported demo');
  const closed = days.slice(0, end - gap).map(d => ({date:d.date, holiday:!!d.holiday, count:d.cnt}));
  const calendar = days.slice(end - gap, end + 1).map(d => ({date:d.date, holiday:!!d.holiday}));
  return {target, method, closed, calendar};
}
if (require.main === module) {
  const [target,gap,method] = process.argv.slice(2);
  console.log(JSON.stringify(sample(target, gap === undefined ? 2 : Number(gap), method)));
}
module.exports = {sample};
