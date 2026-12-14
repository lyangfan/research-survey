// Each item has at most one editorial assignment. Profiles never supply a work's location.
const geoLabel=c=>c?NM(c):tr('未定位','Unassigned');
const geoEvidence=item=>{
 const loc=item.location;
 if(loc?.url)return external(loc.url,tr('归属依据','Location source'));
 return item.country?tr('未附归属依据','Source missing'):'';
};
const geoWorksByID=new Map(W.map(w=>[w.id,w]));
const geoParams=new URL(location.href).searchParams;
const teamLocation=t=>t.country&&t.region&&t.region!==NM(t.country)
 ? NM(t.country)+' · '+t.region:geoLabel(t.country);
let geoRegion=geoParams.get('region'), geoPool=[], teamPool=[];
const tally=(rows,key)=> {
 const hist=new Map();
 for(const item of rows)hist.set(item[key],(hist.get(item[key])||0)+1);
 return [...hist].sort(([a,n],[b,m])=>!a?1:!b?-1:m-n||a.localeCompare(b));
};
function chooseRegion(key){
 geoRegion=key;
 for(const b of $('tregion').children)b.setAttribute('aria-pressed',String(key===b.dataset.r));
 $('geo-all').setAttribute('aria-pressed',String(key===null));
 showStudies();
}
$('geo-query').placeholder=tr('搜索研究、单位或作者','Search works, institutions or authors');
$('geo-query').setAttribute('aria-label',$('geo-query').placeholder);
$('geo-query').oninput=showStudies;
$('geo-reset').textContent=tr('重置','Reset');
$('geo-reset').onclick=()=>{$('geo-query').value='';chooseRegion(null)};
$('geo-all').onclick=()=>$('geo-reset').click();
$('tregion').onclick=e=>{
 const b=e.target.closest('[data-r]');
 if(b){$('geo-query').value='';chooseRegion(b.dataset.r)}
};
$('geo-title').textContent=tr('按国家和地区筛选','Works by region');
$('geo-method').querySelector('summary').textContent=tr('地区如何归属？','How are locations assigned?');
$('geo-method').querySelector('p').textContent=[DATA.locationPolicy,
 tr('每项只计一次。署名单位按所列名称去重，可能包含同一机构的不同部门。未定位项单列。地区分布只反映收录样本，无法据此判断作者国籍、牵头贡献或全部合作关系。',
    'Each work counts once. Distinct institution names may include departments of the same organization. Unassigned works are listed separately. This sample cannot establish nationality, leadership or all collaborations.')
].filter(Boolean).join(' ');
function showStudies(){
 const q=$('geo-query').value.trim();
 const rows=geoPool.filter(w=>(geoRegion===null||w.country===geoRegion)&&(!q||matchWork(w,q)));
 const key=geoRegion===null?L.all_regions:geoLabel(geoRegion);
 const n=new Set(rows.map(w=>String(w.inst||'').trim()).filter(Boolean)).size;
 $('geo-match').textContent=key+' · '+rows.length+tr(' 项研究',' works')+
  (geoRegion&&n?' · '+n+tr(' 个署名单位',' affiliations'):'');
 $('geo-results').innerHTML=rows.map(w=>{
   const by=w.authors?.[0]||w.corporate_author||'',year=w.journalYear||w.date.slice(0,4);
   const meta=[by+(w.authors?.length>1?tr(' 等',' et al.'):''),DIRS[w.primary]?.short].filter(Boolean);
   return `<article class="geo-entry" data-study="${esc(w.id)}">
    <header><strong>${esc(w.inst||tr('单位未记录','Institution unrecorded'))}</strong><span>${esc(geoLabel(w.country))} · ${esc(year)}</span></header>
    <button type="button" data-work="${indexes.get(w)}" class="geo-name" title="${esc(workTip(w))}">${esc(w.name)} ↗</button>
    <div class="geo-read">${esc(w.contrib||(w.name!==workLabel(w)?workLabel(w):''))}</div>
    <footer><span>${esc(meta.join(' · '))}</span>${geoEvidence(w)}</footer></article>`;
 }).join('')||`<div class="geo-none">${tr('没有匹配的研究，请更换搜索词或重置。','No matching works. Change the query or reset.')}</div>`;
 $('geo-results').scrollTop=0;
 $('geo-scroll').textContent=rows.length?tr('点击研究名查看原文、署名单位和归属说明。','Select a work for details, affiliations and sources.'):'';
}

