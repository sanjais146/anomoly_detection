// A local question index. Answers are computed from the current case and saved decisions.
const questions={
  why:['Decision','Why did the model make this decision?','decision','Review the case',explainDecision],
  pipeline:['Pipeline','How does the selected model work?','protocol','Read the study design',showPipeline],
  graph:['Reviewer graph','Who reviewed more than one product?','decision','View review activity',drawReviewGraph],
  compare:['TGAT comparison','How does the model compare with TGAT?','overview','Compare all models',compareModels],
  metrics:['Metrics','How do we calculate the metrics?','diagnostics','Check the counts',explainMetrics],
  errors:['Mistakes','Which cases did the model get wrong?','diagnostics','Inspect errors by date',exploreErrors],
  threshold:['Threshold','What changes if we move the cutoff?','simulation','Explore the full curve',tryCutoff],
  budget:['Capacity','Which ranking finds the most cases at equal workload?','workload','See all rankings',compareCapacity],
  time:['Data leakage','What was available on the decision date?','protocol','Read the study design',showHistory]
};
let questionTopic='why', errorGroup='fp';
const qa=el('qa-visual');
function setPresentation(active){
  document.body.classList.toggle('presenting',active);
  el('present').textContent=active?'Exit presentation':'Present';
  press(el('present'),active);
  document.querySelector('.content-scroll').scrollTop=0;
}
el('present').onclick=()=>setPresentation(!document.body.classList.contains('presenting'));
document.addEventListener('keydown',event=>{
  if(el('questions').hidden)return;
  if(event.key==='Escape' && document.body.classList.contains('presenting'))setPresentation(false);
  if(event.key==='/' && !event.ctrlKey && !event.metaKey && !event.altKey && !event.target.matches('input,select,textarea')){
    event.preventDefault();el('ask-text').focus();
  }
});
function decisionDigits(score,cut){
  return score!==cut && Math.abs(score-cut)<.0001?6:4;
}
function part(parent,tag,text,cls){
  const node=document.createElement(tag);
  if(cls) node.className=cls;
  if(text!==undefined) node.textContent=text;
  parent.append(node);
  return node;
}
function control(parent,text,action,cls=''){
  const btn=part(parent,'button',text,cls);
  btn.type='button';
  btn.onclick=action;
  return btn;
}
function press(btn,active){btn.setAttribute('aria-pressed',String(active));}
function qaText(answer,note){
  el('qa-summary').textContent=answer;
  el('qa-note').textContent=note;
}
function qaDate(day,ago){
  return new Date(Date.parse(day+'T00:00:00Z')-ago*86400000).toISOString().slice(0,10);
}
function chooseQuestion(topic,index=Number(el('product').value)){
  questionTopic=topic;
  el('ask-note').textContent='';
  el('ask-text').value='';
  if(index!==Number(el('product').value)){
    el('product').value=String(index);
    show();
  }
  saveReview();
}
for(const [topic,[label,title]] of Object.entries(questions)){
  const btn=control(el('topics'),label,()=>chooseQuestion(topic));
  btn.dataset.topic=topic;
  btn.title=title;
}
data.cases.forEach((row,i)=>el('qa-product').add(new Option(row.product,i)));
el('qa-product').onchange=()=>chooseQuestion(questionTopic,Number(el('qa-product').value));
el('ask').onsubmit=event=>{
  event.preventDefault();
  const input=el('ask-text').value.trim().toUpperCase();
  // Some Electronics IDs consist entirely of letters. Accept those as a
  // standalone ID or with a reviewer prefix, without treating prose as an ID.
  const reviewer=input.match(/^(A[A-Z0-9]{10,20})$|\bREVIEWER(?: ID)?\s+(A[A-Z0-9]{10,20})\b/)?.slice(1).find(Boolean)
    ||input.match(/\bA(?=[A-Z0-9]*\d)[A-Z0-9]{10,20}\b/)?.[0];
  if(reviewer){
    if(document.body.classList.contains('report-offline')){
      el('ask-note').textContent='Reviewer lookup needs the local Phase 1 server. Run start-product-phase1.cmd and open Reviewer lookup.';
    } else {
      location.href='./#reviewer?id='+encodeURIComponent(reviewer);
    }
    return;
  }
  const asin=input.match(/\bB0[A-Z0-9]{8}\b/)?.[0];
  const index=data.cases.findIndex(c=>c.product===asin);
  if(asin && index<0){
    el('ask-note').textContent='This product is outside the validation list. Choose a validation product below.';
    return;
  }
  const text=input.replace(asin||'','').toLowerCase().replace(/[-_]/g,' ');
  const rules=[
    ['pipeline',/architecture|algorithm|pipeline|how (does|do|is).*(work|trained|train a model)|what is (a |the )?(model|project|tgat)|how.*built/],
    ['time',/leak|future|\bdates?\b|\btime\b|split|training data|test set|window|dataset|train.*test/],
    ['errors',/false (positive|negative)|mistake|missed|unmatched|errors?|wrong|true (positive|negative)|confusion|\b[ft][pn]\b/],
    ['budget',/capacity|budget|workload|slots?|how many investigations|\b(27|232)\b/],
    ['compare',/\btgat\b|\bbaseline\b|improv|compar|better|beat/],
    ['threshold',/threshold|cutoff|cut off|slider|what if/],
    ['metrics',/metrics?|precision|recall|accuracy|f1|f 1|calculat|formula/],
    ['graph',/graph|shar(ed|ing)|overlap|reviewers?|coordinat|network|links?/],
    ['why',/explain|flag|decision|score|contribution|features?|risk|alert|prediction/],
    ['time',/history|train|calibrat/]
  ];
  const topic=rules.find(([,pattern])=>pattern.test(text))?.[0] || (asin?'why':null);
  if(!topic){
    el('ask-note').textContent='No matching topic. Try “false positive”, “compare TGAT” or one of the buttons below.';
    return;
  }
  if(topic==='pipeline' && /\btgat\b/.test(text) && key()!=='frozen_tgat'){
    el('model').value='frozen_tgat';refresh();
  }
  if(topic==='errors'){
    errorGroup=/false negative|missed|\bfn\b/.test(text)?'fn':/true negative|\btn\b/.test(text)?'tn':
      /true positive|\btp\b/.test(text)?'tp':'fp';
  }
  if(topic==='budget' && /\b(27|232)\b/.test(text)){
    el('budget').value=text.match(/\b(27|232)\b/)[0];capacity();
  }
  chooseQuestion(topic,index>=0?index:undefined);
  if(topic==='metrics'){
    const metric=text.match(/precision|recall|accuracy|f ?1/)?.[0].replace(' ','');
    if(metric) qa.querySelector('[data-metric="'+metric+'"]').click();
  }
  if(el('question-title').getBoundingClientRect().top>window.innerHeight*.6)
    el('topics').scrollIntoView({block:'start'});
};
function renderQuestion(){
  const [,title,destination,label,draw]=questions[questionTopic];
  for(const button of el('topics').children) press(button,button.dataset.topic===questionTopic);
  const index=Number(el('product').value);
  el('qa-product').value=String(index);
  el('qa-picker').hidden=!['why','graph','time'].includes(questionTopic);
  el('question-title').textContent=title;
  el('qa-source').textContent=label+' →';
  el('qa-source').href=reviewHash(destination);
  el('threshold-setting').hidden=questionTopic==='budget';
  if(questionTopic==='budget') el('active-rule').textContent=names[key()]+' · Fixed capacity';
  qa.replaceChildren();
  draw(data.cases[index],data.methods[key()][rule()].validation,index);
}

