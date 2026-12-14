function openShelf(k,only=false,y=''){
 for(const id of ['wq','wst'])$(id).value='';
 $('wyr').value=y;favoritesOnly=landmarksOnly=false;limit=120;
 updateActions();filterDir(k,only);go('works')
}
(function mountGuide(){
 const host=$('taxonomy'),catalog=DATA.guides;
 const edition=DATA.editionYear;
 if(W.length>1 && !documentDates){
   const first=W.filter(w=>w.date.slice(0,4)===edition).length;
   const journal=W.filter(w=>journalYear(w)===edition).length;
   const cited=W.filter(w=>w.citationYear===edition).length;
   const shortcuts=[
    [first,edition,tr('年首发','first public')],
    [journal,'pub:'+edition,tr('年期刊','journal papers')],
    [cited,'cite:'+edition,tr('年引用','citation year')]
   ].filter(([n])=>n).map(([n,key,label])=>
     `<button type="button" data-findyear="${key}">${edition} ${label} · ${n} ${icon('arrow')}</button>`);
   if(shortcuts.length)$('resource-review').insertAdjacentHTML('beforebegin',
     `<div class="g-find">${shortcuts.join('')}</div>`)
 }
 const all=k=>W.filter(w=>dl(w.dirs).includes(k));
 const own=k=>W.filter(w=>w.primary===k).sort((a,b)=>a.date.localeCompare(b.date));
 const byid=id=>workByID.get(id);
 const multi=DK.length>1 || W.length>1;
 const pattern=i=>{
   const lines=[
    'M4 12H12C21 12 24 26 32 26H51 M4 26H51 M4 40H12C21 40 24 26 32 26H51 M4 5H18C26 5 30 17 36 17H46 M4 47H18C26 47 30 35 36 35H46',
    'M29 26a6 6 0 1 1-12 0a12 12 0 0 1 24 0a18 18 0 1 1-36 0a24 24 0 0 1 46-9 M34 26a11 11 0 0 1-22 0a17 17 0 0 1 34 0a23 23 0 0 1-36 19',
    'M6 41V30H17V21H28V12H48 M6 32V21H17V12H28V3H48 M6 50V39H17V30H28V21H48'
   ];
   const dots=[[[5,12],[5,26],[5,40],[50,26]],[[29,26],[51,17],[10,45]],[[17,21],[28,12],[47,21]]];
   return `<svg class="g-mark" viewBox="0 0 56 54" aria-hidden="true" fill="none" stroke="currentColor"><path d="${lines[i%3]}" stroke-width="1.45" stroke-linecap="round" opacity=".8"/>${dots[i%3].map(([x,y])=>`<circle cx="${x}" cy="${y}" r="2.6" fill="currentColor" stroke="none"/>`).join('')}</svg>`;
 };
 const marked=(w,g)=>g.path.find(([id])=>id===w.id);
 function dates(w){
   const list=[[documentDates&&!w.first_public_date?tr('记录','Record'):tr('首发','First public'),w.date,w.preprint_url||w.url]];
   if(w.published_online && w.published_online!==w.date)list.push([tr('在线发表','Online'),w.published_online,w.url]);
   if(journalYear(w)&&journalYear(w)!==(w.published_online||w.date).slice(0,4))list.push([tr('卷期','Issue'),journalYear(w),w.url]);
   if(w.venue_type==='conference' && w.citationYear!==w.date.slice(0,4))list.push([tr('会议','Conference'),w.citationYear,w.url]);
   return list.map(([lab,date,url])=>`<a href="${safeUrl(url)}" target="_blank" rel="noopener">${lab} <time>${esc(date.replaceAll('-','.'))}</time></a>`).join('<span>→</span>')
 }
 function card(c,i){
  const w=byid(c.id),idx=indexes.get(w);
  const fields=[w.reading_level==='abstract'?tr('摘要','Abstract'):'',w.status].filter(Boolean);
  const org=w.affiliations?.length?w.affiliations.join(' · '):w.inst;
  return `<article class="g-card" data-id="${esc(w.id)}">
   <div class="g-mast"><div><div class="g-journal">${esc(fields.join(' · '))}</div>
   <h4><button type="button" data-work="${idx}">${esc(w.name)}</button></h4></div>${pattern(i)}</div>
   ${org&&org!==w.name?`<div class="g-org">${esc(org)}</div>`:''}
   ${c.steps.length?`<div class="g-flow">${c.steps.map(s=>'<span>'+esc(s)+'</span>').join(icon('arrow'))}</div>`:''}
   <div class="g-copy"><strong>${esc(c.lead)}</strong>${esc(c.caveat)}</div>
   <div class="g-source"><div class="g-title">${external(w.url,workLabel(w))}</div>
   <div class="g-dates">${dates(w)}<button type="button" data-work="${idx}" aria-label="${esc(w.name+' · '+tr('查看证据','Open evidence'))}">${tr('证据','Evidence')}${icon('arrow')}</button></div></div>
  </article>`
 }
 function cabinet(k){
  const g=catalog[k],dir=DIRS[k],count=all(k).length,main=own(k).length;
  const focus=g.focus,year=DATA.editionYear;
  const journal=all(k).filter(w=>journalYear(w)===year);
  const nMain=journal.filter(w=>w.primary===k).length,cross=journal.length-nMain;
  const jumpText=cross?tr(year+' 年期刊 · 主方向 '+nMain+' + 交叉 '+cross,year+' journals · '+nMain+' primary + '+cross+' related'):tr(year+' 年期刊 · '+nMain+' 篇',year+' journals · '+nMain);
  const buttons=`${focus.length>1?`<button data-pair="${k}">${icon('compare')}${tr('对比详情','Compare')}</button>`:''}
    <button class="g-more" data-open="${k}" ${count?"":"disabled"}>${count===1?tr('查看文献','View paper'):tr('查看全部 '+count+' 项','Browse all '+count)} ${icon('arrow')}</button>`;
  const path=g.path.map(([id,role,note])=>{
   const w=byid(id),y=w.date.slice(0,4),j=journalYear(w);
   return `<li><button type="button" class="g-row" data-work="${indexes.get(w)}" title="${esc(workTip(w))}">
    <time>${esc(y)}${j&&y!==j?' → '+esc(j):''}</time><span class="g-workname">${esc(w.name)}</span><span class="g-role">${esc(role)}</span>
    <span class="g-blurb">${esc(note)}${w.venue_type==='preprint'?' '+tr('（预印本）','(preprint)'):''}</span>${icon('arrow')}</button></li>`
   }).join('');
  return `<div id="guide-${k}" class="g-page" style="--tint:${DC[k]}" aria-label="${esc(dir.name)}">
    <div class="g-heading"><h3>${esc(dir.name)}</h3><div class="g-links">${buttons}</div></div>
    <p class="g-lead">${esc(g.headline)}</p>
    <div class="g-cards" style="--n:${focus.length||1}">${focus.map(card).join('')}</div>
    ${path?`<div class="g-shelf"><div class="g-shelf-head"><h4>${tr('研究脉络','Reading path')}</h4><span>${documentDates?dateLabel():tr('首发年 → 期刊年','First public → journal year')}</span>
      ${journal.length?`<button class="g-jump" data-jumpyear="${k}">${jumpText} ${icon('arrow')}</button>`:''}</div>
      <ol class="g-path">${path}</ol></div>`:''}
    ${multi?`<div class="g-bottom"><span>${tr('共 '+count+' 项 · 主方向 '+main+' 项，交叉收录 '+(count-main)+' 项',count+' works · Primary '+main+' · Cross-listed '+(count-main))}</span><button data-primary="${k}">${tr('只看主方向','Primary only')} ${icon('arrow')}</button></div>`:''}
    ${dir.challenges?`<details class="g-note"><summary>${tr('如何判断这个方向的证据？','How to read the evidence')}</summary><p>${esc(dir.summary)} ${esc(dir.challenges)}</p></details>`:''}
   </div>`
 }
 function branch(k){
   const dir=DIRS[k],g=catalog[k],list=own(k),picks=list.filter(w=>marked(w,g)||w.featured);
   const other=list.filter(w=>!picks.includes(w));
   const cross=all(k).filter(w=>w.primary!==k).sort((a,b)=>a.date.localeCompare(b.date));
   const leaf=w=>{
    const tag=marked(w,g)?.[1]||'',j=journalYear(w),y=w.date.slice(0,4);
    return `<button class="g-leaf" ${w.primary===k?'data-leaf':'data-cross'}="${esc(w.id)}"  data-work="${indexes.get(w)}" title="${esc(workTip(w))}">
     <span>${esc(w.name)}</span> <small>${esc(y)}${j&&y!==j?' → '+esc(j):w.venue_type==='preprint'?tr(' 预印本',' preprint'):''}</small>${tag?`<em>${esc(tag)}</em>`:w.primary!==k?`<em>${esc(DIRS[w.primary].short)}</em>`:''}<span class="g-ext">${esc(workLabel(w))}${w.inst?`<small>${esc(w.inst)}</small>`:''}</span></button>`
   };
   return `<div class="g-branch" style="--tint:${DC[k]}"><div class="g-node"><button data-select="${k}">${esc(dir.name)} ${icon('arrow')}</button><span>${tr('主方向 '+list.length+' 项',list.length+' primary')}</span></div>
    <div class="g-leaves"><div>${picks.map(leaf).join('')}</div>${other.length?`<details><summary>${tr('其余 '+other.length+' 项',other.length+' more')}</summary><div>${other.map(leaf).join('')}</div></details>`:''}${cross.length?`<details><summary>${tr('交叉收录 '+cross.length+' 项',cross.length+' cross-listed')}</summary><div>${cross.map(leaf).join('')}</div></details>`:''}</div>
   </div>`;
 }
 let current=DATA.startDirection||DK[0];
 const tabs=DK.map(k=>`<button type="button" data-tab="${k}" aria-controls="guide-${k}" style="--tint:${DC[k]}"><i></i>${esc(catalog[k].tab||DIRS[k].short)}</button>`).join('');
 if(multi)$('g-modes').innerHTML=`<button data-mode="read">${icon('book')}${tr('导读','Guide')}</button><button data-mode="tree">${icon('network')}${tr('分类树','Tree')}</button>`;
 $('g-content').innerHTML=`<div id="g-read">${DK.length>1?`<div id="g-tabs" role="group" aria-label="${tr('选择方向','Select direction')}">${tabs}</div>`:''}<div id="g-panes">${DK.map(cabinet).join('')}</div></div>
 ${multi?`<div id="g-tree" hidden><label class="g-check"><input id="g-titles" type="checkbox"> ${tr('显示题名与机构','Show titles and affiliations')}</label><p>${documentDates?tr('按主方向收录 '+W.length+' 项材料，年份为记录年。','All '+W.length+' records by primary direction and record year.'):tr('按主方向收录 '+W.length+' 项工作。年份从首发指向期刊卷期，点击名称可查正式题名和证据。','All '+W.length+' works by primary direction. Years show first public → journal issue. Select a title to inspect the evidence.')}</p>${DK.map(branch).join('')}</div>`:''}`;
 function select(k,tree=false){
   if(!catalog[k])return;
   current=k;
   host.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tab===current));
   host.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===(tree?'tree':'read')));
   DK.forEach(key=>$('guide-'+key).classList.toggle('is-current',key===current));
   $('g-read').classList.toggle('is-tree',tree);
   if($('g-tree'))$('g-tree').hidden=!tree;
 }
 select(current);
 document.addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;
   const d=b.dataset;
   if(d.tab){select(d.tab);if(wDir && wDir!==d.tab)filterDir(d.tab)}
   if(d.findyear!==undefined)openShelf(null,false,d.findyear);
   if(d.mode)select(current,d.mode==='tree');
   if(d.select && catalog[d.select]){select(d.select);if(wDir && wDir!==d.select)filterDir(d.select);go('taxonomy')}
   if(d.pair){matrix(catalog[d.pair].focus.map(c=>byid(c.id)));$('compare').scrollTop=0}
   if(d.open)openShelf(d.open);
   if(d.primary)openShelf(d.primary,true);
   if(d.jumpyear)openShelf(d.jumpyear,false,'pub:'+DATA.editionYear);
 });
 document.addEventListener('atlasdirection',e=>{if(e.detail)select(e.detail)});
 if(location.hash==='#taxonomy')requestAnimationFrame(()=>$('taxonomy').scrollIntoView({behavior:'instant'}));
})();



