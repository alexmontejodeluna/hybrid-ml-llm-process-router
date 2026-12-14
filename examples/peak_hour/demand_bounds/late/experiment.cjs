// Alejandro Montejo de Luna | MIT
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const b = require('../bounds.cjs');
const {assess} = require('../gate.cjs');
const read = file => fs.readFileSync(path.join(__dirname, '..', file), 'utf8').replace(/\r\n/g, '\n');
const strategies = ['serve_fill', 'train_fill', 'shift'];
const gaps = [0, 1, 2, 7];
const TEST = '2012-07-01';
const Q = 0.94;

function vector(closed, calendar, gap, method, fitting) {
  // For a historical training example, all its earlier closes have arrived
  // at refit time. Recreate what production saw except in the skew baseline.
  const available = closed.length;
  if (method === 'shift') {
    return b.features(closed.slice(available - 28), calendar);
  }
  const missing = (method === 'serve_fill' && fitting) ? 0 : gap;
  const history = closed.slice(available - 28 + missing);
  for (let k = 0; k < missing; k++) history.push(closed[available + k - 7]);
  return b.features(history, calendar);
}

function check(gap, method) {
  if (!gaps.includes(gap) || !strategies.includes(method)) throw Error('unsupported scenario');
}

function replay(days, gap, method) {
  check(gap, method);
  // Start cold on the first month boundary after eight months of history.
  const first = days.findIndex((d, i) => i >= 240 && d.date.endsWith('-01'));
  if (first < 0) throw Error('missing history');
  const predictions = new Map(), issued = [];
  let beta, trainedThrough;
  for (let i = first; i < days.length; i++) {
    // All reads of demand must be inside this prefix, even at monthly refit.
    const closed = days.slice(0, i - gap);
    const {date, weekday, holiday, workingday} = days[i];
    if (date.endsWith('-01')) {
      const pairs = [];
      for (let j = 28 + gap; j < closed.length; j++) {
        const {date, weekday, holiday, cnt} = closed[j];
        const end = method === 'serve_fill' ? j : j - gap;
        pairs.push({x:vector(closed.slice(0, end), {date, weekday, holiday}, gap, method, true),
                    y:cnt});
      }
      beta = b.fit(pairs);
      trainedThrough = closed.at(-1).date;
    }
    const x = vector(closed, {date, weekday, holiday}, gap, method, false);
    const raw = beta.reduce((sum, w, k) => sum + w * x[k], 0);
    const point = Math.max(1, Math.round(raw));
    predictions.set(date, point);
    if (i - gap - first < 90) continue;
    const window = closed.slice(-90);
    const errors = window.map(r => r.cnt - predictions.get(r.date));
    if (errors.length !== 90 || !errors.every(Number.isFinite)) throw Error('unclosed calibration');
    const limit = Math.max(0, point + b.quantile(errors, Q));
    issued.push({date, gap, method, work:workingday, trainedThrough, knownThrough:closed.at(-1).date,
                 calibrationFrom:window[0].date, point, limit});
  }
  return issued;
}

function score(rows) {
  const evaluation = assess({from:rows[0].date, through:rows.at(-1).date,
    days:rows.map(r => ({date:r.date, holiday:r.holiday, limit:r.limit, actual:r.actual}))});
  const mae = rows.reduce((total, r) => total + Math.abs(r.actual - r.point), 0) / rows.length;
  const metrics = b.split(rows, 'limit');
  if (JSON.stringify(evaluation.metrics) !== JSON.stringify(metrics)) throw Error('calendar mismatch');
  return {mae:Number(mae.toFixed(2)), action:evaluation.action, ...metrics};
}

function report() {
  const days = b.parse(read('data/day.csv'));
  b.reconcile(days, read('data/from_hours.csv'));
  const actuals = new Map(days.map(d => [d.date, d]));
  const results = [], trace = [];
  for (const gap of gaps) {
    for (const method of strategies) {
      // Only after issue, attach truth for scoring.
      const rows = replay(days, gap, method).map(r => ({
        ...r, actual:actuals.get(r.date).cnt, holiday:!!actuals.get(r.date).holiday
      }));
      const test = rows.filter(r => r.date >= TEST);
      // On July 1 the last gap closes of June would still be unavailable.
      const cutoff = test[0].knownThrough;
      const dev = rows.filter(r => r.date >= '2012-01-01' && r.date <= cutoff);
      results.push({gap, method, cutoff, validation:score(dev), julDec:score(test)});
      trace.push(...test);
    }
    const options = results.filter(r => r.gap === gap);
    const pick = b.choose(options);
    for (const option of options) option.selected = option === pick;
  }
  return {results, trace};
}

function render() {
  const {results, trace} = report();
  const header = Object.keys(trace[0]);
  return {
    'index.html': require('./view.cjs').page(results, trace),
    'metrics.json': JSON.stringify(results, null, 2) + '\n',
    'issued.csv': [header.join(','), ...trace.map(r => header.map(k => r[k]).join(','))].join('\n') + '\n'
  };
}

if (require.main === module) {
  const outputs = render();
  const [flag, location] = process.argv.slice(2);
  if (flag === '--out' && location) {
    fs.mkdirSync(location);
    for (const [file, body] of Object.entries(outputs)) {
      fs.writeFileSync(path.join(location, file), body, {flag:'wx'});
    }
  } else if (flag === '--check') {
    for (const [file, body] of Object.entries(outputs)) {
      if (read('late/' + file) !== body) throw Error('replay differs: ' + file);
    }
  } else if (flag !== undefined) throw Error('Use --check or --out NEW_DIR');
  console.table(JSON.parse(outputs['metrics.json']).map(({gap, method, validation, selected, julDec:s}) =>
    ({gap, method, dev:validation.action, selected, mae:s.mae, misses:s.all.misses, spare:s.all.meanSpare,
      work:s.working.coverage, off:s.off.coverage, decision:s.action})));
}
module.exports = {replay, render, report, vector, gaps, strategies};
