// Alejandro Montejo de Luna | MIT
'use strict';
const {replay, gaps, strategies} = require('./experiment.cjs');
const DAY = 86400000;

function requireValid(value) {
  if (!value) throw Error('invalid request');
}

function fields(record, names) {
  requireValid(record && typeof record === 'object' && !Array.isArray(record));
  requireValid(Object.keys(record).length === names.length && names.every(k => Object.hasOwn(record, k)));
}

function issue(request) {
  fields(request, ['target','method','closed','calendar']);
  const {target, method, closed, calendar} = request;
  requireValid(strategies.includes(method) && Array.isArray(closed) && Array.isArray(calendar));
  requireValid(closed.length > 0 && closed.length <= 4096 && target === calendar.at(-1)?.date);
  const gap = calendar.length - 1;
  requireValid(gaps.includes(gap));
  let previous;
  const days = [...closed, ...calendar].map((record, i) => {
    const seen = i < closed.length;
    fields(record, seen ? ['date','holiday','count'] : ['date','holiday']);
    const {date, holiday, count} = record;
    requireValid(typeof holiday === 'boolean' && typeof date === 'string' && /^\d{4}-\d\d-\d\d$/.test(date));
    const t = Date.parse(date);
    requireValid(Number.isFinite(t) && new Date(t).toISOString().slice(0,10) === date);
    requireValid(i === 0 || t === previous + DAY);
    previous = t;
    const weekday = new Date(t).getUTCDay();
    const row = {date, weekday, holiday:Number(holiday), workingday:Number(!holiday && weekday > 0 && weekday < 6)};
    if (seen) {
      requireValid(Number.isSafeInteger(count) && count >= 0 && count <= 1e9);
      row.cnt = count;
    }
    return row;
  });
  const first = days.findIndex((r,i) => i >= 240 && r.date.endsWith('-01'));
  if (first < 0 || closed.length - first < 90) return {action:'REVIEW', reason:'short history'};
  const result = replay(days, gap, method).at(-1);
  requireValid(result?.date === target && result.knownThrough === closed.at(-1).date);
  return {action:'SHADOW', ...result};
}

if (require.main === module) {
  // Bound memory even for a pipe. Never echo the input or error details.
  (async () => {
    const parts = [];
    let size = 0;
    for await (const part of process.stdin) {
      size += part.length;
      requireValid(size <= 1024 * 1024);
      parts.push(part);
    }
    const raw = new TextDecoder('utf-8', {fatal:true}).decode(Buffer.concat(parts));
    const result = issue(JSON.parse(raw));
    console.log(JSON.stringify(result));
    process.exitCode = result.action === 'SHADOW' ? 0 : 2;
  })().catch(() => {
    console.log(JSON.stringify({action:'INVALID'}));
    process.exitCode = 1;
  });
}
module.exports = {issue};
