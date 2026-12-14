// Standalone Spanish comparison. Only fixed labels and numeric results from the public replay.
// Alejandro Montejo de Luna | MIT
'use strict';
const names = {serve_fill:'Relleno al predecir', train_fill:'Relleno al entrenar y predecir', shift:'Ventana desplazada'};
const fmt = n => n.toFixed(2).replace('.', ',');
const date = d => d.slice(8) + '/' + d.slice(5,7);
const group = row => row.work ? 'Laborable' : 'Fin de semana o festivo';

function meter(s) {
  const x = Math.max(0, Math.min(100, (s.coverage - 80) * 5));
  const ok = s.misses * 10 <= s.days;
  return `<span class="meter ${ok?'':'low'}"><strong>${fmt(s.coverage)} %</strong>
    <span class="track"><i style="width:${x}%"></i></span>
    <small>${s.misses} de ${s.days} fuera${ok?'':' · revisar'}</small></span>`;
}

function panel(gap, results, trace) {
  const methods = results.filter(r => r.gap === gap);
  const selected = methods.find(m => m.selected);
  const ordered = name => trace.filter(t => t.gap === gap && t.method === name);
  const a = ordered('serve_fill'), b = ordered('train_fill');
  const changes = a.flatMap((r,i) => {
    const old = r.actual > r.limit, current = b[i].actual > b[i].limit;
    return old === current ? [] : [{...r, next:b[i].limit, gained:old}];
  });
  const gained = changes.filter(r => r.gained).length;
  const lost = changes.length - gained;
  const rows = methods.map(({method, selected:chosen, julDec:s}) => `
    <tr class="${chosen?'chosen':''}"><th scope="row">${names[method]}
    ${chosen?'<small>Selección de junio</small>':''}</th>
    <td>${fmt(s.mae)}</td><td>${meter(s.working)}</td><td>${meter(s.off)}</td>
    <td><b>${s.all.misses}</b> / ${s.all.days}</td><td>${fmt(s.all.meanSpare)}</td></tr>`).join('');
  const stamp = date(selected.cutoff);
  const signal = gap === 0 ? 'Sin retraso, los tres métodos producen los mismos límites.' :
    selected.julDec.action === 'PASS' ? 'La regla cumple el objetivo en ambos grupos durante el segundo semestre.' :
    'Revisar la cobertura por grupo antes de continuar.';
  return `<section class="panel p${gap}" aria-label="Retraso de ${gap} días">
    <article><div><span class="eyebrow">Candidato para probar en paralelo</span>
      <h2>${names[selected.method]}</h2><p>${signal}</p></div>
      <div class="cut"><small>Último cierre disponible<br>para el 1 de julio</small><strong>${stamp}</strong></div></article>
    <div class="heading"><h3>De julio a diciembre de 2012</h3><span>Objetivo por grupo ≥ 90 %</span></div>
    <div class="scroller" tabindex="0" role="region" aria-label="Resultados comparados">
    <table><thead><tr><th>Tratamiento</th><th>Error medio<br>absoluto</th><th>Laborables</th><th>Resto de días</th><th>Días fuera<br>del límite</th><th>Margen<br>sobrante</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p class="note">Error y margen en viajes diarios. Las barras van del 80 al 100 %. La marca vertical señala el 90 %. El sombreado identifica el método elegido con los datos disponibles hasta el ${stamp}.</p>
    <h3>¿Qué cambia al entrenar con el mismo retraso?</h3>
    <p>Frente a rellenar solo al predecir, el entrenamiento con relleno cubre <strong class="ok">${gained} días adicionales</strong> y deja de cubrir <strong class="bad">${lost} que antes cubría</strong>.</p>
    ${changes.length?`<details><summary>Inspeccionar los ${changes.length} días que cambian</summary>
      <div class="scroller" tabindex="0" role="region" aria-label="Diferencias diarias"><table><thead><tr><th>Día</th><th>Tipo</th><th>Viajes</th><th>Límite anterior</th><th>Con relleno al entrenar</th><th>Cambio</th></tr></thead>
      <tbody>${changes.map(c=>`<tr><th scope="row">${date(c.date)}</th><td>${group(c)}</td><td>${c.actual}</td><td>${c.limit}</td><td>${c.next}</td>
      <td class="${c.gained?'ok':'bad'}">${c.gained?'Se cubre':'Se pierde'}</td></tr>`).join('')}</tbody></table></div></details>`:''}
    </section>`;
}