function explainDecision(c,m,index){
  const score=c.scores[key()], t=m.threshold, result=score>=t?'flagged':'below threshold';
  const same=score===t,digits=decisionDigits(score,t);
  qaText(names[key()]+' placed '+c.product+' '+(same?'at the cutoff':Math.abs(score-t).toFixed(digits)+' '+(score>t?'above':'below')+' the cutoff')+'.',
         'A score is a model output. It does not establish fraud or quantify the probability of fraud.');
  const summary=part(qa,'div',undefined,'qa-stats');
  for(const [label,value] of [['Product score',score.toFixed(digits)],['Threshold',t.toFixed(digits)],['Decision',result]]){
    const block=part(summary,'div');part(block,'small',label);part(block,'strong',value);
  }
  const info=caseEvidence.explanations[key()];
  if(!info){
    part(qa,'p',descriptions[key()]+' '+(key()==='frozen_tgat'?
      'This product score averages interaction scores. The archive has no per-feature breakdown for the frozen network.':
      'Its score is constant and does not depend on this product’s features.'),'qa-detail');
    return;
  }
  const f=c.features;
  const notes={
    'Recent activity':f.reviews+' reviews across '+f.active_days+' active days, including '+f.last_week_count+' reviews in the final week.',
    'Recent ratings':'Average rating of '+f.mean_rating.toFixed(2)+' stars. Five-star reviews accounted for '+pct(f.five_star_share)+' of the window.',
    'History and changes':'From oldest to newest, the previous three windows had '+[f.reviews_85_112,f.reviews_57_84,f.reviews_29_56].join(', ')+' reviews. The latest window had '+f.reviews+'.',
    'Reviewer overlap':f.shared_reviewers+' shared reviewers connected this product to '+f.distinct_partners+' training products in the latest 28 days.',
    'Lifetime history':Math.round(Math.expm1(f.log_lifetime_reviews))+' reviews observed by the cutoff, spanning '+Math.round(Math.expm1(f.log_active_months))+' active months.'
  };
  const effects=info.groups.map((label,j)=>[label,info.effects[index][j]]).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  const scale=Math.max(...effects.map(([,v])=>Math.abs(v)),1e-9);
  part(qa,'h3','What moved the score from '+info.base.toFixed(4)+' to '+score.toFixed(4)+'?');
  part(qa,'small','Select a feature group to inspect the evidence. Left lowers the score. Right raises it.');
  const plot=part(qa,'div',undefined,'effects');
  const detail=part(qa,'div',undefined,'qa-detail');
  for(const [group,amount] of effects){
    const btn=control(plot,'',()=>{
      for(const row of plot.children) press(row,row===btn);
      detail.textContent=notes[group];
    });
    part(btn,'span',group);
    const track=part(btn,'span',undefined,'effect-track');
    const bar=part(track,'i',undefined,amount<0?'down':'up');
    bar.style.width=(49*Math.abs(amount)/scale)+'%';
    part(btn,'b',(amount>0?'+':'')+amount.toFixed(4));
  }
  plot.firstElementChild.click();
  const more=part(qa,'details');
  part(more,'summary','How were the contributions calculated?');
  part(more,'p','The starting value is this model’s average score on the same '+caseEvidence.background.length+' sampled training products. Grouped Shapley values average the score change from adding each group in every possible order. Values add to the prediction before rounding. Mixed feature combinations can be unrealistic, so these contributions describe the model, not the cause of recruitment.');
}

