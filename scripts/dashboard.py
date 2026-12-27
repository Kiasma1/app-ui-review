"""Offline review index. All screenshot bytes stay in the document."""
import json


def render(data, dest):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Keep user strings inert even when a note or file name contains </script>.
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    dest.write_text(_HTML.replace("__REVIEW__", payload), encoding="utf-8")


_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>界面评审</title>
<style>
:root{font:15px/1.55 "Segoe UI","Microsoft YaHei UI",sans-serif;color:#1b2539;background:#f6f7fb;--accent:#5743bb;--line:#dfe3ed;--dim:#57637b}
*{box-sizing:border-box}
body,p,h1,h2,h3{margin:0}
body{border-top:4px solid var(--accent)}
main{max-width:1480px;margin:auto;padding:0 clamp(16px,3.2vw,54px) 40px}
button,select,input,a{font:inherit;color:inherit;min-height:36px;border-radius:8px}
button,select,a{cursor:pointer}
button,input,select{border:1px solid var(--line);background:white;padding:5px 10px}
button:hover,select:hover{border-color:var(--accent);color:var(--accent)}
button:disabled{cursor:default;color:#989eae;border-color:var(--line)}
:focus-visible{outline:3px solid #8072ec;outline-offset:2px}
[hidden]{display:none!important}
.row,header,nav,.framehead,.meta,.bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.framehead,.bar{justify-content:space-between}
header{padding:18px 0 15px}
.logo{font-weight:700;letter-spacing:.04em}
.mark{display:grid;place-items:center;width:30px;height:30px;border-radius:9px;background:var(--accent);color:white}
a{display:inline-flex;align-items:center;text-decoration:none;font-weight:600;background:var(--accent);color:white;padding:8px 15px;gap:10px}
a:hover{background:#423193}
small,.muted,.meta,.counter{color:var(--dim);font-size:13px}
h1{font-size:clamp(23px,2.1vw,32px);line-height:1.3;letter-spacing:-.02em}
h2{font-size:19px;line-height:1.4}
h1,h2,p,.name,.meta,small,.finding,h3,summary,#bigtitle{overflow-wrap:anywhere;min-width:0}
#summary{color:#4e5971;max-width:88ch;margin-top:7px;white-space:pre-wrap}
.stats{font-variant-numeric:tabular-nums;display:flex;gap:12px 20px;flex-wrap:wrap}
.stats span{font-size:13px;color:var(--dim)}
.stats b{display:block;font-size:24px;color:#212b41;line-height:1.3}
.lead{align-items:flex-start;gap:23px}
.lead>div:first-child{flex:1 1 56%;min-width:0}
.tabs{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.tabs button{background:transparent;border:1px solid transparent;color:var(--dim);padding:6px 10px}
.tabs button:hover{background:#eeeef9}
.tabs button[aria-pressed=true]{background:#ebe8ff;color:#4833ac;font-weight:600}
.work{display:grid;grid-template-columns:minmax(256px,22%) minmax(0,1fr);gap:18px;align-items:start;margin-top:18px}
.card{background:white;border-radius:15px;border:1px solid var(--line);box-shadow:0 3px 12px #26345b04;min-width:0}
.tools{padding:13px;display:grid;gap:10px;border-bottom:1px solid var(--line);font-size:14px}
.tools>*{width:100%;min-width:0}
.tools .tabs{display:grid;grid-template-columns:repeat(3,1fr);gap:3px}
.tools button{padding:6px 0}
nav{display:block;overflow-y:auto;max-height:clamp(270px,60vh,800px);padding:8px;scrollbar-width:thin}
nav button{width:100%;display:flex;align-items:center;gap:10px;text-align:left;border:1px solid transparent;padding:10px 8px}
nav button[aria-current=true]{border-color:#d9d3ff;background:#f4f2ff;color:#4936ad}
nav button:hover{background:#f8f7ff}
.name{flex:1;font-size:14px;font-weight:600}
.name small{display:block;margin-top:3px;font-weight:400;font-size:12px}
.num,.counter{font-variant-numeric:tabular-nums}
.num{font-size:12px;color:#6b7590}
.badge{font-size:12px;font-weight:600;border-radius:6px;padding:3px 7px;display:inline-block;background:#eef1f7;color:#525c70;flex:none}
.major,.fail{color:#aa264a;background:#ffebf0}
.flaky,.pending,.wrong,.minor,.blocked{color:#8b470b;background:#fff0db}
.info{color:#3a49a3;background:#e9edff}
.pass,.verified{color:#14694e;background:#dcf5ed}
.framehead{padding:14px 18px}
.framehead>div:first-child{min-width:0;flex:1 1 200px}
.meta{margin-top:5px;gap:6px}
.meta span+span:before{content:'·';margin-right:6px}
.bar button{font-size:14px}
.stage{min-height:230px;height:clamp(310px,46vh,610px);display:grid;place-items:center;overflow:hidden;background-color:#f0f2f8;background-image:radial-gradient(#d6dae8 .85px, transparent .85px);background-size:14px 14px;border-block:1px solid var(--line);padding:18px}
.shot{position:relative;line-height:0;box-shadow:0 6px 22px #17294a1c,0 0 0 1px #222c421a;background:white}
.shot img{display:block;width:100%;height:100%;cursor:zoom-in}
.pin{position:absolute;transform:translate(-50%,calc(-100% - 9px));border:2px solid white;color:white;background:var(--accent);border-radius:50%;min-height:0;width:27px;height:27px;line-height:1;box-shadow:0 2px 5px #171f4433;padding:0;font-weight:bold;font-size:13px}
.pin:after{content:"";position:absolute;left:calc(50% - 1px);top:100%;height:11px;width:2px;background:inherit;box-shadow:0 0 0 1px white}
.pin.below{transform:translate(-50%,9px)}
.pin.below:after{top:auto;bottom:100%}
.pin.major{background:#bf2856}.pin.minor{background:#ac550e}.pin.verified{background:#157c5b}
.pin:hover{color:white;border-color:#27203b;z-index:2}
#caption{padding:10px 18px;border-bottom:1px solid var(--line);font-size:13px}
#notes{padding:0 18px}
.finding,.check{padding:14px 0}
.finding+.finding,.check+.check{border-top:1px solid var(--line)}
.finding p,.check p{margin-top:6px;white-space:pre-wrap;line-height:1.65}
details{margin-top:16px;padding:0 18px}
summary{cursor:pointer;padding:12px 0;font-weight:600}
.check p{font-size:14px;color:var(--dim)}
.check,.finding{overflow-wrap:anywhere}
.audit{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px;align-items:start}
.audit details{margin-top:12px}
.audit summary{font-weight:600}
.audit .check:first-of-type{border-top:1px solid var(--line)}
.audit .check:last-child{padding-bottom:18px}
#quality[open] summary{color:#8b470b}
dialog{width:100vw;max-width:100vw;height:100dvh;max-height:100dvh;border:0;margin:0;padding:0;background:#202539;color:white}
dialog[open]{display:flex;flex-direction:column}
dialog .bar{padding:10px 16px}
dialog button{color:#242e44}
#viewport{overflow:auto;display:flex;flex:1;min-height:0;background:#111623}
#large{margin:auto;max-width:100%;max-height:100%;object-fit:contain;cursor:zoom-in;flex:none}
#large.full{max-width:none;max-height:none;cursor:zoom-out}
body:has(dialog[open]){overflow:hidden}
@media(max-width:800px){
.work{grid-template-columns:1fr;gap:12px}
nav{max-height:148px}
header{padding:13px 0}
.lead{display:block}
.stats{margin-top:12px;gap:20px}
.stats b{font-size:20px}
.tools{grid-template-columns:1fr 1fr;padding:9px}
.tools .tabs{grid-column:1/-1}
.stage{height:clamp(230px,45vh,480px);padding:12px}
.framehead{padding:12px}
#caption,#notes{padding-inline:12px}
}
@media(max-width:480px){.brandnote{display:none}.stats{gap:14px}.stats span{font-size:12px}.framehead>div:first-child{flex-basis:100%}a{font-size:14px;padding:7px 11px}.tools input{font-size:16px}}
</style>
</head>
<body>
<main>
<header><div class="row logo"><span class="mark"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="16" height="16" rx="4"/><path d="M7 2v16M7 8h11"/></svg></span>界面评审 <small class="brandnote">本地报告</small></div><a href="canvas.html">打开批注画布 <span aria-hidden="true">↗</span></a></header>
<div class="bar lead"><div><h1 id="title"></h1><p id="summary"></p></div><div class="stats" id="stats"></div></div>
<details id="recheck" class="card" hidden></details>
<div class="audit">
<details id="quality" class="card"></details>
<details id="checks" class="card"></details>
<details id="gaps" class="card"></details>
</div>
<div class="work">
<aside class="card">
<div class="tools"><div class="tabs" id="filters"><button data-key="focus">有发现</button><button data-key="all">全部</button><button data-key="todo">未审</button></div>
<select id="group" aria-label="业务分组"><option value="">全部分组</option></select><input type="search" id="query" placeholder="搜索画面或问题" aria-label="搜索画面或问题"></div>
<nav id="list" aria-label="评审画面"></nav>
</aside>
<section class="card" id="panel">
<div class="framehead"><div><h2 id="name"></h2><div id="meta" class="meta"></div></div>
<div class="row"><button id="prev" aria-label="上一幅">←</button><span class="counter" id="count"></span><button id="next" aria-label="下一幅">→</button><button id="zoom">查看原图</button></div></div>
<div class="stage" id="stage"><div class="shot" id="shot"><img id="preview" alt=""></div></div>
<div class="bar" id="caption"><span id="source" class="muted"></span><div class="row"><button id="pins" aria-pressed="true">隐藏标记</button><button id="swap">查看旧版</button></div></div>
<div id="notes" aria-live="polite"></div>
</section></div>

</main>
<dialog id="viewer" aria-labelledby="bigtitle">
<div class="bar"><strong id="bigtitle"></strong><div class="row"><button id="compare">切换版本</button><button id="actual">原始像素</button><button id="close">关闭</button></div></div>
<div id="viewport"><img id="large" alt=""></div>
</dialog>
<script type="application/json" id="data">__REVIEW__</script>
<script>
'use strict';
const $=id=>document.getElementById(id);
const {title,summary,recheck,foregroundNotes,frames=[],issues=[],alerts=[],duplicates=[],gaps=[],checks=[]}=JSON.parse($('data').textContent);
$('data').remove();
function add(parent,tag,text='',cls=''){
 const e=document.createElement(tag);e.textContent=text;e.className=cls;parent.append(e);return e;
}
const names={adopt:'采纳方案',reject:'弃用方案',keep:'保留方案',major:'主要问题',minor:'次要问题',info:'观察',open:'待处理',accepted:'已采纳',ready:'待复核',verified:'已复核',deferred:'暂缓',pass:'通过',fail:'未通过',blocked:'受阻',untested:'未测',
 pending:'待核',flaky:'不稳定',expected:'预期相同',wrong:'误采',stale:'证据已变化',ai:'评审批注',human:'人工批注',manual:'手工记录'};
const labels=key=>names[key]||key;
function frameTitle(f){
 const title=f.title||f.id;
 return f.web?[title,f.state,f.width+' × '+f.height].filter(Boolean).join(' · '):title;
}
const byId=new Map(frames.map(f=>[f.id,f])),notes=new Map(frames.map(f=>[f.id,[]]));
for(const item of issues)notes.get(item.frame)?.push(item);
const flagged=frames.filter(f=>notes.get(f.id).length);
let filter=flagged.length?'focus':'all',result=[],index=0,frame,other,pins=true;
document.title=$('title').textContent=title||'界面评审';
$('summary').textContent=summary||'';
for(const [label,n] of [['画面',frames.length],['已审',frames.filter(f=>f.reviewed).length],['视觉发现',issues.length],
 ['采集告警',alerts.length],['重复对',duplicates.length],['行为检查',checks.length],['未覆盖',gaps.length]]){
 const box=add($('stats'),'span');add(box,'b',n);box.append(label);
}
for(const f of new Set(frames.map(f=>f.group).filter(Boolean)))add($('group'),'option',f).value=f;
function entry(area,title,status){
 const box=add(area,'div','','check'),head=add(box,'div','','row');
 if(status)add(head,'span',labels(status),'badge '+status);
 add(head,'strong',title);
 return box;
}
if(recheck){
 const log=$('recheck');
 log.hidden=false;log.open=true;
 add(log,'summary','反馈复验 · '+recheck.rows.length+' 项');
 add(log,'p','原修订 '+recheck.sourceRevision.slice(0,12)+' → 新修订 '+recheck.revision.slice(0,12));
 for(const row of recheck.rows){
  const box=entry(log,row.frame+' · '+row.id,row.reason?'pending':row.stage);
  add(box,'small',['工作画布 '+labels(row.online||'未登记'),row.offline?'离线副本 '+labels(row.offline):'',
                   row.stage?'当前 '+labels(row.stage):''].filter(Boolean).join(' · '));
  if(row.after)add(box,'p','复验画框 · '+row.after);
  if(row.comment)add(box,'p',row.comment);
  if(row.reason)add(box,'p',row.reason,'blocked');
 }
}
const quality=$('quality');
add(quality,'summary','采集质量 · '+alerts.length+' 条告警，'+duplicates.length+' 对重复');
quality.open=alerts.length>0||duplicates.some(d=>d.status!=='expected');
if(!alerts.length&&!duplicates.length)add(quality,'p','未触发自动告警，仍需核对实际目标。','check');
for(const a of alerts){
 const box=entry(quality,a.frame+' · '+a.id);
 add(box,'p',a.text);
 const links=issues.filter(i=>i.frame===a.frame&&i.alertId===a.id);
 if(links.length)add(box,'small','已关联视觉发现 '+links.map(i=>i.id).join('、'));
}
for(const d of duplicates){
 const box=entry(quality,d.pair.join(' → '),d.status);
 add(box,'p',d.reason||'核对后一个场景是否拍到预期状态。');
}
add($('checks'),'summary','行为检查 · '+checks.length+' 项');
$('checks').open=checks.some(c=>c.status!=='pass');
if(!checks.length)add($('checks'),'p','没有操作记录。截图不能证明交互通过。','check');
if(foregroundNotes){
 const n=foregroundNotes;
 add($('checks'),'p','前台笔记 · 用户反馈 '+n.user+' · AI 观察 '+n.ai+' · 独立复测 '+n.retest+' · 人工签认 '+n.confirmed+'。仅统计笔记，不改变验收状态。','check');
}
for(const c of checks){
 const box=entry($('checks'),[c.caseId,c.title].filter(Boolean).join(' · '),c.status);
 const origin=c.source==='foreground-qa/review-v1'?'前台 QA':
              c.source==='background-qa/regression-v1'?(c.manual?'QA 人工实测':'QA 自动回归'):labels(c.source);
 add(box,'small',[origin,c.reportedStatus?'原报'+labels(c.reportedStatus):'',c.frameId].filter(Boolean).join(' · '));
 if(c.project||c.runId||c.build)add(box,'p',[c.project,c.runId,c.build].filter(Boolean).join(' · '));
 if(c.proofGap)add(box,'p','证据待核 · '+c.proofGap,'blocked');
 if(c.expected)add(box,'p','预期 · '+c.expected);
 if(c.actual)add(box,'p','观察 · '+c.actual);
 if(c.detail)add(box,'p',c.detail);
 for(const a of c.attempts||[]){
  add(box,'p',['第 '+(a.attemptIndex+1)+' 次',labels(a.status),a.reason].filter(Boolean).join(' · '));
  if(a.actual&&a.actual!==a.reason)add(box,'p','观察 · '+a.actual);
  if(a.evidenceId)add(box,'small','证据 '+a.evidenceId+' · SHA-256 '+a.sha256);
 }
 if(c.evidenceId)add(box,'p','证据 · '+c.evidenceId);
 if(c.sha256)add(box,'small','SHA-256 · '+c.sha256);
}
add($('gaps'),'summary','覆盖缺口 · '+gaps.length+' 项');
$('gaps').open=gaps.length>0;
if(!gaps.length)add($('gaps'),'p','暂无登记的缺口。已审帧数只表示看过原图。','check');
for(const item of gaps){
 const box=entry($('gaps'),[item.id,item.title].filter(Boolean).join(' · '));
 add(box,'p',item.reason);
}
function apply(){
 const group=$('group').value,q=$('query').value.trim().toLowerCase();
 result=frames.filter(f=>{
  if(group&&group!==f.group)return false;
  const tags=notes.get(f.id);
  if(filter==='focus'&&!tags.length||filter==='todo'&&f.reviewed)return false;
  return [f.id,frameTitle(f),f.group,f.platform,f.device,f.version,f.mode,f.state,...tags.flatMap(t=>[t.id,t.text])].join(' ').toLowerCase().includes(q);
 });
 for(const el of $('filters').children)el.setAttribute('aria-pressed',el.dataset.key===filter);
 const list=$('list');list.replaceChildren();
 result.forEach((f,i)=>{
  const btn=add(list,'button'),tags=notes.get(f.id);
  add(btn,'span',String(i+1).padStart(2,'0'),'num');
  const name=add(btn,'span',frameTitle(f),'name');
  add(name,'small',[f.group,f.web?'':f.width+' × '+f.height].filter(Boolean).join(' · '));
  if(tags.length)add(btn,'span',tags.length,tags.every(t=>t.stage==='verified')?'badge verified':'badge '+tags[0].severity);
  else if(!f.reviewed)add(btn,'span','未审','badge');
  btn.onclick=()=>select(i);
 });
 $('panel').hidden=!result.length;
 if(result.length)select(0);
 else add(list,'p',frames.length?'当前条件下没有画面。':'暂无画面。','muted');
}
function select(i){
 if(!result[i])return;
 index=i;
 const list=$('list'),btn=list.children[i];
 for(const b of list.children)b.setAttribute('aria-current',b===btn);
 const top=btn.getBoundingClientRect().top-list.getBoundingClientRect().top;
 if(top<0||top+btn.offsetHeight>list.clientHeight)list.scrollTop+=top-8;
 $('prev').disabled=i===0;$('next').disabled=i===result.length-1;
 $('count').textContent=(i+1)+' / '+result.length;
 frame=result[i];other=byId.get(frame.parent)||frames.find(f=>f.parent===frame.id);
 show();
}
function fit(){
 if(!frame||$('panel').hidden)return;
 const area=$('stage'),s=getComputedStyle(area);
 const k=Math.min(1,(area.clientWidth-2*parseFloat(s.paddingLeft))/frame.width,(area.clientHeight-2*parseFloat(s.paddingTop))/frame.height);
 $('shot').style.width=frame.width*k+'px';$('shot').style.height=frame.height*k+'px';
}
function show(){
 const f=frame,tags=notes.get(f.id);
 $('name').textContent=frameTitle(f);
 $('meta').replaceChildren();
 for(const text of [f.platform,f.version,f.build?.slice(0,12),f.device,f.web?'':f.width+' × '+f.height,f.scale?f.scale+'×':''].filter(Boolean))add($('meta'),'span',text);
 $('source').textContent=[f.group,f.caseId,f.mode,f.reviewed?'已审阅':'未审阅'].filter(Boolean).join(' · ');
 const pair=f.requestedParent||(other&&f.parent===other.id)?f:other;
 if(pair){
  const reason=pair.comparisonGap??'旧记录缺少配对核验';
  add($('meta'),'span',reason?'仅供参考 · '+reason:'配对条件一致 · 仍需复验');
 }
 $('preview').src=f.image;$('preview').alt=frameTitle(f);
 for(const id of ['swap','compare']){
  $(id).hidden=!other;$(id).textContent=f.parent===other?.id?'查看旧版':'查看新版';
 }
 $('pins').hidden=!tags.length;$('pins').textContent=pins?'隐藏标记':'显示标记';$('pins').setAttribute('aria-pressed',pins);
 $('notes').replaceChildren();
 if(!tags.length)add($('notes'),'p',f.reviewed?'本帧没有视觉发现。请另核对采集质量和行为检查。':'本帧尚未审阅。','finding muted');
 $('shot').querySelectorAll('.pin').forEach(p=>p.remove());
 tags.forEach((t,i)=>{
  const level=t.stage==='verified'?'verified':t.severity;
  const box=add($('notes'),'article','','finding'),head=add(box,'div','','row');
  add(head,'span',(i+1)+' · '+labels(t.severity),'badge '+level);
  add(head,'strong',t.id);add(head,'small',[labels(t.source),labels(t.stage||'open'),t.alertId].filter(Boolean).join(' · '));
  add(box,'p',t.text);
  if(pins){
   const mark=add($('shot'),'button',i+1,'pin '+level);
   mark.style.left=100*t.x+'%';mark.style.top=100*t.y+'%';
   mark.classList.toggle('below',t.y<.18);
   mark.title=t.text;mark.setAttribute('aria-label','查看批注 '+t.id);
   mark.onclick=()=>{box.tabIndex=-1;box.focus();box.scrollIntoView({block:'nearest'});};
  }
 });
 fit();
 if($('viewer').open)loadLarge();
}
function loadLarge(){
 $('large').src=frame.image;$('large').alt=frameTitle(frame);
 $('bigtitle').textContent=[frameTitle(frame),frame.version].filter(Boolean).join(' · ');
}
$('zoom').onclick=$('preview').onclick=()=>{
 $('large').classList.remove('full');$('actual').textContent='原始像素';loadLarge();$('viewer').showModal();
};
$('actual').onclick=$('large').onclick=()=>{
 $('actual').textContent=$('large').classList.toggle('full')?'适应窗口':'原始像素';
};
$('swap').onclick=$('compare').onclick=()=>{[frame,other]=[other,frame];show();};
$('pins').onclick=()=>{pins=!pins;show();};
$('close').onclick=()=>$('viewer').close();
$('prev').onclick=()=>select(index-1);$('next').onclick=()=>select(index+1);
$('group').onchange=$('query').oninput=apply;
for(const b of $('filters').children)b.onclick=()=>{filter=b.dataset.key;apply();};
document.addEventListener('keydown',e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input,select')||!result.length)return;
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();select(index+(e.key==='ArrowRight'?1:-1));}
});
window.addEventListener('resize',fit);
apply();
</script>
</body>
</html>
"""
