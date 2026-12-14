// Reader controls and vector cover. No fetching, analytics, fonts or hosted dependencies.
function icon(k) {
 const paths={
  search:'M20 20l-5-5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0',
  theme:'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
  print:'M6 8V3h12v5 M6 17H3V8h18v9h-3 M6 14h12v7H6z M17 11h1',
  arrow:'M4 12h16m-6-6 6 6-6 6',
  book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  checked:'M12 2l8 3v6q0 6-8 11-8-5-8-11V5z M8 11l3 3 5-5',
  team:'M14 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2 M12 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M16 4a4 4 0 0 1 0 7 M17 15q5 1 5 6',
  code:'M7 6l-6 6 6 6 M17 6l6 6-6 6 M14 3l-4 18',
  world:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M2 12h20 M12 2q-9 10 0 20 9-10 0-20',
  network:'M4 14l7-9 9 10-12 3 M7 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0 M14 5a3 3 0 1 1-6 0 3 3 0 0 1 6 0 M23 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  save:'M6 3h12v18l-6-5-6 5z', compare:'M3 4h7v16H3z M14 4h7v16h-7z'
 };
 return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`
}
function cover(){
 // Project a ridged surface. The graphic is illustrative, not a fitted statistical surface.
 const g=(x,y)=>Math.exp(-x*x-y*y);
 function point(u,v){
  const z=164*g((u-.06)*2.45,(v+.15)*2.45)+86*g((u+.65)*3,(v-.02)*3.6)+79*g((u-.77)*3,(v-.14)*3.2)+14*Math.sin(6*u-5*v)*g(u,v);
  return [(328+229*u+105*v).toFixed(1),(255-37*u+69*v-z).toFixed(1)]
 }
 let s='<svg viewBox="0 0 680 380" fill="none"><defs><linearGradient id="ridge"><stop stop-color="#75b6a0"/><stop offset=".45" stop-color="#005f58"/><stop offset="1" stop-color="#449182"/></linearGradient><pattern id="dots" width="14" height="14" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r=".8" fill="#488578" opacity=".38"/></pattern></defs>';
 s+='<rect x="60" y="12" width="610" height="350" fill="url(#dots)" opacity=".55"/><g stroke="#669d8e" stroke-width=".7"><circle cx="347" cy="191" r="158" stroke-dasharray="3 5"/><ellipse cx="345" cy="207" rx="278" ry="120" transform="rotate(-14 345 207)"/><path d="M54 204H660M347 16V362" stroke-dasharray="4 5"/></g>';
 s+='<circle cx="457" cy="104" r="46" fill="#ea8850"/><g stroke="#f0a06c"><circle cx="457" cy="104" r="52" stroke-dasharray="1 4" stroke-width="2"/></g>';
 for(let j=0;j<=56;j++){
  const v=j/28-1,points=[];
  for(let i=0;i<=100;i++)points.push(point(i/50-1,v));
  s+=`<polyline points="${points.join(' ')}" stroke="url(#ridge)" stroke-width="${j%7===0?1.55:.9}" opacity=".92"/>`
 }
 for(let i=0;i<=60;i++){
  const u=i/30-1,points=[];
  for(let j=0;j<=56;j++)points.push(point(u,j/28-1));
  s+=`<polyline points="${points.join(' ')}" stroke="#127967" stroke-width=".68" opacity=".46"/>`
 }
 for(const [x,y] of [[347,33],[114,136],[606,159],[143,288],[516,292],[262,84]]){
  s+=`<circle cx="${x}" cy="${y}" r="4" fill="#087966" stroke="#f0f5ee" stroke-width="1.7"/><circle cx="${x}" cy="${y}" r="8" stroke="#378d7d" opacity=".5"/>`
 }
 for(const [x,y] of [[52,204],[565,44],[650,327],[171,55],[347,360]])s+=`<path d="M${x-5} ${y}h10m-5-5v10" stroke="#0c7365"/>`;
 $('atlas-art').innerHTML=s+'</svg>';
}
cover();
['book','checked','team','code','world'].forEach((k,i)=>document.querySelectorAll('.stat')[i].insertAdjacentHTML('afterbegin',icon(k)));
const go=id=>{ const fold=$(id).querySelector('details.library-fold');if(fold)fold.open=true;$(id).scrollIntoView({block:'start'}); };
const controls=[
 ['jump','search',tr('检索文献','Search'),()=>{go('works');$('wq').focus({preventScroll:true})}],
 ['theme','theme',tr('明暗主题','Theme'),()=>document.documentElement.classList.toggle('dark')],
 ['print','print',tr('打印','Print'),()=>window.print()],
 ['locale','',en?'简中':'EN',()=>{const url=new URL(location.href);url.searchParams.set('ui',en?'zh':'en');location.href=url.href}]
];
for(const [id,k,text,action] of controls){
 const b=$(id); b.setAttribute('aria-label',text);b.title=text;b.onclick=action;
 b.innerHTML=(k?icon(k):text)+(id==='jump'?`<span>${text}</span><kbd>/</kbd>`:'');
}
$('jump').hidden=!W.length;
document.addEventListener('keydown',e=>{
 if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!document.querySelector('dialog[open]')&&
   !e.target.matches('input,textarea,select')&&W.length){e.preventDefault();$('jump').click()}
 if(['Enter',' '].includes(e.key)&&e.target.matches('[role=button]')){e.preventDefault();e.target.click()}
});
document.querySelectorAll('#toc a').forEach((a,i)=>{
 a.innerHTML=`<span>${String(i+1).padStart(2,'0')}</span>${esc(a.textContent.replace(/^\d+\s*/,''))}`;
});
document.querySelector('#toc a')?.classList.add('active');
document.querySelectorAll('h2 .no').forEach(el=>el.textContent=el.textContent.padStart(2,'0'));
function button(parent,txt,action,id){
 const b=document.createElement('button');b.type='button';b.innerHTML=txt;b.onclick=action;
 if(id)b.id=id;$(parent).appendChild(b);return b;
}
if(W.length){
 button('cover-actions',tr('方向导读','Reading guide')+icon('arrow'),()=>go('taxonomy'),'guide-jump');
 button('cover-actions',tr('查文献','Works'),()=>go('works'));
 button('cover-actions',icon('network')+tr('图谱','Atlas'),()=>go('explore'));
}
const workByID=new Map(W.map(w=>[w.id,w]));
const byIndex=new Map(W.map((w,i)=>[w.id,i]));
const entries=groups.flatMap(key=>(DATA.analysis[key]||[]).map((c,i)=>({...c,group:key,elementId:'fd-'+key+'-'+i})));
const heading={claims:tr('关键发现','Finding'),debates:tr('研究争议','Debate'),gaps:tr('待研究问题','Open question')};
const stance={support:tr('支持','Support'),challenge:tr('不同结论','Challenge'),context:tr('背景','Context')};
const level={abstract:tr('摘要','Abstract'),full_text:tr('全文','Full text'),official:tr('官方资料','Official'),metadata:tr('元数据','Metadata')};
function reviewHistory(c){
 const decisions={confirm:tr('结论保留','Confirmed'),qualify:tr('补充适用条件','Qualified'),
  correct:tr('修正结论','Corrected'),insufficient:tr('证据不足','Insufficient evidence')};
 return c.evidence.filter(e=>e.review).map(e=>`<details class="review-diff">
  <summary>${tr('全文复核','Full text reviewed')} · ${decisions[e.review.decision]||''} · ${esc(e.locator)}</summary>
  <b>${esc(workByID.get(e.work).name)} · ${esc(e.review.date)}</b>
  <p>${tr('原判断','Before')}　${esc(e.review.previous)}</p>
  <p>${tr('复核后','After')}　${esc(e.finding)}</p></details>`).join('');
}
function cite(w,e){
 return `<button class="cite" data-work="${byIndex.get(w.id)}" title="${esc(w.title||w.name)}">[${w.refNumber}] ${esc(w.name.length>28?w.name.slice(0,26)+'…':w.name)} · ${level[e.level]} ↗</button>`;
}
// The author chooses the order and comparable measurements. Legacy reports keep input order.
function renderFindings(){
 if(!entries.length)return;
 const root=$('claims'),section=$('evidence');
 const ranked=entries.filter(c=>c.focus).sort((a,b)=>a.focus.order-b.focus.order);
 const main=ranked.length?ranked:entries.slice(0,3);
 const other=entries.filter(c=>!main.includes(c));
 const down='<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.6" aria-hidden="true"><path d="m3.5 6 4.5 4.5L12.5 6"/></svg>';
 const fields={
  conditions:tr('适用条件','Scope'), limitations:tr('解读限制','Limitations'),
  risk:tr('风险','Risk'), next_step:tr('如何验证','Next step'), resources:tr('所需资源','Resources')
 };
 const hide=tr('收起证据','Hide evidence'), read=tr('查看证据','Show evidence');
 const mast=document.createElement('div');
 mast.className='fd-mast';
 section.prepend(mast);
 mast.append(section.querySelector('h2'));
 const all=document.createElement('button');
 all.type='button'; all.id='fd-all'; all.setAttribute('aria-controls','claims');
 if(entries.length>1)mast.append(all);

 function summary(c){
  const mark=c.focus?.emphasis;
  if(!mark)return esc(c.summary);
  const i=c.summary.indexOf(mark);
  return esc(c.summary.slice(0,i))+'<strong>'+esc(mark)+'</strong>'+esc(c.summary.slice(i+mark.length));
 }
 function plot(e){
  const w=workByID.get(e.work);
  const {rows,unit,total,highlight,caution,metric}=e.chart;
  const max=total||(unit==='%'?100:Math.max(...rows.map(row=>row[1])));
  const scale=total||unit==='%'?'':` · 0–${max} ${esc(unit)}`;
  const bars=rows.map(([label,v])=>{
   const key=label===highlight;
   const value=total?`${v}/${total}`:v+(unit==='%'?'%':' '+esc(unit));
   const graphic=total && total<=50?
    `<span class="fd-blocks" aria-hidden="true">${Array.from({length:total},(_,j)=>`<i${j<v?' class="fd-fill"':''}></i>`).join('')}</span>`:
    `<span class="fd-track" aria-hidden="true"><i class="fd-fill" style="width:${max?v/max*100:0}%"></i></span>`;
   return `<div class="fd-row${key?' fd-key':''}"><span>${esc(label)}</span>${graphic}<b>${value}</b></div>`;
  }).join('');
  const status={preprint:tr('预印本','Preprint'),corrected:tr('已更正','Corrected'),
   reported:tr('自报','Self-reported')}[w.verification];
  const source=[status,level[e.level]].filter(Boolean).join(' · ');
  return `<figure class="fd-plot${caution?' fd-attention':''}">
   <figcaption><span>${esc(metric)}${scale}</span>
    <button type="button" class="fd-source" data-work="${byIndex.get(w.id)}" title="${esc(workTip(w))} · ${esc(e.locator)}"
     aria-label="${source} [${w.refNumber}] ${esc(w.name)} · ${esc(e.locator)}">${source} [${w.refNumber}] ↗</button>
   </figcaption><div class="fd-bars">${bars}</div></figure>`;
 }
 function field(c,k){
  return `<div class="fd-limit"><b>${fields[k]}</b>${esc(c[k])}</div>`;
 }
 function finding(c,i){
  const major=main.includes(c);
  const source=c.evidence.find(e=>e.chart);
  const reviewed=c.evidence.some(e=>e.review);
  const keys=Object.keys(fields).filter(k=>c[k]);
  // With no common scale, show short scope notes alongside a featured finding.
  const notes=major && !source && c.focus && !reviewed?keys.filter(k=>String(c[k]).length<=100).slice(0,2):[];
  const id=c.elementId;
  const attrs=`class="fd-trigger" type="button" id="${id}-toggle" aria-controls="${id}" aria-expanded="false"`;
  const tag=reviewed?tr('全文复核','Reviewed'):(c.focus?.label||heading[c.group]);
  const side=source?plot(source):notes.length?`<div class="fd-context">${notes.map(k=>field(c,k)).join('')}</div>`:'';
  const title=major?`<div class="fd-face${side?'':' fd-wide'}">
    <div class="fd-words"><h3><button ${attrs}>
     <span class="fd-kicker"><span class="fd-idx">${String(i+1).padStart(2,'0')}</span>${esc(tag)}</span>
     <span class="fd-action"><span class="fd-read">${read}</span><span class="fd-hide">${hide}</span>${down}</span>
     <strong>${esc(c.text)}</strong>
    </button></h3>${c.summary?`<p>${summary(c)}</p>`:''}</div>${side}</div>`:
    `<h4><button ${attrs}><span>${reviewed?esc(tag)+' · ':''}${esc(c.text)}</span>${down}</button></h4>`;
  const sources=source?[source,...c.evidence.filter(e=>e!==source)]:c.evidence;
  const evidence=sources.map(e=>{
   const w=workByID.get(e.work);
   return `<li><div class="fd-refline">${cite(w,e)}<span>${stance[e.stance||'support']}</span>
    ${external(e.url||w.url,e.locator)}</div><p>${esc(e.finding)}</p></li>`;
  }).join('');
  return `<article class="finding ${major?'fd-major':'fd-minor'}">${title}
   <div class="fd-detail" id="${id}" role="group" aria-labelledby="${id}-toggle">
    ${!major&&c.summary?`<p class="fd-note">${esc(c.summary)}</p>`:''}
    <ul>${evidence}</ul>${keys.filter(k=>!notes.includes(k)).map(k=>field(c,k)).join('')}
    ${reviewHistory(c)}
   </div></article>`;
 }
 function column(title,items){
  return items.length?`<div class="fd-column"><h3>${title}</h3>${items.map(finding).join('')}</div>`:'';
 }
 const questions=other.filter(c=>c.group!=='claims');
 const questionTitle=questions.every(c=>c.group==='gaps')?tr('待研究问题','Open questions'):
  questions.every(c=>c.group==='debates')?tr('研究争议','Debates'):tr('争议与待解问题','Debates and open questions');
 const extra=column(tr('更多研究发现','More findings'),other.filter(c=>c.group==='claims'))+column(questionTitle,questions);
 root.innerHTML=`<div class="fd-focus">${main.map(finding).join('')}</div>`+(extra?`<div class="fd-extra">${extra}</div>`:'');
 const buttons=[...root.querySelectorAll('.fd-trigger')];
 const isOpen=b=>b.getAttribute('aria-expanded')==='true';
 function refresh(){
  const every=buttons.every(isOpen);
  all.setAttribute('aria-expanded',String(every));
  all.innerHTML=(every?tr('全部收起','Collapse all'):tr('全部展开','Expand all'))+down;
 }
 function setOpen(b,on){
  b.setAttribute('aria-expanded',String(on));
  b.closest('.finding').classList.toggle('fd-open',on);
 }
 all.onclick=()=>{
  const expand=!buttons.every(isOpen);
  buttons.forEach(b=>setOpen(b,expand));
  refresh();
 };
 root.addEventListener('click',event=>{
  const b=event.target.closest('.fd-trigger');
  if(b){setOpen(b,!isOpen(b));refresh()}
 });
 refresh();
}
renderFindings();
if(has.scope){
 const facts=[];
 if(W.length)facts.push(tr(`收录 ${W.length} 项`,`${W.length} ${W.length===1?'item':'items'}`));
 if(DATA.checkDate)facts.push(tr('核查于 ','Checked ')+DATA.checkDate);
 $('scope-facts').textContent=facts.join(' · ');
 const fold=$('scope-details');
 const label=fold.querySelector('.scope-toggle');
 function updateLabel(){label.textContent=fold.open?tr('收起','Hide'):tr('展开','Show')}
 updateLabel();
 fold.addEventListener('toggle',updateLabel);
}
const flow=DATA.analysis.flow;
if(flow){
 const labels={retrieved:tr('检索','Retrieved'),unique:tr('去重后','Unique'),screened:tr('筛选','Screened'),excluded:tr('排除','Excluded'),included:tr('纳入','Included')};
 $('scope-body').insertAdjacentHTML('beforeend',`<div class="flow" lang="${en?'en':'zh'}">${Object.keys(labels).filter(k=>flow[k]!=null).map(k=>`<div>${labels[k]}<b>${esc(flow[k])}</b></div>`).join('')}</div>`)
}
const depthNames={...level,excerpt:tr('全文节选','Excerpts')};
if(DATA.review){
 const {batches,reading,selection}=DATA.review;
 const counts=Object.entries(reading||{}).map(([key,n])=>esc(depthNames[key]||tr('未记录','Unrecorded'))+' '+esc(n));
 const details=[batches?tr('检索批次','Search batches')+' '+esc(batches):'',counts.length?tr('阅读层级','Reading depth')+'　'+counts.join(' · '):'',esc(selection||'')];
 $('scope-body').insertAdjacentHTML('beforeend',details.filter(Boolean).map(s=>`<p>${s}</p>`).join(''));
}
function external(url,label){
 return url?`<a href="${safeUrl(url)}" rel="noopener" target="_blank">${esc(label)} ↗</a>`:'';
}
const attributes=[
 ['title','正式题名','Title'],['method','方法原理','Method'],['datasets','数据集','Datasets'],['requirements','数据需求','Requirements'],
 ['strengths','优势','Strengths'],['limitations','局限','Limitations'],['use_case','适用场景','Use case'],
 ['conditions','评测条件','Evaluation'],['contrib','主要贡献','Contribution'],['status','发表状态','Status'],
 documentDates?['date','记录日期','Record date']:['date','首次公开','First public'],['published_online','期刊在线','Online'],['journalYear','期刊卷期年','Journal year'],['citationYear','引用年份','Citation year'],['locator','证据位置','Evidence location'],['doi','DOI','DOI'],
 ['inst','署名单位','Institution'],['affiliations','相关机构','Affiliations'],['authors','作者','Authors'],['found_via','检索来源','Discovery'],
 ['checked','核查日期','Checked']
];
const showValue=v=>esc(Array.isArray(v)?v.join(' · '):v||'—');
function showWork(w){
 const notes=entries.flatMap(c=>c.evidence.filter(e=>e.work===w.id).map(e=>`<div class="evidence-note"><b>${esc(c.text)}</b><p>${esc(e.finding)}</p>
  ${stance[e.stance||'support']} · ${level[e.level]} · ${external(e.url||w.url,e.locator)}</div>`));
 $('detail').innerHTML=`<div class="byline">${documentDates?tr('材料','RECORD'):tr('文献','WORK')} / ${w.refNumber} &nbsp; · &nbsp; ${esc(w.name)}</div><h2>${esc(workLabel(w))}</h2>
 <div class="ref-link">${external(w.url,tr('原文','Source'))} ${external(w.verification_url,tr('核查来源','Verification'))} ${external(w.preprint_url,tr('预印本','Preprint'))}</div>
 ${(w.changes||[]).map(change=>`<div class="evidence-note"><b>${external(change.url,tr('版本核查','Edition review'))}</b> · ${esc(change.checked)}<p>${esc(change.note)}</p></div>`).join('')}
 ${availability(w)}${notes.join('')}<dl>
 ${depthNames[w.reading_depth]?`<dt>${tr('阅读层级','Reading depth')}</dt><dd>${esc(depthNames[w.reading_depth])}</dd>`:''}
 ${w.version_check?`<dt>${tr('发表核查','Publication check')}</dt><dd>${external(w.version_check.url,w.version_check.checked)} ${esc(w.version_check.note)}</dd>`:''}
 <dt>${tr('国家和地区','Region')}</dt>
 <dd>${esc(geoLabel(w.country))} ${esc(w.location?.basis)} ${esc(w.location?.checked)} ${geoEvidence(w)}</dd>
 ${attributes.filter(([k])=>w[k]).map(([k,z,a])=>`<dt>${tr(z,a)}</dt><dd>${showValue(w[k])}</dd>`).join('')}</dl>
 <div class="tools">${workActions(w,false)}</div>`;
 if(!$('drawer').open)$('drawer').showModal();
 $('drawer').scrollTop=0;
}
$('close').onclick=()=>$('drawer').close();
function workActions(w,detail=true){
 const i=indexes.get(w);
 return `<div class="tools">${detail?`<button data-work="${i}">${tr('详情','Details')}</button>`:''}
 <button data-save="${i}" aria-pressed="${saved.has(w.id)}" title="${tr('收藏','Bookmark')}" aria-label="${tr('收藏','Bookmark')}" class="${saved.has(w.id)?'saved':''}">${icon('save')}</button>
 <button data-compare="${i}" aria-pressed="${selected.has(w.id)}">${selected.has(w.id)?'✓':'+'} ${tr('对比','Compare')}</button></div>`;
}
function matrix(works){
 const rows=attributes.filter(([k])=>works.some(w=>w[k]?.length||w[k])&&k!=='authors');
 $('matrix').innerHTML=`<h2>${tr('方法与证据对比','Methods and evidence')}</h2><p>${tr('不同数据、任务或评价条件下的结果不能直接排名。','Results from different tasks, datasets or protocols are not directly comparable.')}</p>
 <div class="tbl-wrap"><table><thead><tr><th>${tr('维度','Field')}</th>${works.map(w=>`<th>${external(w.url,w.name)}</th>`).join('')}</tr></thead><tbody>
 ${rows.map(([k,z,a])=>`<tr><td>${tr(z,a)}</td>${works.map(w=>`<td>${showValue(w[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
 $('compare').showModal();
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 const d=b.dataset;
 if('work' in d){showWork(W[d.work]);return}
 if(!('save' in d||'compare' in d))return;
 const w=W[d.save??d.compare],set='save' in d?saved:selected;
 if(set.has(w.id))set.delete(w.id);else set.add(w.id);
 if(set===saved){try{localStorage.setItem('atlas:'+location.pathname,JSON.stringify([...saved]))}catch{}}
 updateActions();renderW();if($('drawer').open)showWork(w);
});
function updateActions(){
 $('compare-now').textContent=tr('对比','Compare')+' ('+selected.size+')';
 $('compare-now').disabled=selected.size<2;
 $('favorites').innerHTML=icon('save')+tr('收藏','Saved')+' ('+W.filter(w=>saved.has(w.id)).length+')';
 $('favorites').setAttribute('aria-pressed',String(favoritesOnly));
 $('landmarks').setAttribute('aria-pressed',String(landmarksOnly));
}
$('wq').placeholder=tr('搜索简称、标题、作者、DOI、机构、地区、方法…','Search names, titles, authors, DOI, affiliations, regions, methods…');
$('wq').setAttribute('aria-label',$('wq').placeholder);
$('wst').querySelector('option[value="f"]')?.remove();
button('work-actions','',()=>{favoritesOnly=!favoritesOnly;updateActions();renderW()},'favorites');
button('work-actions','★ '+tr('代表作','Featured'),()=>{landmarksOnly=!landmarksOnly;updateActions();renderW()},'landmarks');
button('work-actions','',()=>matrix(W.filter(w=>selected.has(w.id))),'compare-now');
button('work-actions',tr('重置','Reset'),()=>{
 for(const id of ['wst','wyr','wq'])$(id).value='';
 landmarksOnly=favoritesOnly=false;selected.clear();limit=120;filterDir(null);updateActions()
});
updateActions();
$('work-actions').insertAdjacentHTML('beforeend',`<select id="format" aria-label="Export"><option value="bib">BibTeX</option><option value="ris">RIS</option><option value="csv">CSV</option></select>`);
function download(){
 const ext=$('format').value,fields=['name','title','date','published_online','journalYear','citationYear','inst','country','location.url','location.basis','location.checked','doi','url','status','authors','contrib','found_via'];
 const cell=v=>'"'+String(v??'').replace(/^[=+@\-\t\r]/,"'$&").replaceAll('"','""')+'"';
 const text=ext==='csv'?'\ufeff'+[fields.join(','),...wsFiltered.map(w=>fields.map(k=>cell(k.startsWith('location.')?w.location?.[k.slice(9)]:w[k])).join(','))].join('\r\n'):wsFiltered.map(w=>w[ext]).join('\n');
 const a=document.createElement('a');a.download='research-survey.'+ext;
 a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
button('work-actions',tr('导出筛选结果','Export filtered'),download,'download');

button('works',tr('加载更多','Load more'),()=>{limit+=120;renderW()},'more');
renderW();
window.addEventListener('beforeprint',()=>{limit=Infinity;renderW()});
document.querySelector('main').insertAdjacentHTML('afterbegin','<div id="direction-bar" hidden></div>');
function syncDirection(){
 const bar=$('direction-bar');bar.hidden=!wDir;
 bar.textContent=wDir?tr('当前方向 · ','Direction · ')+DIRS[wDir].name+(primaryOnly?tr('（仅主方向）',' (primary only)'):''):'';
 if(wDir)button('direction-bar',tr('清除','Clear'),()=>filterDir(null));
 // Follow a newly selected direction once. A local override replaces it, never intersects it.
 renderGeography(true);renderTL();rDir=RDIRS?wDir:null;renderR(true);
 if(has.map)refreshMap();
 document.dispatchEvent(new CustomEvent('atlasdirection',{detail:wDir}));drawPeriod();drawGraph();
}
const viewNames={
 heat:tr('年度热点','Trends'), cites:tr('论文引用','Citations'),builds_on:tr('方法演化','Lineage'),
 authors:tr('作者合作','Co-authors'), datasets:tr('方法与数据','Datasets'),gaps:tr('研究空白','Gaps')
};
let chartView='heat';
const atlasChart=has.works?mk('network'):null;
for(const [v,label] of Object.entries(viewNames)){
 if(v==='gaps'&&!DATA.analysis.gaps?.length)continue;
 if(!['heat','gaps'].includes(v)&&!W.some(w=>w[v]?.length))continue;
 const b=button('views',label,()=>{chartView=v;drawGraph()});b.dataset.view=v;b.className='chip';
}
function drawGraph(){
 if(!atlasChart)return;
 const dirs=DK.filter(k=>!wDir||k===wDir);
 const pool=chartView==='heat'?W.filter(w=>dirs.includes(w.primary)&&yrValue(w)):W.filter(inDir);
 $('heat-mode').hidden=chartView!=='heat';
 $('views').querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.view===chartView));
 $('graph-legend').innerHTML='';
 $('network').hidden=chartView==='gaps'||!pool.length;
 atlasChart.off('click');
 if(!pool.length){$('chart-note').textContent=tr('没有匹配的工作','No works');return}
 if(chartView==='gaps'){
  $('chart-note').textContent=tr('以下为有待检验的研究问题，文献覆盖不足也可能造成表面空白。','Research questions to test. Limited coverage can also explain apparent gaps.');
  $('graph-legend').innerHTML=`<div class="tbl-wrap"><table><thead><tr>${[tr('问题','Question'),tr('依据','Evidence'),tr('下一步','Next step'),tr('风险','Risk')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead>
   <tbody>${DATA.analysis.gaps.filter(c=>c.evidence.some(e=>inDir(workByID.get(e.work)))).map(c=>`<tr><td>${esc(c.text)}</td><td>${c.evidence.map(e=>cite(workByID.get(e.work),e)).join('')}</td><td>${esc(c.next_step)}</td><td>${esc(c.risk)}</td></tr>`).join('')}</tbody></table></div>`;return
 }
 if(atlasChart.getWidth()!==$('network').clientWidth||atlasChart.getHeight()!==$('network').clientHeight)atlasChart.resize();
 if(chartView==='heat'){
  const years=[...new Set(pool.map(yrValue))].sort();
  const cells=dirs.flatMap((k,y)=>years.map((yr,x)=>[x,y,pool.filter(w=>w.primary===k&&yrValue(w)===yr).length]));
  $('chart-note').textContent=yearLegend(pool)+tr(' 点击色块，只看该年以此为主方向的记录。',' Select a cell for that year and primary direction.');
  atlasChart.setOption({textStyle,grid:{left:6,right:15,top:10,bottom:66,containLabel:true},
   xAxis:{type:'category',axisLabel:{showMaxLabel:true,hideOverlap:true},data:years,splitArea:{show:true}},yAxis:{type:'category',data:dirs.map(k=>DIRS[k].short),axisLabel:{width:110,overflow:'truncate'}},
   tooltip:{confine:true,formatter:p=>esc(DIRS[dirs[p.value[1]]].name)+' · '+years[p.value[0]]+' · '+p.value[2]},
   visualMap:{min:0,max:Math.max(1,...cells.map(x=>x[2])),precision:0,orient:'horizontal',bottom:4,left:'center',inRange:{color:['#e9f0ea','#93d2bf','#067263']}},
   series:[{type:'heatmap',data:cells,label:{show:years.length<=20,formatter:p=>p.value[2]||'·'},itemStyle:{borderColor:'#fafbf7',borderWidth:3,borderRadius:6}}]},{replaceMerge:['series','xAxis','yAxis','visualMap','grid']});
  atlasChart.on('click',p=>{if(!Array.isArray(p.value))return; openShelf(dirs[p.value[1]],true,(yearBasis==='date'?'':'pub:')+years[p.value[0]])});
  return
 }
 const nodes=new Map(),links=new Map();
 function node(id,name,color,work){
  if(!nodes.has(id))nodes.set(id,{id,name,work,itemStyle:{color},symbolSize:16});
  return id;
 }
 function edge(a,b){
  const id=JSON.stringify([a,b]);if(!links.has(id))links.set(id,{source:a,target:b,value:0});
  links.get(id).value++;nodes.get(a).symbolSize=Math.min(42,nodes.get(a).symbolSize+2)
 }
 const paper=w=>node('w:'+w.id,w.name,DC[w.primary],w.id);
 const ordered=pool.slice().sort((a,b)=>Number(b.featured)-Number(a.featured)||a.date.localeCompare(b.date));
 for(const w of ordered.slice(0,100)){
  if(chartView==='authors'){
   const au=[...new Set(w.authors||[])].slice(0,6).map(a=>node('a:'+a,a,'#207e77'));
   au.forEach((a,i)=>au.slice(i+1).forEach(b=>edge(...[a,b].sort())));
  }else if(chartView==='datasets'){
   for(const s of w.datasets||[])edge(paper(w),node('d:'+s,s,'#ce733d'));
  }else{
   for(const id of w[chartView]||[]){
    const other=workByID.get(id);if(other)edge(paper(w),paper(other))
   }
  }
 }
 const desc={authors:tr('每篇前六位作者按原始署名连线，同名未消歧。','First six co-authors per work. Names are not disambiguated.'),
 cites:tr('箭头指向被引用工作。仅显示已核查的样本内引用。','Arrows point to cited works. Only curated links are shown.'),
 builds_on:tr('箭头指向所依据的早期方法。','Arrows point to earlier methods used by each work.'),
 datasets:tr('橙色节点为数据集，其余为论文。','Orange nodes indicate datasets, other nodes indicate papers.')};
 $('chart-note').textContent=desc[chartView]+(pool.length>100?tr(' 图中最多取 100 项工作，里程碑优先。',' Up to 100 works, landmarks first.'):'');
 if(!nodes.size){$('network').hidden=true;$('graph-legend').textContent=tr('该方向暂无已记录的关系。','No recorded links for this direction.');return}
 const list=[...nodes.values()];
 atlasChart.setOption({textStyle,tooltip:{confine:true,formatter:p=>esc(p.data.name||p.data.value)},series:[{type:'graph',layout:'circular',
 circular:{rotateLabel:false},roam:true,center:['50%','50%'],zoom:.76,draggable:true,
 data:list,links:[...links.values()],label:{show:list.length<35,position:'bottom',width:115,overflow:'truncate'},
 emphasis:{focus:'adjacency',label:{show:true}},lineStyle:{color:'source',opacity:.42,curveness:.14},edgeSymbol:['none',chartView==='authors'?'none':'arrow']}]},{replaceMerge:['series','xAxis','yAxis','visualMap','grid']});
 atlasChart.on('click',p=>{if(p.data.work)showWork(workByID.get(p.data.work));else if(p.data.name){$('wq').value=p.data.name;renderW();go('works')}});
}
drawGraph();
for(const el of document.querySelectorAll('span.chip,.phase,.odc.clk,th[data-k]')){
 el.tabIndex=0;el.setAttribute('role','button');
}

// A local report never uploads PDFs. It hands the user back to the original conversation.
if(DATA.requests?.length){
 const rows=DATA.requests;
 const needed=r=>!r.lookup_pending&&(!r.open_url||r.force_request);
 const ask=rows.filter(needed);
 const dialog=document.createElement('dialog');
 dialog.id='reading-request';dialog.setAttribute('aria-labelledby','request-title');
 document.body.appendChild(dialog);
 const show=()=>{dialog.showModal();dialog.scrollTop=0};
 button('cover-actions',(ask.length?tr('待补全文','PDFs needed'):tr('全文入口','Sources'))+' <span>'+(ask.length||rows.length)+'</span>',show,'request-open');
 dialog.innerHTML=`<button aria-label="${tr('关闭','Close')}" id="request-close">×</button>
  <div class="byline">RESEARCH ATLAS &nbsp; / &nbsp; ${tr('证据复核','EVIDENCE REVIEW')}</div>
  <h2 id="request-title">${ask.length?tr('补充论文全文','Add full texts'):tr('核对全文入口','Check access')}</h2>
  <p>${ask.length?tr('只需关注标有「待补全文」的论文。任选一篇，将有权分享的 PDF 发回原对话，无需改名。','Only items marked “PDF needed” need your help. Send any PDF you can share to the original chat. No renaming needed.'):tr('目前无需上传。以下入口仍需核实版本和可访问性。','No upload needed now. Check version and availability at each link.')}</p>
  <div id="request-list">${rows.map((r,i)=>`<article>
   <div class="byline">${String(i+1).padStart(2,'0')} &nbsp; / &nbsp; ${r.lookup_pending?tr('待重试 · 暂无需上传','Lookup pending · No upload needed'):needed(r)?tr('待补全文','PDF needed'):tr('先查公开入口 · 暂无需上传','Public link · No upload needed')}</div>
   <h3>${esc(r.title)}</h3><p>${esc(r.question)}</p>
   ${r.doi?`<div class="request-doi">${external(r.resolver,'DOI  '+r.doi)} <button data-copy="${i}">${tr('复制 DOI','Copy DOI')}</button></div>`:''}
   <div class="ref-link">
    ${r.open_url?external(r.open_url,tr('公开入口','Access link')):''}
    ${r.url!==r.resolver?external(r.url,tr('原文页面','Source')):''}
    ${r.preprint?external(r.preprint,tr('预印本','Preprint')):''}
   </div>
   <details><summary>${tr('关联结论','Related findings')} · ${r.affects.length}</summary>
    ${r.affects.map(t=>`<div>${esc(t)}</div>`).join('')}</details>
   </article>`).join('')}</div>
  <div class="request-bottom">
   <p>${tr('本页不会上传文件。回传后会先核对版本和页码，再生成修订版。你也可以保留初版，稍后再补。','This page does not upload files. The edition and page references must be checked before revision. You can return later.')}</p>
   <div class="tools"><button id="request-download" class="action" ${ask.length?"":'hidden disabled style="display:none"'}>${tr('下载清单','Download list')} · CSV</button>
   <button id="request-later">${tr('稍后再补','Maybe later')}</button></div>

  </div>`;
 $('request-close').onclick=$('request-later').onclick=()=>dialog.close();
 dialog.querySelectorAll('button[data-copy]').forEach(b=>b.onclick=async()=>{
   const doi=rows[Number(b.dataset.copy)].doi;
   try{
    await navigator.clipboard.writeText(doi);
    b.textContent=tr('已复制','Copied');
    setTimeout(()=>b.textContent=tr('复制 DOI','Copy DOI'),1800);
   }catch{
    const range=document.createRange();
    const text=b.previousElementSibling.firstChild;
    range.setStart(text, text.data.indexOf(doi));range.setEnd(text, text.data.indexOf(doi)+doi.length);
    const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
    b.textContent=tr('请手动复制','Copy selection');
   }
 });
 $('request-download').onclick=()=>{
   const csv=DATA.requestCSV;
   const a=document.createElement('a');a.download='fulltext-requests.csv';
   a.href=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
   a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
 };
 if(location.hash==='#fulltext')show();
}
