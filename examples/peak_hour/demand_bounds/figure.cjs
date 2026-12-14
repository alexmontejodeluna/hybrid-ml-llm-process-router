// Alejandro Montejo de Luna | MIT
'use strict';
function figure(rows) {
  const days=rows.filter(r=>r.chosen!==null);
  const before=days.filter(d=>d.actual>d.pooled).length;
  const after=days.filter(d=>d.actual>d.chosen).length;
  const spare=k=>(days.reduce((n,r)=>n+Math.max(0,r[k]-r.actual),0)/days.length).toFixed(2);
  if (days.some(d=>d.chosen<d.pooled)) throw Error('non-nested limits');
  const ink='#102b40', muted='#456173', paper='#f8f7f1', blue='#006891', orange='#ba401c', grey='#d1dde0';
  const a=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 1080" width="1200" height="1080" role="img" aria-labelledby="ttl desc">',
    '<title id="ttl">Daily rental forecasts for Capital Bikeshare</title>',
    '<desc id="desc">On '+days.length+' days the baseline was exceeded '+before+' times and the calibrated limit '+after+' times. Mean unused margin rose from '+spare('pooled')+' to '+spare('chosen')+' trips per day.</desc>',
    '<rect width="1200" height="1080" fill="'+paper+'"/>',
    '<g font-family="Arial, Helvetica, sans-serif" fill="'+ink+'">'];
  function label(x,y,size,content,color=ink,weight=400,anchor='start') {
    a.push('<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" font-weight="'+weight+'" text-anchor="'+anchor+'">'+content+'</text>');
  }
  function line(y) {a.push('<path d="M58 '+y+' H1142" stroke="#b2c4c7" stroke-width="2"/>');}
  function mark(x,y,state) {
    if (state===2) a.push('<path fill="'+orange+'" d="M'+x+' '+(y-15)+'l15 15 -15 15 -15 -15Z"/>');
    if (state===1) a.push('<rect x="'+(x-12)+'" y="'+(y-12)+'" width="24" height="24" rx="3" fill="'+blue+'"/>');
    if (state===0) a.push('<circle cx="'+x+'" cy="'+y+'" r="9" fill="'+grey+'"/>');
  }
  label(58,60,24,'ML   /   DAILY DEMAND',blue,700);
  label(1142,60,24,'WASHINGTON, DC     JUL – DEC 2012',muted,600,'end');
  line(85);
  label(56,168,65,'When did the forecast fall short?',ink,700);
  label(58,226,32,'Bike rentals exceeded the daily upper limit on '+before+' of '+days.length+' days.',muted);
  label(58,271,32,'Recalibrating the margin brought that down to '+after+'.',ink,700);
  const X=n=>149+32.45*(n-1);
  for (const n of [1,5,10,15,20,25,31]) label(X(n),340,23,n,muted,500,'middle');
  ['Jul','Aug','Sep','Oct','Nov','Dec'].forEach((m,i)=>label(58,393+i*50,26,m,ink,700));
  for (const r of days) {
    const x=X(Number(r.date.slice(-2))), y=384+50*(Number(r.date.slice(5,7))-7);
    mark(x,y,r.actual>r.chosen?2:r.actual>r.pooled?1:0);
  }
  mark(71,708,0);label(96,717,25,(days.length-before)+' covered by both');
  mark(457,708,1);label(484,717,25,(before-after)+' newly covered',blue,700);
  mark(842,708,2);label(870,717,25,after+' still above limit',orange,700);
  line(758);
  label(58,811,26,'MEAN UNUSED MARGIN',muted,700);
  label(58,890,63,spare('pooled')+'  →  '+spare('chosen'),ink,700);
  label(1142,884,30,'trips per day',muted,500,'end');
  label(58,943,26,'Same ridge forecast. Rolling residual quantile raised from 90% to 94%.',muted);
  line(982);
  label(58,1038,23,'H. Fanaee-T  /  UCI Bike Sharing  /  CC BY 4.0',muted);
  label(1142,1038,25,'Alejandro Montejo de Luna',ink,700,'end');
  return a.join('\n')+'\n</g></svg>\n';
}
module.exports={figure};
