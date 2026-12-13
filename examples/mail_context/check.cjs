// Check the inline viewer against recorded predictions, including message scope.
const fs=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
const source=JSON.parse(fs.readFileSync(__dirname+'/record.json','utf8'));
const ids={};
function Option(text,value){this.text=text;this.value=value;}
for(const [,id] of html.matchAll(/\bid="([^"]+)"/g)){
  ids[id]={options:[],add(o){this.options.push(o);},replaceChildren(){this.options=[];},
    setAttribute(k,v){this[k]=v;},addEventListener(k,f){this[k]=f;}};
}
ids.filter.value='all';
ids.data.textContent=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const db=JSON.parse(ids.data.textContent);
assert.deepEqual(db.totals,source.metrics);
const ctx={document:{getElementById:id=>ids[id]},Option};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx,{timeout:3000});
const labels=['Finanzas','Compras','Recursos Humanos','Asesoría jurídica','Informática','Revisión humana'];
const seen=new Set();
for(const lang of ['es','en']){
  ids[lang].click();
  assert.equal(ids.example.options.length,60);
  const rows=db.pairs.filter(r=>r[0].includes(lang));
  for(const [i,[id,now,prev,gold,full,last]] of rows.entries()){
    ids.example.value=String(i);
    ids.example.change();
    assert.equal(ids.attach.checked,id.endsWith('F'));
    assert.equal(ids.ref.textContent,labels[gold]);
    for(const checked of [false,true]){
      ids.attach.checked=checked;
      ids.attach.change();
      const p=JSON.parse(ids.payload.textContent);
      assert.equal(p.latest,db.texts[now]);
      assert.equal('previous' in p,checked);
      if(checked)assert.equal(p.previous,db.texts[prev]);
      const choice=checked?full:last;
      const mode=checked?'full':'latest';
      assert.equal(db.teams[choice],source.predictions[id][mode]);
      assert.equal(ids.route.textContent,labels[choice]);
      assert.equal(ids.route.className,choice===gold?'ok':choice===5?'hold':'wrong');
      seen.add(id+mode);
    }
  }
  ids.next.click();
  assert.equal(ids.example.value,'0');
  if(!ids.change.disabled){
    ids.change.click();
    const row=rows[Number(ids.example.value)];
    assert.notEqual(row[4],row[5]);
  }
}
assert.equal(seen.size,240);
for(const group of ['all','direct','forward','es','en']){
  ids.filter.value=group;
  ids.filter.change();
  const values=Array.from(ids.stats.innerHTML.matchAll(/<td>(\d+)<\/td>/g),m=>Number(m[1]));
  const expected=['full','latest','selected'].flatMap(k=>{
    const v=source.metrics[k][group];
    return [v.correct,v.wrong,v.review,v.previous];
  });
  assert.deepEqual(values,expected);
}
console.log('VERIFIED',seen.size,'message views and 5 result filters');
