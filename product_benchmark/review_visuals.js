// The simulation is local to validation. Product decisions continue to use the saved rule.
let operatingPoints = [];
let calibratedIndex = 0;
let selectedBin = null;
const bandCount = 10;
const slider = el('sim-slider');
const canvas = el('capture-chart');

function buildLab() {
  const model = key();
  const locked = data.methods[model][rule()].validation.threshold;
  const groups = new Map();
  for (const item of data.cases) {
    const score = item.scores[model];
    const group = groups.get(score) || {flags: 0, caught: 0};
    group.flags++;
    group.caught += Number(item.recorded);
    groups.set(score, group);
  }
  if (!groups.has(locked)) groups.set(locked, {flags: 0, caught: 0});
  operatingPoints = [{cutoff: Infinity, flags: 0, caught: 0}];
  let flags = 0, caught = 0;
  for (const cutoff of [...groups.keys()].sort((a,b) => b-a)) {
    flags += groups.get(cutoff).flags;
    caught += groups.get(cutoff).caught;
    operatingPoints.push({cutoff, flags, caught});
  }
  calibratedIndex = operatingPoints.findIndex(p => p.cutoff === locked);
  slider.max = operatingPoints.length-1;
  slider.value = calibratedIndex;
  el('sim-model').textContent = names[model];
  renderSimulation();
}

function paintCurve() {
  if (!operatingPoints.length || !canvas.clientWidth) return;
  const width = canvas.clientWidth, height = canvas.clientHeight;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width*ratio);
  canvas.height = Math.round(height*ratio);
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  ctx.scale(ratio,ratio);
  const left = 33, right = width-16, top = 16, bottom = height-37;
  const x = p => left + (right-left)*p.flags/cohort.products;
  const y = p => bottom - (bottom-top)*p.caught/cohort.positive_products;
  ctx.font = '11px system-ui'; ctx.fillStyle = '#596177';
  for (const n of [0,Math.round(cohort.positive_products/2),cohort.positive_products]) {
    const row = y({caught:n});
    ctx.strokeStyle = '#dcd8e8'; ctx.beginPath(); ctx.moveTo(left,row); ctx.lineTo(right,row); ctx.stroke();
    ctx.textAlign = 'right'; ctx.fillText(n,left-6,row+4);
  }
  for (const n of [0,Math.round(cohort.products/2),cohort.products]) {
    ctx.textAlign = 'center'; ctx.fillText(n,x({flags:n}),bottom+14);
  }
  ctx.fillText('Products flagged',(left+right)/2,height-3);
  ctx.beginPath();
  operatingPoints.forEach((p,i) => i ? ctx.lineTo(x(p),y(p)) : ctx.moveTo(x(p),y(p)));
  ctx.strokeStyle='#5746ae'; ctx.lineWidth=2.5; ctx.stroke();
  const last = operatingPoints[operatingPoints.length-1];
  ctx.lineTo(x(last),bottom); ctx.lineTo(left,bottom); ctx.closePath();
  ctx.fillStyle='rgba(87,70,174,.09)'; ctx.fill();
  const selected=operatingPoints[Number(slider.value)], locked=operatingPoints[calibratedIndex];
  ctx.beginPath();ctx.arc(x(locked),y(locked),8,0,2*Math.PI);ctx.strokeStyle='#a55718';ctx.stroke();
  ctx.beginPath();ctx.arc(x(selected),y(selected),4.5,0,2*Math.PI);ctx.fillStyle='#352663';ctx.fill();
}

function renderSimulation() {
  const point = operatingPoints[Number(slider.value)];
  const cutoff = Number.isFinite(point.cutoff) ? point.cutoff.toFixed(5) : 'Above all scores';
  el('sim-cutoff').textContent = cutoff;
  slider.setAttribute('aria-valuetext',cutoff+', '+point.flags+' flags, '+point.caught+' recorded cases caught');
  el('sim-flags').textContent = point.flags;
  el('sim-caught').textContent = point.caught+' / '+cohort.positive_products;
  el('sim-unmatched').textContent = point.flags-point.caught;
  el('sim-f1').textContent = pct(2*point.caught/(point.flags+cohort.positive_products));
  el('restore-cutoff').disabled = Number(slider.value)===calibratedIndex;
  paintCurve();
}
slider.addEventListener('input',renderSimulation);
el('restore-cutoff').onclick = () => {slider.value=calibratedIndex;renderSimulation();};
canvas.onclick = event => {
  const target = (event.clientX-canvas.getBoundingClientRect().left-33)/(canvas.clientWidth-49)*cohort.products;
  let closest = 0;
  operatingPoints.forEach((p,i) => {
    if (Math.abs(p.flags-target)<Math.abs(operatingPoints[closest].flags-target)) closest=i;
  });
  slider.value=closest;renderSimulation();
};
new ResizeObserver(paintCurve).observe(canvas);

