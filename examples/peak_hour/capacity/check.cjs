// Run the actual inline script with a minimal DOM and compare with Python.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(__dirname + '/index.html','utf8');
const make = dataset => ({dataset, children:[], options:[],
  add(o){ this.options.push(o); },
  setAttribute(k,v){ this[k]=v; },
  replaceChildren(){ this.children=[]; },
  appendChild(x){ this.children.push(x); },
  addEventListener(k,f){ this[k]=f; }
});
const ids={};
for(const [,id] of html.matchAll(/\bid="([^"]+)"/g)) ids[id]=make({});
ids.data.textContent=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const report=JSON.parse(ids.data.textContent);
const buttons=Array.from(html.matchAll(/data-p="(\d+)"/g),m=>make({p:m[1]}));
const document={getElementById:n=>ids[n],createElement:()=>make({}),querySelectorAll:s=>buttons};
function Option(text,value){this.text=text;this.value=value;}
const ctx={document,Option};
vm.runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1],ctx,{timeout:3000});
assert.equal(buttons.length,3);
assert.equal(ids.day.options.length,40);
let views=0;
for(const btn of buttons){
  btn.click();
  const k=btn.dataset.p;
  const rows=report.days.map(d=>ctx.calculate(d,k));
  assert.equal(ids.bars.children.length,40);
  for(const [i,p] of report.policies.entries()){
    const s=report.summary[k][p];
    assert.equal(rows.reduce((a,d)=>a+d.totals[i],0),s.area);
    assert.equal(rows.reduce((a,d)=>a+d.lines[i][27],0),s.closing);
    for(const [key,value] of [['better',-1],['tie',0],['worse',1]])
      assert.equal(rows.filter(d=>Math.sign(d.totals[i]-d.totals[3])===value).length,s[key]);
  }
  for(const [j,bar] of ids.bars.children.entries()){
    bar.click();
    assert.equal(+ids.day.value,j);
    assert.equal(bar['aria-pressed'],'true');
    assert.equal((ids.hours.innerHTML.match(/<tr>/g)||[]).length,28);
    assert.equal((ids.hours.innerHTML.match(/ \*/g)||[]).length,4);
    assert.doesNotMatch(ids.chart.innerHTML,/NaN|undefined|Infinity/);
    assert.equal((ids.chart.innerHTML.match(/<polyline/g)||[]).length,2);
    views++;
  }
  const deltas=rows.map(d=>d.diff);
  ids.best.click();
  assert.equal(rows[ids.day.value].diff,Math.min(...deltas));
  ids.worst.click();
  assert.equal(rows[ids.day.value].diff,Math.max(...deltas));
}
assert.equal(views,120);
console.log('VERIFIED',views,'queue views, 5 policies and 3 capacity scenarios');