function explainMetrics(c,m){
  qaText(names[key()]+' found '+m.tp+' of '+cohort.positive_products+' recorded cases and raised '+m.flags+' alerts.',
    'An unmatched flag means there was no matching first recruitment record in this window. The archive can miss real recruitment.');
  const choices=part(qa,'div',undefined,'qa-stats qa-choices');
  const detail=part(qa,'div',undefined,'qa-detail');
  const negatives=cohort.products-cohort.positive_products;
  const options=[
    ['Precision',m.precision,m.tp+' / '+m.flags,m.fp+' of '+m.flags+' flagged products had no matching record. Every unmatched flag lowers precision.'],
    ['Recall',m.recall,m.tp+' / '+cohort.positive_products,'The model missed '+m.fn+' of the '+cohort.positive_products+' recorded cases. Unmatched flags do not change recall.'],
    ['F1',m.f1,'2 × '+m.tp+' / (2 × '+m.tp+' + '+m.fp+' + '+m.fn+')','F1 is the harmonic mean of precision and recall.'],
    ['Accuracy',(m.tp+m.tn)/cohort.products,'('+m.tp+' + '+m.tn+') / '+cohort.products,'Always predicting no match would reach '+pct(negatives/cohort.products)+' accuracy while missing every recorded case.']
  ];
  for(const [label,value,formula,definition] of options){
    const btn=control(choices,'',()=>{
      for(const item of choices.children) press(item,item===btn);
      detail.replaceChildren();
      part(detail,'strong',label+' = '+formula+' = '+pct(value));
      part(detail,'p',definition);
    });
    btn.dataset.metric=label.toLowerCase();
    part(btn,'small',label);part(btn,'strong',pct(value));
    part(part(btn,'span',undefined,'mini-track'),'i').style.width=100*value+'%';
  }
  choices.firstElementChild.click();
  part(qa,'h3','Where the alerts went');
  const strip=part(qa,'div',undefined,'qa-strip');
  const legend=part(qa,'div',undefined,'qa-labels');
  for(const [label,n] of [['Matched',m.tp],['Unmatched',m.fp]]){
    part(strip,'i').style.width=100*n/m.flags+'%';
    part(legend,'span',label+' · '+n);
  }
}

