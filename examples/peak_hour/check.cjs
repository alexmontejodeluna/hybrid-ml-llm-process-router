const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = fs.readFileSync('index.html', 'utf8');
const json = html.match(/<script id="data" type="application\/json">([\s\S]+?)<\/script>/)[1];
const report = JSON.parse(json);
assert.deepEqual(report, JSON.parse(fs.readFileSync('results.json','utf8')));
const js = html.match(/<script>([\s\S]+?)<\/script>/)[1];
const make = dataset => ({dataset, options: [], clientWidth: 850,
  addEventListener(name,fn){this[name]=fn;}, add(o){this.options.push(o);},
  setAttribute(name,val){this[name]=val;}});
const ids = {};
for(const [,name] of html.matchAll(/\bid="([^"]+)"/g)) ids[name]=make({});
ids.data.textContent=json;
const durations=[...html.matchAll(/data-min="(\d+)"/g)].map(m=>make({min:m[1]}));
const document={getElementById:name=>ids[name],querySelectorAll:s=>s==='[data-min]'?durations:[]};
function Option(text,value){this.text=text;this.value=value;}
const ctx={document,Option,window:make({})};
vm.runInNewContext(js,ctx,{timeout:2000});
const time=i=>String(7+Math.floor(i/2)).padStart(2,'0')+':'+(i%2?'30':'00');
const parseNumber=x=>Number(x.replaceAll('.','').replace('−','-'));
let views=0,exportsChecked=0;
assert.equal(ids.day.options.length,40);
for(const button of durations){
  button.click();
  const minutes=Number(button.dataset.min);
  const table=report.summary[minutes];
  assert.equal(parseNumber(ids.diff.textContent),table.ridge.delta);
  for(const opt of ids.day.options){
    ids.day.value=opt.value;
    ids.bars.clientWidth=Number(opt.value)%2===0?375:850;
    ids.day.change();
    const day=report.days[+opt.value];
    const d=day.picks[minutes];
    assert.equal((ids.bars.innerHTML.match(/<title>/g)||[]).length,28);
    assert.ok(!ids.bars.innerHTML.includes('NaN'));
    for(const key of ['weekday','ridge']){
      const [i,n]=d[key];
      assert.ok(ids.detail.innerHTML.includes(time(i)+'–'+time(i+minutes/30)));
      assert.equal(n,day.actual.slice(i,i+minutes/30).reduce((a,b)=>a+b,0));
    }
    views++;
  }
  for(const action of ['win','lose']){
    ids[action].click();
    const diffs=report.days.map(d=>d.picks[minutes].ridge[1]-d.picks[minutes].weekday[1]);
    assert.equal(diffs[+ids.day.value],(action==='win'?Math.max:Math.min)(...diffs));
  }
  for(const m of Object.keys(report.mae)){
    const lines=ctx.schedule(m,minutes).trim().split('\n');
    assert.equal(lines.shift(),'service_date,local_start,local_end,method');
    assert.equal(lines.length,40);
    lines.forEach((line,i)=>{
      const day=report.days[i],start=day.picks[minutes][m][0];
      assert.equal(line,[day.date,time(start),time(start+minutes/30),m].join(','));
      exportsChecked++;
    });
  }
}
assert.throws(()=>ctx.schedule('oracle',60));
assert.equal(views,120);
assert.equal(exportsChecked,480);
console.log('VERIFIED',views,'day views and',exportsChecked,'CSV rows');
