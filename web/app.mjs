import {compute, needed, occupations, filterJobs, readAd, publicParams, wageLink} from './model.mjs';

const $=id=>document.getElementById(id);
const units={Hour:'hour',Year:'year',Week:'week','Bi-weekly':'two weeks',Month:'month',Day:'day'};
const shiftLabel=k=>({Weekend:'Weekends',Evening:'Evenings',Night:'Nights',Oncall:'On call',Flex:'Flexible hours',Day:'Daytime',Early:'Early start',Morning:'Mornings',Shift:'Shift work'}[k]||k);
const str=n=>n.toLocaleString('en-CA');
const cash=c=>(c/100).toLocaleString('en-CA',{style:'currency',currency:'CAD'});
const pct=(n,total)=>((100*n)/total).toFixed(1).replace(/\.0$/,'')+'%';
const month=s=>new Date(s+'-01T00:00:00Z').toLocaleDateString('en-CA',{month:'short',year:'numeric',timeZone:'UTC'});
const defaults=JSON.parse($('compare').dataset.defaults);
const examples={
  cook:defaults,
  driver:{noc:'73300',region:'AB',other:'ON',unit:'Hour',low:34,high:38},
  software:{noc:'21232',region:'CA',other:'ON',unit:'Year',low:100000,high:120000}
};
let data,choices,pick,samples,expanded=false;
const longName=code=>{
  const [name,province]=data.places[code];
  return code.startsWith('ER')?name+' · '+province:name;
};
const dates=()=>pick.month?month(pick.month):[...new Set([data.editions[0],data.editions.at(-1)].map(e=>month(e.month)))].join(' – ');
const rowHeading=(s,i)=>String.fromCharCode(65+i)+' · '+longName(s.region);