function exploreErrors(c,m){
  qaText('Select a group to inspect real products for '+names[key()]+'. The saved threshold is '+m.threshold.toFixed(4)+'.',
    'Examples are ordered by distance from the threshold, starting with the closest decision. These groups use retrospective outcome labels.');
  const grid=part(qa,'div',undefined,'qa-matrix');
  const examples=part(qa,'div',undefined,'qa-examples');
  for(const [id,label] of [['tp','Matched flags'],['fp','Unmatched flags'],['fn','Missed cases'],['tn','Correctly below cutoff']]){
    const button=control(grid,'',()=>{
      errorGroup=id;
      for(const other of grid.children) press(other,other===button);
      examples.replaceChildren();
      const items=data.cases.filter(r=>{
        const flagged=r.scores[key()]>=m.threshold;
        return (flagged?(r.recorded?'tp':'fp'):(r.recorded?'fn':'tn'))===id;
      }).sort((a,b)=>Math.abs(a.scores[key()]-m.threshold)-Math.abs(b.scores[key()]-m.threshold));
      if(!items.length){part(examples,'p','No products in this group at the selected cutoff.');return;}
      let current=0;
      const card=part(examples,'div',undefined,'qa-detail');
      const meter=part(card,'small'),link=part(card,'a'),description=part(card,'p');
      const buttons=part(examples,'div',undefined,'qa-buttons');
      const previous=control(buttons,'Previous case',()=>pick(current-1),'secondary');
      const next=control(buttons,'Next case',()=>pick(current+1),'secondary');
      function pick(i){
        current=i;
        const row=items[i];
        meter.textContent=label+' · '+(i+1)+' of '+items.length;
        link.href=reviewHash('decision',row.product);
        link.textContent='Inspect '+row.product+' →';
        const digits=decisionDigits(row.scores[key()],m.threshold);
        description.textContent=row.cutoff+' · Score '+row.scores[key()].toFixed(digits)+' · Cutoff '+m.threshold.toFixed(digits)+' · '+(row.recorded?'Recruitment recorded':'No matching record');
        previous.disabled=i===0;next.disabled=i===items.length-1;
      }
      pick(0);
    });
    button.dataset.group=id;
    part(button,'b',m[id]);part(button,'span',label);
  }
  grid.querySelector('[data-group="'+errorGroup+'"]').click();
}

