// All monetary math uses Canadian cents. Identical fact tuples carry row counts.
export const normalize = s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^0-9a-z]+/g,' ').trim();
export const needed=5;

export function occupations(data) {
  return Object.entries(data.names).map(([code,name])=>{
    const words=[name,...(data.aliases[code]||[])].map(normalize);
    return {code,name,words,filter:[code,...words].join(' ')};
  }).sort((a,b)=>a.name.localeCompare(b.name));
}

export function filterJobs(choices,term) {
  const words=normalize(term).split(' ');
  return choices.filter(x=>words.every(w=>x.filter.includes(w)));
}

export function suggest(choices,text) {
  const clean=' '+normalize(text.slice(0,1600))+' ';
  const entries=[];
  for(const item of choices) {
    let weight=clean.includes(' noc '+item.code+' ')?1000:0;
    for(const phrase of item.words) {
      if(phrase.length<3) continue;
      const i=clean.indexOf(' '+phrase+' ');
      if(i>=0)weight=Math.max(weight,phrase.length+(i<85?20:0)+(i===0?20:0));
    }
    if(weight)entries.push({...item,weight});
  }
  return entries.sort((a,b)=>b.weight-a.weight).slice(0,4);
}

const wages=/\$\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d{1,2})?\s*(?:[Kk]\b)?/g;
const periods=[
  ['Bi-weekly', /\b(?:bi[- ]?week(?:ly)?|every (?:two|2) weeks)\b/i],
  ['Hour', /\b(?:hourly|per hour|an hour|per hr)\b|\/\s*(?:h|hr|hour)\b/i],
  ['Year', /\b(?:annually|annual|yearly|per year|a year|per annum)\b|\/\s*(?:yr|year)\b/i],
  ['Week', /\b(?:weekly|per week|a week)\b|\/\s*(?:wk|week)\b/i],
  ['Month', /\b(?:monthly|per month|a month)\b|\/\s*(?:mo|month)\b/i],
  ['Day', /\b(?:daily|per day|a day)\b|\/\s*day\b/i]
];
const terms=[
  ['Weekend',/\bweekends?\b/i],['Evening',/\bevenings?\b/i],['Night',/\b(?:overnight|nights?)\b/i],
  ['Overtime',/\bovertime\b/i],['Oncall',/\bon[- ]call\b/i],['Flex',/\bflexible (?:hours|shifts|schedule)\b/i],
  ['Day',/\bday shift\b/i],['Morning',/\bmornings?\b/i],['Early',/\bearly morning\b/i],
  ['Telework',/\b(?:remote|telework|hybrid|work from home)\b/i],['Dental',/\bdental\b/i],['Pension',/\bpension\b/i]
];
const amount=s=>Number(s.replace(/[$,\sKk]/g,''))*(/[Kk]/.test(s)?1000:1);
export function readAd(value,choices){
  const text=value.slice(0,20000);
  const matches=Array.from(text.matchAll(wages));
  let low='',high='',unit='',ambiguous=false;
  if(matches.length){
    const first=matches[0],second=matches[1];
    low=amount(first[0]);
    let end=first.index+first[0].length;
    const join=second&&text.slice(end,second.index).trim();
    if(second&&/^(?:[-–—]|to)$/i.test(join)) {
      high=amount(second[0]);end=second.index+second[0].length;
    } else {
      const rest=text.slice(end,end+28).match(/^\s*(?:[-–—]|to)\s*(\d[\d,]*(?:\.\d{1,2})?[kK]?)/i);
      if(rest){high=amount(rest[1]);end+=rest[0].length;}
    }
    if(high && /k$/i.test(text.slice(0,end)) && !/k/i.test(first[0]) && low<1000)low*=1000;
    ambiguous=matches.some(m=>m.index>=end);
    const after=text.slice(end,end+25),before=text.slice(Math.max(0,first.index-24),first.index);
    unit=periods.find(([,r])=>r.test(after))?.[0]||periods.find(([,r])=>r.test(before))?.[0]||'';
  }
  const flags=terms.filter(([,re])=>re.test(text)).map(([name])=>name);
  const kind=/\bpart[ -]time\b/i.test(text)?'Part time':/\bfull[ -]time\b/i.test(text)?'Full time':'';
  return {low,high,unit,ambiguous,flags,kind,options:suggest(choices,text)};
}

export function inArea(data,location,region) {
  return region==='CA'||region===location||region===data.places[location][1];
}

export function quantile(series,q) {
  const i=(series.length-1)*q;
  return series[Math.floor(i)]*(1-(i%1))+series[Math.ceil(i)]*(i%1);
}

export function compute(data,pick,region){
  const eligible=[],low=[],high=[],mentions=data.shifts.map(()=>0);
  let all=0,other=0,unusable=0,n=0;
  for(const row of data.rows[pick.noc]||[]){
    const [month,loc,unit,kind,a,b,flags,count]=row;
    if(!inArea(data,loc,region))continue;
    if(pick.month && pick.month!==data.editions[month].month)continue;
    if(pick.work && pick.work!==data.kinds[kind])continue;
    all+=count;
    if(!a||b<a){unusable+=count;continue;}
    if(data.units[unit]!==pick.unit){other+=count;continue;}
    if(pick.shift && !(flags & (1<<data.shifts.indexOf(pick.shift))))continue;
    n+=count;eligible.push(row);
    for(let i=0;i<count;i++){low.push(a);high.push(b)}
    data.shifts.forEach((_,j)=>{if(flags&(1<<j))mentions[j]+=count});
  }
  const base={n,region,all,other,unusable,outsideShift:all-other-unusable-n};
  if(n<needed)return base;
  low.sort((a,b)=>a-b);high.sort((a,b)=>a-b);
  const result={...base,mentions,first:quantile(low,.5),upper:quantile(high,.5),
    fixed:eligible.reduce((v,r)=>v+(r[4]===r[5]?r[7]:0),0)};
  if(pick.low){
    const bound=pick.high||pick.low;
    result.below=0;result.above=0;
    for(const [,,,,a,b,,count] of eligible){
      if(b<pick.low)result.below+=count;
      else if(a>bound)result.above+=count;
    }
    result.overlap=n-result.above-result.below;
  }
  return result;
}

export function wageLink(data,pick) {
  const a=data.places[pick.region][2],b=data.places[pick.other][2];
  if(a===b)return null;
  return 'https://coolcode.ca/wagewindow/?'+new URLSearchParams({noc:pick.noc,region:a,other:b})+'#wage-compare';
}

export function publicParams(pick){
  const params=new URLSearchParams();
  for(const k of ['noc','region','other','unit','month','work','shift'])if(pick[k])params.set(k,pick[k]);
  return params.toString();
}