function scoreBand(score) {return Math.min(bandCount-1, Math.floor(score*bandCount));}
function bandLabel(i) {
  return (i/10).toFixed(1)+' to '+(i===9?'1.0 inclusive':'under '+((i+1)/10).toFixed(1));
}
function highlightProduct(product) {
  const band = scoreBand(product.scores[key()]);
  for (const button of el('score-bins').children) button.classList.toggle('case-bin',Number(button.dataset.bin)===band);
  el('distribution-context').textContent = names[key()]+' · '+cohort.products+' products. '+product.product+' scores '+product.scores[key()].toFixed(4)+' in the underlined band.';
}
function selectBand(i) {
  selectedBin=i;
  for (const button of el('score-bins').children) button.setAttribute('aria-pressed',String(Number(button.dataset.bin)===i));
  el('bin-status').textContent = i===null?'Select a bar to filter the product list.':'Filtering scores from '+bandLabel(i)+'.';
  el('clear-bin').disabled=i===null;
  resetBrowse();
}
el('clear-bin').onclick = () => selectBand(null);
function buildHistogram() {
  const counts=Array(bandCount).fill(0);
  for (const product of data.cases) counts[scoreBand(product.scores[key()])]++;
  const chart=el('score-bins'); chart.replaceChildren();
  const peak=Math.max(...counts);
  counts.forEach((count,i) => {
    const button=document.createElement('button'), value=document.createElement('span'), bar=document.createElement('i');
    button.type='button';button.dataset.bin=i;button.className='bin';
    button.title=bandLabel(i)+' · '+count+' products';
    button.setAttribute('aria-label',button.title);button.setAttribute('aria-pressed','false');
    button.onclick=()=>selectBand(selectedBin===i?null:i);
    value.textContent=count;bar.style.height=80*count/peak+'px';
    button.append(value,bar);chart.append(button);
  });
  selectBand(null);
}

const sectionLinks=[...document.querySelectorAll('.sidebar-nav .product-item')];
const scroller=document.querySelector('.content-scroll');
const shell=document.querySelector('.app-container');
function closeMenu() {
  shell.classList.remove('open');
  el('menu').setAttribute('aria-expanded','false');
}
el('menu').onclick=()=>{
  const open=shell.classList.toggle('open');
  el('menu').setAttribute('aria-expanded',String(open));
};
document.addEventListener('keydown',event=>{
  if(event.key==='Escape' && shell.classList.contains('open')){closeMenu();el('menu').focus();}
});
sectionLinks.forEach(link=>link.addEventListener('click',closeMenu));
document.querySelector('.benchmark-skip').addEventListener('click', event=>{
  event.preventDefault();
  el('screen-title').focus();
});

