// Keep the agreed scope visible. Never imply that a deeper pass already happened.
(function edition(){
 const profile=DATA.survey;
 if(!profile)return;
 const pick=pair=>esc(pair[en?1:0]);
 const name=pick(profile.name)+' · '+pick(profile.goal);
 document.querySelector('.kicker').insertAdjacentHTML('beforeend',`<span class="depth-tag">${name}</span>`);
 $('scope-body').insertAdjacentHTML('afterbegin',`<p><b>${name}</b>　${pick(profile.limits)}</p>`);
 const sources=Object.entries(profile.providers||{}).map(([key,n])=>esc(key)+' × '+n);
 if(sources.length)$('scope-body').insertAdjacentHTML('beforeend',
   `<p>${tr('检索来源与批次','Sources and batches')}　${sources.join(' · ')}</p>`);
 if(profile.depth!=='express')return;
 const featured=W.filter(w=>w.featured);
 const cited=[...new Set(entries.flatMap(c=>c.evidence.map(e=>workByID.get(e.work))))].filter(Boolean);
 const picks=(featured.length?featured:cited).slice(0,5);
 const routes=DK.map(k=>[k,W.filter(w=>w.primary===k).length]).filter(([,n])=>n);
 const section=!$('summary').classList.contains('hidden')?$('summary'):has.evidence?$('evidence'):$('taxonomy');
 const scope=()=>{$('scope-details').open=true;go('scope')};
 document.querySelector('.hero').classList.add('brief-cover');
 if(has.evidence && $('guide-jump')){
  $('guide-jump').innerHTML=tr('先看结论','Findings')+icon('arrow');
  $('guide-jump').onclick=()=>go('evidence');
 }
 const counts=[
  [DATA.analysis.flow?.screened,tr('已筛选','Screened'),'search',scope],
  [W.length,tr('已纳入','Included'),'book',()=>openShelf(null)],
  [routes.length,tr('研究方向','Directions'),'network',()=>go('taxonomy')],
  [DATA.analysis.claims?.length,tr('研究发现','Findings'),'checked',()=>go('evidence')]
 ].filter(([n])=>n>0);
 if(counts.length>=2){
  const stats=document.querySelector('.stats');
  stats.replaceChildren();
  for(const [n,label,key,show] of counts){
   const b=document.createElement('button');
   b.type='button';b.className='stat';b.onclick=show;
   b.innerHTML=icon(key)+`<b>${esc(n)}</b><span>${label}</span>`;
   stats.appendChild(b);
  }
 }
 const notice=DATA.analysis.flow?.incomplete||profile.previous_attempts?tr('检索尚有缺口','Retrieval gaps remain'):tr('定向检索','Targeted search');
 const abstractOnly=DATA.review?.reading?.abstract===W.length;
 const boundary=abstractOnly?tr('仅摘要','Abstracts only')+' · ':'';
 const subtitle=document.querySelector('.hero .sub');
 if(!subtitle.textContent.trim())subtitle.textContent=abstractOnly?
  tr('结论基于摘要，未核读全文。定向检索可能遗漏重要研究。','Based on abstracts only. Targeted searches may miss important studies.'):
  tr('限时定向检索，点开范围与方法可查看证据深度及遗漏风险。','Targeted search. See Scope and methods for evidence depth and gaps.');
 section.insertAdjacentHTML('beforeend',`<div class="shortlist"><div class="brief-label">${picks.length?tr('优先阅读','Start here'):tr('覆盖范围','Scope')}
 <button id="see-scope">${boundary}${notice}　↘</button></div>
 ${picks.map((w,i)=>`<button class="brief-pick" data-work="${byIndex.get(w.id)}"><span>0${i+1}</span>
 <b>${esc(w.name)}</b><small>${esc(w.date.slice(0,4))} ↗</small></button>`).join('')}
 ${routes.length>1?'<div class="brief-routes">'+routes.map(([key,n])=>
   `<button data-primary="${esc(key)}">${esc(DIRS[key].short)} · ${n} ↗</button>`).join('')+'</div>':''}</div>`);
 $('see-scope').onclick=scope;
 const folds=[];
 for(const [id,caption] of [['works',tr('文献检索与比较','Search and compare works')],['refs',tr('全部来源','All sources')]]){
  const block=$(id), fold=document.createElement('details');
  fold.className='library-fold';fold.innerHTML=`<summary>${caption} · ${id==='works'?W.length:DATA.refs.length}</summary>`;
  for(const child of [...block.children])if(child.tagName!=='H2')fold.appendChild(child);
  block.appendChild(fold);folds.push(fold);
  const reveal=()=>{if(location.hash==='#'+id)fold.open=true};
  reveal();window.addEventListener('hashchange',reveal);
  document.querySelector('#toc a[href="#'+id+'"]')?.addEventListener('click',()=>{fold.open=true});
 }
 let closed=[];
 window.addEventListener('beforeprint',()=>{closed=folds.filter(f=>!f.open);closed.forEach(f=>f.open=true)});
 window.addEventListener('afterprint',()=>{closed.forEach(f=>f.open=false)});
})();