function availability(w) {
 const a=w.availability;if(!a)return '';
 const names={public:tr('公开','Public'),partial:tr('部分公开','Partial'),
   restricted:tr('受限','Restricted'),unavailable:tr('未公开','Unavailable'),
   unknown:tr('待核实','Unverified'),na:tr('不适用','Not applicable')};
 return `<div class="res-info"><strong>${esc(names[a.status]||tr('待核实','Unverified'))}</strong> ${esc(a.note)} ${external(a.source,a.checked||tr("核查来源","Source"))}
  ${a.links.map(r=>`<div>${external(r.url,r.role)} ${esc(r.reason)}</div>`).join('')}</div>`
}
if(DATA.review){
 const rv=DATA.review, incomplete=rv.targets.filter(t=>t.status!=='included');
 const linked=W.filter(w=>w.availability.links.length);
 const unknown=W.filter(w=>!w.availability.status||w.availability.status==='unknown');
 const title=tr('逐篇资源核查','Resource review');
 const status=rv.issues?`<strong>${tr('未解决','Unresolved')} · ${rv.issues}</strong>`:'';
 $('resource-review').innerHTML=`<details class="res-ledger"><summary>${title}　${tr('有链接','Linked')} ${linked.length} / ${W.length}　${tr('待核实','Unverified')} ${unknown.length} ${status}</summary>
  <p>${tr('包括代码、数据、协议等。链接可访问性与独立复现分别判断。','Includes code, data and protocols. Availability alone does not establish reproducibility.')}</p>
  <div class="res-list">${W.map((w,i)=>`<div><button data-work="${i}">${esc(w.name)}</button>${availability(w)}</div>`).join('')}</div></details>`;
 if(rv.targets.length||rv.followup){
  const counts=rv.targets.length?`<strong>${tr('预设检索对象','Planned targets')} · ${rv.targets.length}</strong>
   <span>　${tr('待核实','Pending')} ${rv.targets.filter(t=>t.status==='pending').length}　${tr('排除','Excluded')} ${rv.targets.filter(t=>t.status==='excluded').length}</span>`:'';
  const reasons=incomplete.map(t=>`<p>${esc(t.name)} · ${t.status==='pending'?tr('待核实','Pending'):tr('排除','Excluded')} — ${esc(t.reason)}</p>`).join('');
  const list=reasons?`<details><summary>${counts}</summary>${reasons}</details>`:counts;
  $('scope-body').insertAdjacentHTML('beforeend',`<div class="res-summary">${list}
   ${rv.followup?`<p>${esc(rv.followup)}</p>`:''}</div>`)
 }
}