function page(results, trace) {
  const gaps = [...new Set(results.map(r => r.gap))];
  return `<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="author" content="Alejandro Montejo de Luna">
<title>Cierres tardíos · Demanda diaria</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#102d40;background:#f8f7f1;font:17px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1120px,94%);margin:0 auto;padding:30px 0}header,footer,.heading,article{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header,footer{font-size:.87rem;font-weight:650;border-bottom:1px solid #aebec4;padding-bottom:15px}
header span:first-child,.eyebrow,.ok,.chosen th small{color:#006958}header span:first-child,.eyebrow{letter-spacing:.08em;text-transform:uppercase;font-size:.81rem;font-weight:750}
h1,h2,h3{line-height:1.13;text-wrap:balance;letter-spacing:-.03em}h1{font-size:clamp(2rem,4vw,3.55rem);margin:.65em 0 .22em}
h2{font-size:clamp(1.55rem,3vw,2.1rem);margin:.28em 0}h3{margin:1.35em 0 .38em;font-size:1.36rem}
p{margin:.4em 0 .9em;max-width:90ch}.deck,.note,small,.heading span{color:#466070}
fieldset{position:relative;margin:26px 0;border:none;padding:0;min-width:0}legend{padding:0 0 10px;font-weight:650}
input{position:absolute;width:1px;height:1px;opacity:0}label{cursor:pointer;display:inline-block;padding:8px 17px;border-radius:6px;border:1px solid #859fa7;margin:0 5px 8px 0;font-weight:650}
input:checked+label{background:#123548;color:white;border-color:#123548}input:focus-visible+label,summary:focus-visible{outline:3px solid #c14a1e;outline-offset:3px}
.panel{display:none}${gaps.map(g=>'#g'+g+':checked~.p'+g+'{display:block}').join('')}
article{margin-top:13px;background:#dfeee9;border-left:5px solid #006958;padding:21px 26px;border-radius:0 10px 10px 0}article p{margin:0}.cut{display:flex;align-items:center;gap:20px}.cut strong{font-size:2rem}
.heading span{font-size:.87rem;font-weight:650;align-self:end;margin-bottom:8px}
.scroller{overflow-x:auto;margin-top:8px}table{width:100%;border-collapse:collapse;min-width:825px;text-align:right;font-size:.97rem}
th,td{padding:14px 13px;border-bottom:1px solid #c9d6d8}th:first-child{text-align:left;max-width:210px}
thead{color:#465f6f;font-size:.85rem}thead th{border-bottom:2px solid #9bb1b9;padding-top:5px}
.chosen{background:#e8f1ee}small{display:block;font-size:.8rem;font-weight:500}.meter{display:block;min-width:126px;text-align:left}.track{position:relative;display:block;background:#d5dfe0;margin:6px 0;height:7px;border-radius:5px}.track:after{content:'';position:absolute;left:50%;height:13px;width:2px;top:-3px;background:#0e2b3b}.track i{display:block;background:#00786a;height:100%;border-radius:4px}.low .track i{background:#b7401b}
.bad,.low strong,.low small{color:#a53614}.note{font-size:.86rem;max-width:105ch;margin-top:12px}summary{cursor:pointer;font-weight:650;color:#005e75;padding:7px 0}details{margin-top:10px}
footer{padding-top:15px;border-top:1px solid #aebec4;border-bottom:none;margin-top:28px}
@media(max-width:680px){main{width:91%}label{padding:7px 9px;margin-right:2px;font-size:.9rem}article{padding:17px}.heading{gap:0}body{font-size:16px}.cut strong{font-size:1.45rem}}
</style></head>
<body><main><header><span>Demanda diaria · ML</span><span>Washington D. C. &nbsp; / &nbsp; 2012</span></header>
<h1>¿Y si el recuento llega tarde?</h1>
<p class="deck">Elige cuántos cierres faltan al emitir la previsión. Los alquileres son reales. El retraso se ha simulado y se mantiene constante durante cada ensayo.</p>
<fieldset><legend>Cierres pendientes al empezar el día</legend>
${gaps.map(g=>`<input type="radio" name="gap" id="g${g}" ${g===2?'checked':''}><label for="g${g}">${g===0?'Al día':g===1?'1 día':g+' días'}</label>`).join('')}
${gaps.map(g=>panel(g,results,trace)).join('')}
</fieldset>
<details><summary>Cómo se hizo la comparación</summary>
<p>El relleno sustituye cada dato pendiente por el del mismo día de la semana anterior. Se prueba solo al predecir o también al preparar los ejemplos de entrenamiento. La tercera opción desplaza la ventana hasta el último cierre conocido.</p>
<p>Se exige al menos un 90 % de cobertura en laborables y otro 90 % en fines de semana y festivos. Entre los métodos que cumplen ambos umbrales de enero al último cierre disponible de junio se elige el de menor margen sobrante medio. Los empates se resuelven por orden de la tabla.</p>
<p>El margen sobrante es la parte positiva de la diferencia entre el límite y los viajes observados. El estudio es retrospectivo. Los retrasos variables y las rectificaciones requieren una prueba específica.</p></details>
<footer><span>Alejandro Montejo de Luna</span><span>H. Fanaee-T · UCI Bike Sharing · CC BY 4.0</span></footer>
</main></body></html>\n`;
}
module.exports = {page};