function drawReviewGraph(c){
  const paths=caseEvidence.paths[c.product]||[];
  const users=[...new Set(paths.map(row=>row[0]))];
  const products=[...new Set(paths.map(row=>row[1]))];
  const examples=data.cases.filter(row=>caseEvidence.paths[row.product])
    .sort((a,b)=>b.features.shared_reviewers-a.features.shared_reviewers);
  const usesGraph=caseEvidence.explanations[key()]?.groups.includes('Reviewer overlap');
  const note=usesGraph?'This model uses reviewer overlap features.':key()==='frozen_tgat'?
    'TGAT uses a separate interaction graph. These paths are descriptive context.':
    'The selected model does not use these overlap features.';
  qaText(paths.length?c.product+' shares '+users.length+' of its '+c.features.reviewers+' reviewers with '+products.length+' training '+(products.length===1?'product.':'products.')+' Select a reviewer or product to trace its dates.':
      'No reviewer overlap was observed for '+c.product+' in the 28 days ending '+c.cutoff+'.',
    note+' Shared activity alone cannot establish coordinated fraud. Reviewer numbers apply only to this case.');
  const toolbar=part(qa,'div',undefined,'qa-buttons');
  if(examples.length){
    const next=(examples.findIndex(row=>row.product===c.product)+1)%examples.length;
    control(toolbar,paths.length?'Next linked product →':'Show a linked product →',
      ()=>chooseQuestion('graph',data.cases.indexOf(examples[next])));
    part(toolbar,'small',examples.length+' of '+data.cases.length+' products have shared reviewers.');
  }
  if(!paths.length)return;
  const graphLayout=part(qa,'div',undefined,'qa-graph-layout');
  const wrap=part(graphLayout,'div',undefined,'qa-graph');
  const plot=part(wrap,'div',undefined,'qa-network');
  const height=40+Math.max(users.length,products.length)*37;
  plot.style.height=height+'px';
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 100 '+height);svg.setAttribute('preserveAspectRatio','none');
  svg.setAttribute('aria-hidden','true');plot.append(svg);
  const lines=[],nodes=[];
  function connect(x1,y1,x2,y2,user,partner){
    const edge=document.createElementNS(svg.namespaceURI,'path');
    const mid=(x1+x2)/2;
    edge.setAttribute('d','M'+x1+' '+y1+' C'+mid+' '+y1+' '+mid+' '+y2+' '+x2+' '+y2);
    svg.append(edge); lines.push({edge,user,partner});
  }
  const y=(items,id)=>38+(height-38)*(items.indexOf(id)+.5)/items.length;
  const center=y([0],0);
  for(const [x,text] of [[16,'Selected product'],[49,'Reviewer'],[83,'Other product']]){
    const label=part(plot,'small',text);label.style.left=x+'%';
  }
  const root=part(plot,'span',c.product);
  root.style.top=center+'px';
  const detail=part(graphLayout,'div',undefined,'qa-detail');
  function highlight(type,id){
    const selected=paths.filter(p=>p[type]===id);
    for(const {edge,user,partner} of lines){
      edge.classList.toggle('picked',selected.some(p=>p[0]===user && (!partner||p[1]===partner)));
    }
    for(const node of nodes) {
      press(node.btn,node.type===type && node.id===id);
      node.btn.classList.toggle('related',selected.some(p=>p[node.type]===node.id));
    }
    detail.replaceChildren();
    part(detail,'strong','Latest reviews in this window');
    for(const [user,p,a,b] of selected){
      part(detail,'p','R'+user+' reviewed '+c.product+' on '+qaDate(c.cutoff,a)+' and '+p+' on '+qaDate(c.cutoff,b)+'.');
    }
  }
  for(const user of users) connect(16,center,49,y(users,user),user);
  for(const [user,p] of paths) connect(49,y(users,user),83,y(products,p),user,p);
  for(const [type,items] of [[0,users],[1,products]]){
    for(const id of items){
      const btn=control(plot,type?id:'R'+id,()=>highlight(type,id));
      btn.style.left=(type?83:49)+'%';btn.style.top=y(items,id)+'px';
      nodes.push({btn,type,id});
    }
  }
  highlight(0,users[0]);
}