function resourceSearch(input, rows, counter) {
 const show=()=>{
  let n=0;
  const terms=normSearch(input.value).split(/\s+/).filter(Boolean);
  for(const row of rows.children){
   const index=normSearch(row.textContent+' '+(row.dataset.terms||''));
   row.hidden=!terms.every(term=>index.includes(term));
   if(!row.hidden)n++;
  }
  counter.textContent=n+' / '+rows.children.length;
 };
 input.addEventListener('input',show);
 show()
}
if(DATA.review){
 const items=new Map();
 for(const w of W){
  for(const link of w.availability.links){
   if(!link.repository)continue;
   const k=link.repository;
   if(!items.has(k))items.set(k,[]);
   items.get(k).push({link,w});
  }
 }
 if(items.size){
  const root=$('all-repositories');
  const label=tr('查找论文、仓库或用途','Search papers, repositories and roles');
  root.innerHTML=`<div class="res-ledger">
    <h3>${tr('论文关联仓库','Repositories linked to papers')} · ${items.size}</h3>
    <p>${tr('包括组件、数据和评测代码。同一仓库按核实后的名称合并，下方统计只涵盖取得元数据的项目。','Includes components, datasets and evaluation code. Statistics require available metadata.')}</p>
    <div class="res-controls"><input type="search" placeholder="${label}" aria-label="${label}"><output></output></div>
    <div class="res-list">${[...items].sort(([a],[b])=>a.localeCompare(b)).map(([repo,rows])=>{
     const terms=rows.map(({w})=>[w.title,w.doi,w.aliases,w.inst,w.affiliations].join(' ')).join(' ');
     const name=rows[0].link.url.split('/').slice(3,5).join('/').replace(/\.git$/,'');
     const heading=name.toLowerCase()===repo?name:repo;
     return `<div data-terms="${esc(terms)}"><div>${external('https://github.com/'+heading,heading)}
       <small>${rows.some(x=>x.link.listed)?tr('含统计','In statistics'):tr('仅关联','Link only')}</small></div>
       <div>${rows.map(({link,w})=>`<div class="repo-role"><button type="button" data-work="${indexes.get(w)}">${esc(w.name)}</button>
       ${external(link.url,link.role)}</div>`).join('')}</div></div>`
    }).join('')}</div></div>`;
  resourceSearch(root.querySelector('input'),root.querySelector('.res-list'),root.querySelector('output'))
 }
}