function teamCard(t){
 const links=(t.work_ids||[]).map(id=>geoWorksByID.get(id)).map(w=>
  `<button class="geo-name" data-work="${indexes.get(w)}">${esc(w.name)} ↗</button>`).join(' ');
 return `<article class="team"><h4>${external(t.url,t.name)||esc(t.name)}</h4>
  <div class="meta">${esc(teamLocation(t))} · ${esc(t.type)}</div>
  <div>${dtags(t.dirs)}</div>
  <div class="prog">${[1,2,3,4].map(i=>`<span class="${i<=t.progress?'on':''}"></span>`).join('')}</div>
  <div class="plab">${L.progress} ${'①②③④'[t.progress-1]} ${esc(DATA.levels[t.progress-1])}</div>
  ${t.works?`<div class="wk">${L.rep_works} · ${esc(t.works)}</div>`:''}
  <div class="ach">${esc(t.ach)}</div>${links?`<div>${links}</div>`:''}
  <small>${esc(t.location?.basis)} ${esc(t.location?.checked)} ${geoEvidence(t)}</small></article>`;
}
function profileFilters(){
 const host=$('linked-teams');
 host.hidden=!teamPool.length;
 host.querySelector('summary').textContent=L.teams_n+' · '+teamPool.length;
 host.querySelector('.geo-note').textContent=tr('团队按自身所在地独立筛选，案例数量不参与上方地区统计。',
   'Profile filters use team locations. Profiles are counted separately from works.');
 const picker=(id,items,key,all,label,change)=>{
  const el=$(id);
  el.innerHTML=[`<button class="chip on" aria-pressed="true">${esc(all)} (${items.length})</button>`,
   ...tally(items,key).map(([v,n])=>`<button class="chip" aria-pressed="false" data-value="${esc(v)}">${esc(label(v))} (${n})</button>`)].join('');
  el.onclick=e=>{
   const b=e.target.closest('button');if(!b)return;
   for(const x of el.children){x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',String(x===b))}
   change(b.hasAttribute('data-value')?items.filter(t=>t[key]===b.dataset.value):items);
  };
  change(items);
 };
 picker('team-regions',teamPool,'country',L.all_regions,geoLabel,rows=>{
  picker('ttype',rows,'type',L.all_types,x=>x,items=>{$('tgrid').innerHTML=items.map(teamCard).join('')});
 });
}
function renderGeography(reset=false){
 geoPool=W.filter(w=>inDir(w)&&(!wDir||!primaryOnly||w.primary===wDir)).sort((a,b)=>b.date.localeCompare(a.date));
 teamPool=T.filter(inDir).sort((a,b)=>b.progress-a.progress);
 const counts=tally(geoPool,'country');
 DATA.cntWork=Object.fromEntries(counts.filter(([code])=>code));
 DATA.cntTeam=Object.fromEntries(tally(teamPool,'country').filter(([code])=>code));
 const located=geoPool.filter(w=>w.country),n=Object.keys(DATA.cntWork).length;
 const unknown=geoPool.length-located.length,missing=located.filter(w=>!w.location?.url).length;
 const max=Math.max(1,...counts.map(pair=>pair[1]));
 $('geo-deck').textContent=tr(`${located.length} 项研究分布在 ${n} 个国家和地区，另有 ${unknown} 项未定位。`,
  `${located.length} works across ${n} countries and regions. ${unknown} unassigned.`)+
  (missing?tr(`其中 ${missing} 项有地区记录但未附归属依据。`,` ${missing} assignments lack sources.`):'');
 $('geo-all').textContent=tr('全部','All')+' ('+geoPool.length+')';
 $('tregion').classList.toggle('geo-wide',en||counts.some(([key])=>geoLabel(key).length>4));
 $('tregion').innerHTML=counts.map(([c,num])=>`<button type="button" data-r="${esc(c)}" aria-label="${esc(geoLabel(c))} (${num})">
   <span>${esc(geoLabel(c))}</span><span aria-hidden="true" class="geo-track"><i style="width:${num*100/max}%"></i></span><b>${num}</b></button>`).join('');
 $('geo-foot').textContent=tr('条形长度表示研究项数。切换地区会清空下方搜索词。','Bars count works. Selecting a region clears the local search.');
 $('geo-query').value='';
 chooseRegion(!reset&&counts.some(([code])=>code===geoRegion)?geoRegion:null);
 profileFilters();
}
document.querySelectorAll('.stat a[href="#teams"]').forEach(a=>a.onclick=()=>{
 if(wDir)filterDir(null);
 $('geo-reset').click();
});
renderGeography();