function showPipeline(c,m){
  const method=key(),cal=data.methods[method][rule()].calibration;
  const group=caseEvidence.explanations[method];
  const training=data.support[method.startsWith('expanded_')||method.startsWith('additive_')||method==='hard_graph'?'expanded':'train'];
  const tgat=method==='frozen_tgat',constant=method==='always_positive';
  const steps=[
    ['Input',tgat?'Review graph':'Product reviews',tgat?
      'Each review is a reviewer–product link. The interaction model looks up both endpoints using history strictly before that UTC day.':
      'A fixed hash assigns each product a cutoff. Only products with a review in the latest 28 days enter this study. A first recorded recruitment post in those days defines the outcome.'],
    ['Features',tgat?'Temporal attention':constant?'None':group.groups.length+' groups',tgat?
      'The Temporal Graph Attention Network (TGAT) combines up to eight previous interactions per endpoint with time decay. A product receives the mean score of its reviews in the 28-day window.':
      constant?'This comparison ignores all features and assigns every product a score of 1.':group.groups.join(' · ')+'. Recruitment dates are excluded from the model inputs.'],
    ['Model',tgat?'Frozen TGAT':constant?'Fixed score':training.rows.toLocaleString('en-US')+' rows',descriptions[method]+' '+(tgat?
      'The Electronics checkpoint stays fixed on this product task.':constant?'No parameters are learned.':
      'Training used '+training.products+' distinct products. The model never trained on the validation products.')],
    ['Calibration',cal.threshold.toFixed(4),'On '+data.support.calibrate.products+' separate products, the selected rule flagged '+cal.flags+' and found '+cal.tp+' of '+data.support.calibrate.positive_products+' recorded cases. The threshold was then fixed.'],
    ['Validation',m.flags+' flags','Among '+cohort.products+' new validation products, '+m.tp+' alerts matched records. '+m.fp+' were unmatched and '+m.fn+' recorded cases were missed.']
  ];
  qaText(names[method]+' · Select a step to trace the path from dated Amazon reviews to a product alert.',
    'The task identifies products with a first recorded recruitment post in the review window. The model cannot verify a seller’s intent.');
  const flow=part(qa,'div',undefined,'qa-flow');
  const detail=part(qa,'div',undefined,'qa-detail');
  for(const [label,value,info] of steps){
    const btn=control(flow,'',()=>{
      for(const step of flow.children) press(step,step===btn);
      detail.replaceChildren();part(detail,'strong',label);part(detail,'p',info);
    });
    part(btn,'small',label);part(btn,'strong',value);
  }
  flow.children[2].click();
}

function compareModels(c,m){
  const peer=key()==='frozen_tgat'?'history_boosted':'frozen_tgat';
  const ref=data.methods[peer][rule()].validation;
  const difference=(a,b)=>a===b?'the same number of':Math.abs(a-b)+(a>b?' more':' fewer');
  qaText(names[key()]+' found '+difference(m.tp,ref.tp)+' recorded cases and issued '+difference(m.flags,ref.flags)+' flags compared with '+names[peer]+'.',
    'Each model uses its own calibration cutoff. Frozen TGAT averages interaction scores by product. The original interaction-study F1 uses a different outcome.');
  const legend=part(qa,'div',undefined,'legend');
  part(legend,'span',names[key()]);part(legend,'span',names[peer]);
  const columns=part(qa,'div',undefined,'qa-compare');
  for(const [id,label] of [['precision','Precision'],['recall','Recall'],['f1','F1'],['average_precision','Average precision']]){
    const col=part(columns,'div');
    part(col,'strong',label);
    for(const stats of [m,ref]){
      const row=part(col,'div');
      part(part(row,'span',undefined,'mini-track'),'i').style.width=(stats[id]*100)+'%';
      part(row,'b',pct(stats[id]));
    }
  }
  const note=part(qa,'div',undefined,'qa-detail');
  part(note,'strong','At the same investigation budget');
  for(const n of [27,232]){
    part(note,'p',n+' slots · '+names[key()]+' found '+data.methods[key()].at_capacity[n]+', '+names[peer]+' found '+data.methods[peer].at_capacity[n]+'.');
  }
  part(note,'p','These are validation comparisons. They do not establish an improvement on new data.');
}

