import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {compute, occupations, readAd, filterJobs, publicParams, wageLink} from '../web/model.mjs';

const edition=JSON.parse(readFileSync(new URL('../web/edition.json',import.meta.url)));
const choices=occupations(edition);
const pick={noc:'63200',region:'ER1250',other:'ER5920',unit:'Hour',low:2200,high:2500};
const data={
  places:edition.places, units:['Hour','Year'], kinds:['Full time','Part time'],
  shifts:['Weekend','Evening'], editions:[{month:'2026-08'},{month:'2026-09'}],
  rows:{63200:[
    [0,'ER1250',0,0,1700,1700,1,1],
    [0,'ER1250',0,0,1800,2200,2,1],
    [0,'ER1250',0,0,1900,2100,1,1],
    [0,'ER1250',0,0,1901,2000,1,1],
    [0,'ER1250',0,0,2400,2500,3,1],
    [0,'ER1250',0,0,2600,2600,1,1],
    [0,'ER1250',1,0,9000000,9000000,0,3],
    [0,'ER1250',1,0,0,0,0,2],
    [1,'ER1250',0,1,1600,1700,1,4],
    [1,'NS',0,0,1600,1700,1,2],
    [1,'BC',0,0,1600,1700,1,3]
  ]}
};

test('search common titles, occupational codes and a new occupation outside defaults',()=>{
  assert.equal(filterJobs(choices,'13110')[0].code,'13110');
  assert.ok(filterJobs(choices,'admin assistant').some(x=>x.code==='13110'));
  assert.equal(filterJobs(choices,'zzxxyyzz').length,0);
  const extended=occupations({names:{'00001':'Café assistants'},aliases:{'00001':['junior barista']}});
  assert.equal(filterJobs(extended,'cafe')[0].code,'00001');
  assert.equal(readAd('Junior barista',extended).options[0].code,'00001');
});

test('ad text gives suggestions only, preserving ambiguous wording for review',()=>{
  const a=readAd('Line cook · $22 to $25.25 hourly. Full time, no weekends. Dental.',choices);
  assert.equal(a.options[0].code,'63200');
  assert.equal(a.low,22);assert.equal(a.high,25.25);assert.equal(a.unit,'Hour');
  assert.equal(a.kind,'Full time');
  assert.deepEqual(a.flags,['Weekend','Dental']);
  assert.equal(a.ambiguous,false);
  const b=readAd('Software developer · $90–110K annually, hybrid and $4,000 sign-on bonus',choices);
  assert.equal(b.options[0].code,'21232');
  assert.deepEqual([b.low,b.high,b.unit,b.ambiguous],[90000,110000,'Year',true]);
  assert.equal(readAd('NOC 13110 with a line cook',choices).options[0].code,'13110');
  assert.equal(readAd('Pay $12.50',choices).unit,'');
  assert.equal(readAd('No pay provided',choices).low,'');
  for(const [text,unit] of [['$28/h','Hour'],['$675 per week','Week'],['$2,100 bi-weekly','Bi-weekly'],
    ['$4,000/month','Month'],['$190 daily','Day'],['annual $72,000 to $82,000','Year']]){
    assert.equal(readAd(text,choices).unit,unit);
  }
});

test('same-period medians, inclusive range overlap, repeated rows and audit counts',()=>{
  const r=compute(data,{...pick,month:'2026-08'},pick.region);
  assert.deepEqual([r.n,r.all,r.other,r.unusable,r.outsideShift],[6,11,3,2,0]);
  assert.deepEqual([r.first,r.upper,r.fixed,r.mentions],[1900.5,2150,2,[5,2]]);
  assert.deepEqual([r.below,r.overlap,r.above],[3,2,1]);
  const s=compute(data,{...pick,shift:'Weekend',work:'Full time',high:0},pick.region);
  assert.deepEqual([s.n,s.outsideShift,s.mentions,s.overlap],[5,1,[5,1],0]);
  assert.equal(compute(data,pick,pick.region).n,10);
  assert.equal(compute(data,pick,'NS').n,12);
  assert.equal(compute(data,pick,'CA').n,15);
});

test('small, empty and wrong-period samples never get pay or shift statistics',()=>{
  for(const region of ['BC','ON','ER1250']){
    const r=compute(data,{...pick,unit:'Year'},region);
    assert.ok(r.n<5);
    for(const k of ['first','upper','mentions','overlap','above','below'])assert.ok(!(k in r));
  }
});

test('edition contains rows for all linked occupations and real regional comparisons',()=>{
  assert.deepEqual(choices.map(x=>x.code).sort(),Object.keys(edition.rows).sort());
  assert.ok(compute(edition,pick,pick.region).n>=5);
  assert.ok(compute(edition,pick,pick.other).n>=5);
  assert.ok(compute(edition,{...pick,noc:'21232',unit:'Year'},'CA').n>=5);
  assert.ok(compute(edition,{...pick,noc:'13110'},'ON').n>=5);
});

test('only validated public filter names travel, wage geography identifiers differ by province',()=>{
  const example={...pick,ad:'private',employer:'private',unit:'Hour',work:'Full time',shift:'Weekend'};
  assert.equal(publicParams(example),'noc=63200&region=ER1250&other=ER5920&unit=Hour&work=Full+time&shift=Weekend');
  assert.equal(wageLink(data,example),'https://coolcode.ca/wagewindow/?noc=63200&region=ER1250&other=ER5920#wage-compare');
  assert.equal(wageLink(data,{...example,region:'ON',other:'CA'}),'https://coolcode.ca/wagewindow/?noc=63200&region=ER35&other=ER00#wage-compare');
  assert.equal(wageLink(data,{...example,region:'CA',other:'CA'}),null);
});