const pages = {
  questions: ['Review Q&A', 'Choose a question to explore the saved validation results.'],
  overview: ['Detecting reviewer recruitment', 'Compare product alerts with the first recorded post seeking reviewers for each product. A match requires a post in the 28 days ending on the decision date.'],
  simulation: ['Threshold lab', 'Explore how changing the score cutoff affects investigation workload and case coverage.'],
  workload: ['Investigation capacity', 'See which rankings find the most recorded cases when investigators can review only a fixed number of products.'],
  explorer: ['Product explorer', 'Find a validation product and open its decision record.'],
  decision: ['Product decision', 'Inspect the model assessment and the review evidence available on the decision date.'],
  diagnostics: ['Validation diagnostics', 'See which recorded cases the model missed and how many flags had no matching record in the review window.'],
  protocol: ['Models and data', 'See how products were assigned to training, threshold calibration and validation.'],
  live: ['Live scoring', 'Recompute product scores from dated reviews using the saved models.']
};
// Keep a case reproducible in both the HTTP dashboard and the portable HTML file.
const navigationLinks=[...document.querySelectorAll('a[href^="#"]')].filter(link=>Object.hasOwn(pages,link.hash.slice(1)));
for (const link of navigationLinks) link.dataset.page=link.hash.slice(1);
let reviewReady=false;
const settingsPanel=el('review-settings');
const settingsToggle=el('settings-toggle');
function compactSettings(compact) {
  settingsPanel.dataset.compact=String(compact);
  settingsToggle.textContent=compact?'Edit settings':'Hide settings';
  settingsToggle.setAttribute('aria-expanded',String(!compact));
}
compactSettings(true);
settingsToggle.onclick=()=>compactSettings(settingsPanel.dataset.compact!=='true');
function reviewHash(pageName,productId=el('product').selectedOptions[0]?.textContent,topic=questionTopic){
  const settings=new URLSearchParams();
  if(pageName==='questions' && topic!=='why') settings.set('topic',topic);
  if(key()!=='history_boosted') settings.set('model',key());
  if(rule()!=='high_recall') settings.set('rule',rule());
  const peer=el('reference').value;
  if(peer && peer!==(key()==='frozen_tgat'?'boosted':'frozen_tgat')) settings.set('reference',peer);
  if(el('budget').value!=='27') settings.set('slots',el('budget').value);
  if(productId && productId!==data.cases[0].product) settings.set('product',productId);
  return '#'+pageName+(settings.size?'?'+settings:'');
}
function saveReview(){
  const pageName=sectionLinks.find(link=>link.getAttribute('aria-current')==='page')?.dataset.page || 'overview';
  el('active-rule').textContent=names[key()]+(pageName==='workload'?' · Fixed capacity':' · '+el('policy').selectedOptions[0].textContent);
  const hash=reviewHash(pageName);
  if(hash!==location.hash) history.replaceState(null,'',hash);
  for(const link of navigationLinks) link.hash=reviewHash(link.dataset.page);
  el('explain-score').href=reviewHash('questions',undefined,'why');
  el('inspect-paths').href=reviewHash('questions',undefined,'graph');
  el('open-questions').hidden=pageName==='questions';
  el('ask').hidden=pageName!=='questions';
  if(pageName==='questions') renderQuestion();
}
function openReviewPage() {
  const [requested,query]=location.hash.slice(1).split('?');
  const settings=new URLSearchParams(query);
  if(requested==='questions') questionTopic=Object.hasOwn(questions,settings.get('topic'))?settings.get('topic'):'why';
  const model=keys.includes(settings.get('model'))?settings.get('model'):'history_boosted';
  const policy=settings.get('rule')==='balanced_f1'?'balanced_f1':'high_recall';
  const requestedPeer=settings.get('reference');
  const peer=keys.includes(requestedPeer)&&requestedPeer!==model?requestedPeer:(model==='frozen_tgat'?'boosted':'frozen_tgat');
  const productIndex=catalog.findIndex(entry=>entry.product.product===settings.get('product'));
  const slots=settings.get('slots')==='232'?'232':'27';
  const changed=!reviewReady||model!==key()||policy!==rule()||peer!==el('reference').value;
  const caseChanged=Number(el('product').value)!==Math.max(0,productIndex);
  el('product').value=String(Math.max(0,productIndex));el('budget').value=slots;
  if(changed){
    el('model').value=model;el('policy').value=policy;refresh(peer);reviewReady=true;
  } else {
    capacity();
    if(caseChanged) show();
  }
  const available=Object.hasOwn(pages,requested) && (requested!=='live' || !document.body.classList.contains('report-offline'));
  const active=available?requested:'overview';
  if(active!=='questions' && document.body.classList.contains('presenting')) setPresentation(false);
  for(const link of sectionLinks) {
    const selected=link.dataset.page===active;
    el(link.dataset.page).hidden=!selected;
    link.classList.toggle('active',selected);
    if(selected) {
      link.setAttribute('aria-current','page');
      el('page-title').textContent=link.textContent.replace(/[\uE000-\uF8FF]/g,'').trim();
    } else link.removeAttribute('aria-current');
  }
  saveReview();
  const [title,description]=pages[active];
  el('screen-title').textContent=title;
  el('screen-description').textContent=description;
  el('review-settings').hidden=active==='protocol'||active==='live';
  el('threshold-setting').hidden=active==='workload'||(active==='questions' && questionTopic==='budget');
  scroller.scrollTop=0;
  if(active==='explorer') browse();
  if(active==='simulation') requestAnimationFrame(paintCurve);
}
window.addEventListener('hashchange',openReviewPage);
