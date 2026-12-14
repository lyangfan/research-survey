// Publication year is the cited journal volume year. Online dates remain explicit.
const journalYear=w=>w.journalYear||'';
let yearBasis='date';
const hasJournals=W.some(journalYear);
const yrValue=w=>yearBasis==='date'?w.date.slice(0,4):journalYear(w);
const dateLabel=()=>DATA.documentDates?tr('记录年','Record year'):tr('首发年','First public');
const yearControls = (host)=>{
 if(!hasJournals||!host)return;
 host.setAttribute('role','group');host.setAttribute('aria-label',tr('按哪种年份统计','Year basis'));
 for(const [key,title] of [['date',dateLabel()],['journalYear',tr('期刊年','Journal year')]]){
  const b=document.createElement('button');
  b.textContent=title;b.dataset.basis=key;b.setAttribute('aria-pressed',key===yearBasis);
  b.onclick=()=>{yearBasis=key;document.querySelectorAll('[data-basis]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.basis===key));drawPeriod();drawGraph()};
  host.append(b)
 }
};
yearControls($('period-mode'));yearControls($('heat-mode'));
const yearLegend=pool=> {
 const n=pool.filter(yrValue).length;
 return yearBasis==='date'?tr('按'+dateLabel()+'计，共 '+n+' 项。',(DATA.documentDates?'By record year · ':'By first public date · ')+n+' works.'):
 tr('仅计正式期刊论文，按卷期年份统计，共 '+n+' 篇。在线日期另列。','By journal issue year · '+n+' journal papers. Online dates are listed separately.');
};
let periodChart;
function drawPeriod(){
 if(!has.events||!has.works)return;
 const journal=yearBasis==='journalYear',per=journal?'year':DATA.period;
 const pool=W.filter(w=>(!wDir||w.primary===wDir)&&yrValue(w));
 const years=pool.map(w=>+yrValue(w)),bins=[];
 const y0=Math.min(...years),y1=Math.max(...years);
 for(let y=y0;y<=y1;y++){if(per==='year')bins.push(String(y));else if(per==='quarter'){for(let q=1;q<=4;q++)bins.push(y+'Q'+q)}else bins.push(y+'H1',y+'H2')}
 const idx=w=>{const y=+yrValue(w),m=+(w.date.slice(5,7)||'1');return bins.indexOf(per==='year'?String(y):per==='quarter'?y+'Q'+Math.ceil(m/3):y+(m<=6?'H1':'H2'))};
 const lab=b=>per==='half'?b.replace('H1',' '+L.h1).replace('H2',' '+L.h2):b;
 $('c-period-title').textContent=L.chart_period.replace('{period}',L['period_'+per]||per);
 $('period-note').textContent=yearLegend(pool)+tr(' 每项只计入主方向。',' Primary directions only.');
 $('c-half').hidden=!pool.length;if(!pool.length)return;
 const series=DK.filter(k=>!wDir||wDir===k).map(k=>{const arr=bins.map(()=>0);pool.forEach(w=>{if(w.primary===k){const i=idx(w);if(i>=0)arr[i]++}});return{name:DIRS[k].short,type:'bar',stack:'a',data:arr,itemStyle:{color:DC[k]},emphasis:{focus:'series'}}});
 periodChart ||= mk('c-half');
 if(periodChart.getWidth()!==$('c-half').clientWidth)periodChart.resize();
 periodChart.setOption({textStyle,tooltip:{confine:true,trigger:'axis',axisPointer:{type:'shadow'}},legend:{top:0,type:'scroll'},grid:{left:40,right:20,top:48,bottom:30},xAxis:{type:'category',data:bins.map(lab),axisLabel:{showMaxLabel:true}},yAxis:{type:'value',name:L.count_axis,minInterval:1},series},{replaceMerge:['series']});
}
drawPeriod();
function normSearch(v){return String(v).normalize('NFKC').toLowerCase().replace(/[\s‐‑–—-]+/g,' ').trim()}
// A full region name selects the assigned region even when it occurs in a co-affiliation.
const regionQueries=new Map();
for(const c of Object.keys(DATA.cntWork)){
 for(const label of [NM(c),...(DATA.regionNames[c]||[])])regionQueries.set(normSearch(label),c);
}
function matchWork(w,q){
 const region=regionQueries.get(normSearch(q));
 if(region)return w.country===region;
 if(/^region:[a-z]{2}$/i.test(q))return w.country===q.slice(-2).toUpperCase();
 const fields=[w.name,w.title,w.inst,w.status,w.aliases,w.affiliations,w.venue,w.authors,w.doi,w.preprint_doi,w.preprint_url,w.pmid,w.arxiv,w.datasets,w.method,w.dirs,w.contrib,dl(w.dirs).map(k=>DIRS[k]?.name)];

 const terms=String(q).normalize('NFKC').split(/\s+/).map(normSearch).filter(Boolean);
 return terms.length>0 && terms.every(token=>fields.some(f=>f&&normSearch(f).includes(token)));
}
function pubStamp(w){
 const first=w.date.slice(0,4),j=journalYear(w);
 if(!j||j===first)return '';
 return `<span class="pub-stamp">${tr('首发','First')} ${esc(first)} → ${tr('期刊','Journal')} ${esc(j)}</span>`
}