function node(parent,tag,text='',cls=''){
  const n=document.createElement(tag);
  n.textContent=text;n.className=cls;
  parent.append(n);return n;
}
function menu(id,entries){
  const input=$(id);input.replaceChildren();
  for(const [value,label] of entries)input.add(new Option(label,value));
}
function renderJobs(noc) {
  const hits=filterJobs(choices,$('search').value);
  menu('noc',hits.map(x=>[x.code,x.name+' · '+x.code]));
  if(hits.some(x=>x.code===noc))$('noc').value=noc;
  $('count').textContent=hits.length?hits.length+' matching occupation'+(hits.length===1?'':'s')+' · choose one':'No matches. Try fewer words or a NOC code.';
  $('run').disabled=!hits.length;
}
function updateInfo(){
  $('results').hidden=true;$('jump').hidden=true;
  $('changed').textContent='Check the details, then compare.';
  $('default').replaceChildren();
  node($('default'),'h2','Ready to compare?');
  node($('default'),'p','Choose an occupation, two areas and a pay period. Pay amounts are optional.');
  $('default').hidden=false;
  $('high').setCustomValidity('');$('low').setCustomValidity('');
  $('state').textContent='Editing · no changes have been applied.';
}
function readPaste(){
  const text=$('ad').value.trim();
  if(!text){$('verify').hidden=false;$('verify').textContent='Paste an ad first, or enter the details below.';return}
  const found=readAd(text,choices);
  clearPaste();
  $('search').value='';renderJobs(found.options[0]?.code);
  if(!found.options.length)$('noc').selectedIndex=-1;
  for(const x of found.options){
    const b=node($('suggestions'),'button',x.code+' · '+x.name);
    b.type='button';b.onclick=()=>{$('search').value='';renderJobs(x.code);updateInfo()};
  }
  $('low').value=found.low;$('high').value=found.high;
  $('unit').value=found.unit;$('work').value=found.kind;
  $('shift').value='';
  $('verify').hidden=false;
  $('verify').textContent=[
    'Review the suggested details. Regions stay as selected.',
    found.options.length?'Possible occupations are below.':'Select the occupation yourself.',
    found.unit?'':'Choose a pay period.',
    found.ambiguous?'Several dollar amounts found. Confirm the base pay.':'',
    found.flags.length?'Words spotted · '+found.flags.map(shiftLabel).join(', ')+'. Check the context, especially exclusions. Choose a shift below to filter.':'No shift or benefit keywords recognized.'
  ].filter(Boolean).join(' ');
  updateInfo();
  $('clip').open=false;
  $('verify').scrollIntoView({block:'nearest'});
  $('clip').querySelector('summary').focus({preventScroll:true});
}
function clearPaste(){
  $('ad').value='';$('suggestions').replaceChildren();$('verify').hidden=true;$('verify').textContent='';
}
function setForm(vals){
  clearPaste();$('clip').open=false;
  $('search').value='';renderJobs(vals.noc);
  for(const k of ['region','other','unit','low','high','month','work','shift'])$(k).value=vals[k]??'';
  $('high').setCustomValidity('');$('low').setCustomValidity('');
}
function confirm(move=true){
  const fields=['region','other','noc','unit','month','work','shift'];
  const values=Object.fromEntries(fields.map(k=>[k,$(k).value]));
  values.low=Math.round(100*Number($('low').value));values.high=Math.round(100*Number($('high').value));
  if(values.high&&!values.low)$('low').setCustomValidity('Enter the starting amount or leave both blank.');
  if(values.high&&values.low>values.high)$('high').setCustomValidity('Enter a high amount at least as large as the low amount.');
  if(!$('form').reportValidity())return;
  pick=values;
  samples=[compute(data,pick,pick.region),compute(data,pick,pick.other)];
  $('changed').textContent='';
  $('state').textContent=pick.low?'Comparison · amounts entered in this tab':'Public filters · no personal pay entered';
  $('verify').hidden=true;$('suggestions').replaceChildren();
  $('clip').open=false;
  expanded=false;
  render();
  if(move&&(innerWidth<=800||$('reading').getBoundingClientRect().top<0)){
    $('reading').focus({preventScroll:true});
    $('reading').scrollIntoView({block:'start'});
  }
}
function showSample(s,i){
  const card=node($('samples'),'article','','sample '+(i?'b':'a'));
  node(card,'h3',rowHeading(s,i));
  node(card,'p',str(s.n)+' comparable '+(s.n===1?'record':'records')+(s.n>=needed&&s.n<20?' · small sample':''),'minor');
  if(s.n<needed){
    node(card,'strong',s.n?'Fewer than five':'No matches');
    node(card,'p','Try all months, a province or Canada.','small');
    return;
  }
  node(card,'strong',cash(s.first));
  node(card,'p','Median minimum / '+units[pick.unit],'minor');
  const p=node(card,'p','','summary');
  node(p,'b',cash(s.upper));node(p,'span',' median maximum');
  node(card,'p',str(s.fixed)+' fixed amounts · '+str(s.n-s.fixed)+' ranges','minor');
}
function shifts(){
  $('shifts').replaceChildren();
  const usable=samples.filter(s=>s.n>=needed);
  const order=data.shifts.slice(0,-3).map((v,j)=>[v,j]);
  if(pick.shift)order.sort((a,b)=>Number(b[0]===pick.shift)-Number(a[0]===pick.shift));
  if(!usable.length)node($('shifts'),'p','No sample reaches five records.');
  $('more').hidden=!usable.length;
  $('more').textContent=expanded?'Show four shifts':'Show all shifts';
  $('more').setAttribute('aria-expanded',String(expanded));
  if(!usable.length)return;
  for(const [name,j] of expanded?order:order.slice(0,4)){
    const row=node($('shifts'),'div','','shift');
    node(row,'b',shiftLabel(name)+(pick.shift===name?' · filtered':''));
    samples.forEach((s,i)=>{
      const slot=node(row,'div','','rate '+(i?'b':'a'));
      node(slot,'span',i?'B':'A','letter');
      const track=node(slot,'span','','track');
      if(s.n<needed){node(slot,'span','—');return}
      node(track,'span').style.width=(s.mentions[j]/s.n)*100+'%';
      node(slot,'strong',pct(s.mentions[j],s.n));
      node(slot,'span',str(s.mentions[j])+' of '+str(s.n),'count');
    });
  }
}
function offers(){
  $('offers').hidden=!pick.low;
  $('overlaps').replaceChildren();
  if(!pick.low)return;
  const text=cash(pick.low)+(pick.high&&pick.low!==pick.high?' to '+cash(pick.high):'');
  $('match-text').textContent=text+' per '+units[pick.unit]+'. Ranges that share at least one amount count as overlapping.';
  for(const [i,s]of samples.entries()){
    if(s.n<needed)continue;
    const card=node($('overlaps'),'div','','overlap');
    node(card,'b',rowHeading(s,i));
    const gap=pick.low-s.first;
    node(card,'p',gap?'Your low amount is '+cash(Math.abs(gap))+(gap>0?' above':' below')+' the median minimum.':'Your low amount matches the median minimum.');
    const strips=node(card,'div','','strips');
    for(const k of ['below','overlap','above']){
      const part=node(strips,'span','','band-'+k);
      part.style.width=100*s[k]/s.n+'%';
    }
    node(card,'p',str(s.below)+' below · '+str(s.overlap)+' overlap · '+str(s.above)+' above','minor');
  }
  if(!$('overlaps').childElementCount)node($('overlaps'),'p','No sample reaches five records.');
}
function render(){
  $('default').hidden=true;$('results').hidden=false;$('jump').hidden=false;
  $('context').textContent='NOC '+pick.noc+'   /   '+dates();
  $('title').textContent=data.names[pick.noc];
  $('scope').textContent='CAD per '+units[pick.unit]+' · '+(pick.work||'All employment types')+' · '+(pick.shift?shiftLabel(pick.shift)+' flagged':'All schedules');
  const [a,b]=samples;
  const gap=b.first-a.first;
  let finding='Each region needs at least five matching records for a pay comparison.';
  if(a.region===b.region)finding='You selected the same place twice. Choose a different area to compare.';
  else if(a.n>=needed&&b.n>=needed){
    const delta=a.mentions[0]/a.n-b.mentions[0]/b.n;
    finding=gap===0?'The two median minimums are the same.':
      'The median advertised minimum is '+cash(Math.abs(gap))+' higher in '+longName(gap>0?b.region:a.region)+'.';
    if(!pick.shift && Math.abs(delta)>=.01)finding+=' Weekend work was flagged more often in '+longName(delta>0?a.region:b.region)+'.';
  }
  $('finding').textContent=finding;
  $('samples').replaceChildren();samples.forEach(showSample);offers();shifts();
  $('ask').textContent=pick.shift?'“How often would I work that schedule, and how far ahead is it set?”':'“How often would I be scheduled on weekends? Is there a shift premium?”';
  const size=data.editions.reduce((n,e)=>n+e.direct,0);
  $('limits').textContent='Ask about dental coverage, pension and remote work directly. None of the '+str(size)+' direct records in this edition flagged those fields. Their prevalence is unknown.';
  $('counts').replaceChildren();
  for(const [i,s] of samples.entries()){
    node($('counts'),'b',rowHeading(s,i));
    node($('counts'),'p',str(s.all)+' direct records after occupation, date, work type and place. Left out '+str(s.unusable)+' without usable pay, '+str(s.other)+' on other pay periods and '+str(s.outsideShift)+' without the chosen shift. '+str(s.n)+' remain.');
  }
  $('audit-fields').textContent='Match NOC21 Code '+pick.noc+', Salary Per '+pick.unit+(pick.shift?', Employment Term '+pick.shift:'')+'. Use the full field list below.';
  const url=new URL('./',location.href);url.search=publicParams(pick);url.hash='compare';
  $('share').href=url.href;
  $('copied').textContent='The link and CSV leave out your text and dollar amounts.';
  const wages=wageLink(data,pick);
  $('wages').hidden=!wages;
  if(wages)$('wages').href=wages;
  const level=({'21232':'IT-02','21222':'IT-02','22221':'IT-02','13110':'AS-02'})[pick.noc];
  $('federal').href='https://coolcode.ca/federalcompetitions/'+(level?'?class='+level:'');
  $('federal').textContent=level?'See a separate federal example · '+level+' →':'Explore federal competitions →';
  const hasProfile=data.rows[pick.noc].reduce((n,r)=>n+(!r[2]&&r[4]?r[7]:0),0)>=Number($('profile').dataset.min);
  $('profile').href=hasProfile?'./occupations/'+pick.noc+'/':'./occupations/';
  $('profile').textContent=hasProfile?'See the national hourly profile for '+pick.noc+' →':'Browse other hourly occupations →';
}
function download(){
  const rows=[['NOC 2021','Area','First posted','Employment type','Shift filter','CAD per','Matching rows','No usable pay','Other period','Other shift','Median minimum CAD','Median maximum CAD',...data.shifts.slice(0,-3).map(x=>x+' Yes')]];
  for(const s of samples)rows.push([pick.noc,longName(s.region),dates(),pick.work||'All',pick.shift||'All',pick.unit,s.n,s.unusable,s.other,s.outsideShift,
    ...(s.n>=needed?[(Math.round(s.first)/100).toFixed(2),(Math.round(s.upper)/100).toFixed(2),...s.mentions.slice(0,-3)]:Array(data.shifts.length-1).fill('Withheld'))]);
  const csv=rows.map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n');
  const a=document.createElement('a');a.download='job-ad-compare-'+pick.noc+'.csv';a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
function init(){
  choices=occupations(data);
  const places=['CA',...Object.keys(data.places).filter(k=>k!=='CA'&&!k.startsWith('ER')).sort((a,b)=>longName(a).localeCompare(longName(b)))];
  const list=places.flatMap(k=>[[k,longName(k)],...Object.entries(data.places).filter(([id,p])=>id.startsWith('ER')&&p[1]===k).map(([id])=>[id,'— '+longName(id)])]);
  for(const id of ['region','other'])menu(id,list);
  menu('unit',Object.entries(units).map(([k,v])=>[k,'Per '+v]));
  menu('month',[['','All months'],...data.editions.map(e=>[e.month,month(e.month)])]);
  menu('work',[['','All types'],...data.kinds.filter(k=>k!=='NA').map(k=>[k,k])]);
  menu('shift',[['','All schedules'],...data.shifts.slice(0,-3).map(k=>[k,shiftLabel(k)])]);
  $('fields').disabled=false;
  for(const b of document.querySelectorAll('[data-example]')){
    b.disabled=false;
    b.onclick=()=>{
      setForm(examples[b.dataset.example]);confirm();
      $('state').textContent='Example · illustrative pay range, actual posting records';
    };
  }
  $('search').oninput=()=>renderJobs($('noc').value);
  $('form').addEventListener('input',updateInfo);
  $('form').onsubmit=e=>{
    e.preventDefault();
    if($('ad').value.trim()){readPaste();return}
    confirm();
  };
  $('read').onclick=readPaste;
  $('clear-ad').onclick=clearPaste;
  $('clear').disabled=false;
  $('clear').onclick=()=>{
    setForm({region:'CA',other:defaults.region,unit:'Hour'});
    $('noc').selectedIndex=-1;
    pick=samples=null;
    $('match-text').textContent='';$('overlaps').replaceChildren();
    updateInfo();$('search').focus();
  };
  $('swap').onclick=()=>{
    const a=$('region').value;$('region').value=$('other').value;$('other').value=a;updateInfo();
  };
  $('more').onclick=()=>{expanded=!expanded;shifts()};
  $('export').onclick=download;
  $('print').onclick=()=>window.print();
  $('copy').onclick=async()=>{
    try{await navigator.clipboard.writeText($('share').href);$('copied').textContent='Filter link copied. Your pay and ad text stay private.'}
    catch{$('copied').textContent='Use “Link to filters only” to copy the address.'}
  };
  const params=new URLSearchParams(location.search);
  const base={...defaults};
  const keys=['noc','region','other','month','unit','shift','work'];
  const fromLink=keys.some(k=>params.has(k));
  if(fromLink){base.low='';base.high=''}
  renderJobs(defaults.noc);
  let invalid=false;
  for(const k of keys){
    if(!params.has(k))continue;
    if([...$(k).options].some(o=>o.value===params.get(k)))base[k]=params.get(k);
    else invalid=true;
  }
  setForm(base);
  if(invalid){
    updateInfo();$('state').textContent='Some linked filters are unavailable. Check the selections before comparing.';return;
  }
  confirm(false);
  if(!fromLink)$('state').textContent='Example · illustrative pay range, actual posting records';
}

fetch('./edition.json').then(r=>{if(!r.ok)throw Error('File unavailable');return r.json()}).then(d=>{
  if(d.schema!==1||!d.rows[defaults.noc])throw Error('Unknown edition');
  data=d;init();
}).catch(()=>{$('state').textContent='The comparison file did not load. Reload or use the occupation tables and source files.'});