function tryCutoff(c,m){
  qaText('Move the threshold to see how many recorded cases the same scores would catch. The saved decisions stay fixed.',
    'This is a validation simulation. The project selected its reported cutoffs using separate calibration products.');
  const panel=part(qa,'div',undefined,'qa-detail');
  const title=part(panel,'label','Simulated threshold');title.htmlFor='qa-slider';
  const range=part(panel,'input');
  range.type='range';range.id='qa-slider';range.min=0;range.max=operatingPoints.length-1;
  const results=part(qa,'div',undefined,'qa-stats');
  const note=part(qa,'p',undefined,'hint');
  const reset=control(qa,'Reset to calibrated threshold',()=>update(calibratedIndex),'secondary');
  function update(i){
    range.value=i;
    const p=operatingPoints[Number(i)];
    const value=Number.isFinite(p.cutoff)?p.cutoff.toFixed(5):'Above all scores';
    title.textContent='Simulated threshold · '+value;
    range.setAttribute('aria-valuetext',value+' · '+p.flags+' flags');
    results.replaceChildren();
    for(const [label,v] of [['Flags',p.flags],['Precision',p.flags?pct(p.caught/p.flags):'—'],
        ['Recall',pct(p.caught/cohort.positive_products)],['F1',pct(2*p.caught/(p.flags+cohort.positive_products))]]){
      const block=part(results,'div');part(block,'small',label);part(block,'strong',v);
    }
    note.textContent='Simulation found '+p.caught+' cases with '+(p.flags-p.caught)+' unmatched flags. The calibrated rule found '+m.tp+' with '+m.fp+' unmatched flags.';
    reset.disabled=Number(i)===calibratedIndex;
  }
  // Thresholds are sorted high to low, so moving right increases the workload.
  range.oninput=()=>update(range.value);
  update(calibratedIndex);
}

function compareCapacity(){
  const slots=el('budget').value;
  const buttons=part(qa,'div',undefined,'qa-buttons');
  for(const b of ['27','232']) {
    const btn=control(buttons,b+' slots',()=>{
      el('budget').value=b;capacity();saveReview();
      qa.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
    },'secondary');
    press(btn,slots===b);
  }
  const ordered=keys.map(k=>[names[k],data.methods[k].at_capacity[slots]]).sort((a,b)=>b[1]-a[1]);
  const best=ordered[0][1];
  const leaders=ordered.filter(([,v])=>v===best).map(([label])=>label);
  qaText('With '+slots+' total slots, '+leaders.join(' and ')+' found the most recorded cases ('+best+' of '+cohort.positive_products+').',
    'These slots are shared across two product decision dates. The separate campaign watchlist uses five daily investigations.');
  const bars=part(qa,'div',undefined,'bars');bars.id='qa-budget-bars';
  drawBars(bars.id,ordered,Math.min(Number(slots),cohort.positive_products));
}

function showHistory(c){
  const f=c.features;
  qaText(c.product+' was scored on '+c.cutoff+'. The latest 28 days include the decision date. Reviews after that date are excluded.',
    'First recruitment dates define the labels. The product predictors exclude those dates and the source fraud flag. The archive is a selected sample and may omit reviews.');
  const labels=['85–112 days','57–84 days','29–56 days','Latest 28 days'];
  const counts=[f.reviews_85_112,f.reviews_57_84,f.reviews_29_56,f.reviews];
  const plot=part(qa,'div',undefined,'qa-history');
  const detail=part(qa,'div',undefined,'qa-detail');
  labels.forEach((label,i)=>{
    const btn=control(plot,'',()=>{
      for(const other of plot.children) press(other,other===btn);
      detail.textContent=qaDate(c.cutoff,111-i*28)+' to '+qaDate(c.cutoff,84-i*28)+' · '+counts[i]+' reviews. '+
        (i===3?'This is the window for a matching recruitment post.':'This earlier window provides historical context.');
    });
    part(btn,'strong',counts[i]);
    part(btn,'i').style.height=3+85*counts[i]/Math.max(...counts)+'px';
    part(btn,'small',label);
  });
  plot.lastElementChild.click();
  const split=part(qa,'div',undefined,'qa-stats');
  for(const [label,n] of [['Training',data.support.train.products],['Calibration',data.support.calibrate.products],
      ['Validation',cohort.products],['Reserved',445]]){
    const box=part(split,'div');part(box,'small',label);part(box,'strong',n);
  }
  part(qa,'p','The four sets use different products. The 112-day view shows review counts. Which windows affect the score depends on the selected model.','hint');
}
