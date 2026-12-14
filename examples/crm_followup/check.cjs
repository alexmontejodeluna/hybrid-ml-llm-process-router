// Check the browser-independent UI for every language, case and policy.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
const report=JSON.parse(fs.readFileSync(__dirname+'/results.json','utf8'));
const record=JSON.parse(fs.readFileSync(__dirname+'/record.json','utf8'));
class Element {
  children=[];
  appendChild(x){this.children.push(x)}
  add(x){this.children.push(x)}
  replaceChildren(){this.children=[]}
  setAttribute(name,value){this[name]=value}
  addEventListener(ev,fn){this[ev]=fn}
}
function Option(text,value){this.text=text;this.value=value}
const ids={};
for(const [,id] of html.matchAll(/\bid="([^"]+)"/g))ids[id]=new Element();
ids.data.textContent=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const db=JSON.parse(ids.data.textContent);
assert.deepEqual(db.metrics,report.metrics);
const document={getElementById:id=>ids[id],createElement:()=>new Element()};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document,Option},{timeout:2000});
assert.equal(ids.action.children.length,10);
const names={draft:'Preparar borrador',skip:'Sin tarea pendiente',review:'Pedir revisión'};
assert.equal(ids.action.value,'08');
assert.equal(ids.decision.textContent,'Sin tarea pendiente');
ids.agent.click();
assert.equal(ids.decision.textContent,'Preparar borrador');
let n=0;
for(const r of db.rows){
  ids.lang.value=r[0].slice(2,4);ids.lang.change();
  ids.action.value=r[0].slice(0,2);ids.action.change();
  ids.variant.value=r[0].split('-')[1];ids.variant.change();
  const votes=record.predictions[r[0]];
  for(const key of ['agent','full','agreement']){
    ids[key].click();
    const vote=key==='agreement'?(votes.full===votes.agent?votes.full:'review'):votes[key];
    const output=vote==='review'?'review':vote==='open'?'draft':'skip';
    assert.equal(ids.decision.textContent,names[output]);
    assert.equal(ids[key]['aria-pressed'],'true');
    assert.equal(ids.chat.children[0].children[1].textContent,r[2]);
    assert.equal(ids.chat.children[1].children[1].textContent,r[3]);
    assert.equal(ids.chat.children.filter(c=>c.children[0].textContent.includes('oculto')).length,Number(key==='agent'));
    assert.equal(ids.body.children.length,3);
    const selected=ids.body.children.filter(tr=>tr.className==='active');
    assert.equal(selected.length,1);
    const metrics=report.metrics[ids.lang.value][key];
    assert.deepEqual(selected[0].children.slice(1).map(c=>Number(c.textContent)),
      [metrics.correct,metrics.extra,metrics.missed,metrics.review]);
    n++;
  }
}
assert.equal(n,300);
console.log('VERIFIED',n,'dialogue, language and input mode combinations');
