// One direction for the table: initialized by the reading guide or set locally.
// Charts and the paper-to-repository index above describe the entire collection.
const query=$('repo-query'), order=$('repo-order'), reset=$('repo-reset');
const summary=$('repo-result'), table=$('rt'), wrap=table.closest('.tbl-wrap');
const sortKeys=[...table.querySelectorAll('th[data-k]')];
const categories=['',...new Set(R.map(r=>r.cat))];
const filters=categories.map(cat=>{
 const b=document.createElement('button');
 b.type='button';b.className='chip';b.dataset.c=cat;
 b.onclick=()=>{category=cat;renderR()};
 $('rcats').appendChild(b);
 return b;
});
let category='';
const linkedPapers=new Map();
for(const w of W){
 for(const link of w.availability?.links||[]){
  if(!link.repository)continue;
  if(!linkedPapers.has(link.repository))linkedPapers.set(link.repository,[]);
  linkedPapers.get(link.repository).push(w.name,w.title,w.inst,w.affiliations,w.aliases,w.doi,link.role);
 }
}
const searchText=R.map(r=>normSearch([r.repo,r.cat,r.what,r.license,linkedPapers.get(r.repo.toLowerCase()),
 ...dl(r.dirs).map(d=>DIRS[d]?.name)].join(' ')));
query.placeholder=tr('搜索仓库、论文、机构或许可','Search repositories, papers, affiliations or licenses');
query.setAttribute('aria-label',query.placeholder);
query.oninput=()=>renderR();
reset.textContent=tr('清除仓库筛选','Reset repository filters');
reset.onclick=()=>{rDir=null;query.value='';renderR(true);query.focus({preventScroll:true})};
order.setAttribute('aria-label',tr('仓库排序','Sort repositories'));
for(const th of sortKeys){
 const key=th.dataset.k;
 const first=['repo','days'].includes(key)?'asc':'desc';
 const other=first==='asc'?'desc':'asc';
 for(const dir of [first,other]){
  order.add(new Option(th.textContent+(dir==='asc'?' ↑':' ↓'),key+'-'+dir));
 }
 th.onclick=()=>{order.value=key+'-'+(order.value===key+'-'+first?other:first);renderR()};
}
order.value='stars-desc';
order.onchange=()=>renderR();
function repoRow(r,i){
 const info=[[L.th_rel,r.rel],[L.th_lic,r.license],[L.det_arch,r.arch],[L.det_run,r.run],[L.det_deps,r.deps],[L.det_lim,r.lim]];
 const detail=info.map(([label,val])=>`<dt>${esc(label)}</dt><dd>${esc(val)||'—'}</dd>`).join('');
 const metric=(key,val)=>`<td data-label="${esc(key)}">${esc(val)}</td>`;
 return `<tr class="repo-row">
  <td><a class="nm" href="https://github.com/${esc(r.repo)}" target="_blank" rel="noopener">${esc(r.repo)}</a>
   ${r.fetch_status?`<span class="tag pre">${tr('旧快照','Stale')} ${esc(r.fetched_at)}</span>`:''}${r.archived?' <span class="tag">archived</span>':''}
   <div class="repo-desc">${esc(r.what)}</div>
   <button type="button" aria-expanded="false" aria-controls="rd${i}">${tr('详情','Details')}</button>
  </td>
  <td>${esc(r.cat)}<div>${dtags(r.dirs)}</div></td>
  ${metric(L.th_stars,r.stars.toLocaleString())}${metric(L.th_forks,r.forks.toLocaleString())}
  ${metric(L.th_last,r.last)}
  <td><span class="act a${r.stable?5:r.actIdx+1}">${esc(r.actLabel||r.act)}</span></td>
  ${metric(L.th_lic,r.license)}
 </tr><tr class="det" id="rd${i}"><td colspan="7"><dl>${detail}</dl></td></tr>`
}
table.tBodies[0].onclick=e=>{
 const row=e.target.closest('.repo-row');
 if(!row||e.target.closest('a'))return;
 const btn=row.querySelector('button');
 const open=row.nextElementSibling.classList.toggle('open');
 btn.setAttribute('aria-expanded',String(open));
};
renderR=function(directionChanged=false){
 if(directionChanged)category='';
 const terms=normSearch(query.value).split(/\s+/).filter(Boolean);
 const base=R.filter((r,i)=>(!rDir||dl(r.dirs).includes(rDir))&&terms.every(t=>searchText[i].includes(t)));
 const counts=new Map();
 for(const r of base)counts.set(r.cat,(counts.get(r.cat)||0)+1);
 if(category&&!counts.has(category))category='';
 filters.forEach((b,i)=>{
  const cat=categories[i], n=cat?counts.get(cat)||0:base.length;
  b.hidden=!!cat&&!n;
  b.textContent=`${cat||L.all_cats} (${n})`;
  b.classList.toggle('on',cat===category);
  b.setAttribute('aria-pressed',String(cat===category));
 });
 for(const el of document.querySelectorAll('#oss-dirs .odc.clk')){
  const active=(el.dataset.k||null)===rDir;
  el.classList.toggle('on',active);
  el.setAttribute('aria-pressed',String(active));
 }
 const rows=category?base.filter(r=>r.cat===category):base;
 const [key,dir]=order.value.split('-'),sign=dir==='asc'?1:-1;
 for(const th of sortKeys)th.setAttribute('aria-sort',th.dataset.k===key?(sign===1?'ascending':'descending'):'none');
 rows.sort((a,b)=>sign*(typeof a[key]==='number'?a[key]-b[key]:String(a[key]).localeCompare(String(b[key]))));
 const label=rDir?DIRS[rDir].short:L.all_dirs;
 summary.textContent=[RDIRS?label:'',category,tr(`显示 ${rows.length} / ${R.length} 个仓库`,`Showing ${rows.length} of ${R.length} repositories`)].filter(Boolean).join(' · ');
 reset.disabled=!rDir&&!category&&!query.value;
 $('repo-empty').hidden=!!rows.length;
 $('repo-empty').textContent=terms.length?tr('没有匹配的仓库。请换个关键词或清除筛选。','No matches. Try another term or reset filters.'):
  tr('该方向暂无仓库统计。可查看上方论文关联资源，或清除仓库筛选。','No repository statistics for this direction. Check linked resources or reset filters.');
 wrap.hidden=!rows.length;
 table.tBodies[0].innerHTML=rows.map(repoRow).join('');
 wrap.scrollTop=wrap.scrollLeft=0;
};
renderR();
