/* Actual-font live preview and durable, version-bound batch feedback. No render commands run here. */
let M, state, revision=0, mode='encoded', dirty=false, switchId=0;
const $=id=>document.getElementById(id), video=$('video'), canvas=$('overlay'), ctx=canvas.getContext('2d');
const text=(node,value)=>{node.textContent=value;return node};
const el=(tag,cls)=>{const n=document.createElement(tag);if(cls)n.className=cls;return n};
const tm=n=>`${String(Math.floor(n/60)).padStart(2,'0')}:${(n%60).toFixed(2).padStart(5,'0')}`;
const key=()=>`pilot-feedback:${M.reviewId}`;
function setStatus(s,bad=false){$('status').textContent=s;$('status').style.color=bad?'#a33f38':'#48695a'}
function request(){return {reviewId:M.reviewId,outputSha256:M.outputSha256,expectedRevision:revision,...structuredClone(state)}}
function changed(){dirty=true;localStorage.setItem(key(),JSON.stringify({revision,state,at:Date.now()}));summarize();setStatus('有未保存修改；本浏览器已保留草稿。')}
async function setMode(next){
 if(mode===next)return;const token=++switchId,t=video.currentTime,paused=video.paused;mode=next;
 $('live').classList.toggle('selected',next==='live');$('encoded').classList.toggle('selected',next==='encoded');canvas.style.display=next==='live'?'block':'none';
 $('modeNote').textContent=next==='live'?'实时字体预览：加粗、阴影、描边和字距均可调整；原生字效与精确排版需重渲染。':'当前视频是已编码样片；调整值尚未写入这个视频。';
 video.src=next==='live'?M.cleanVideoUrl:M.videoUrl;
 await new Promise(resolve=>video.addEventListener('loadedmetadata',resolve,{once:true}));if(token!==switchId)return;video.currentTime=Math.min(t,M.durationSeconds-.03);if(!paused)await video.play().catch(()=>{});
}
function segmentAt(t){return state.segments.filter(s=>s.start<=t&&t<s.end).at(-1)}
function draw(){
 if(M){
  $('clock').textContent=`${tm(video.currentTime)} / ${tm(M.durationSeconds)}`;
  const tracks=M.tracks.filter(t=>t.start<=video.currentTime&&video.currentTime<t.end);$('activeText').textContent=tracks.map(t=>t.text).join(' · ');
  if(mode==='live'){
   ctx.clearRect(0,0,canvas.width,canvas.height);const segment=segmentAt(video.currentTime),local=segment?.fontSizes||{}, warnings=[];
   for(const track of tracks){
    const role=M.roles[track.role],size=local[track.role]||state.fontSizes[track.role],style={...state.fontStyles[track.role],...segment?.fontStyles?.[track.role]};ctx.save();ctx.font=`${style.italic?'italic ':''}${style.bold?'700':'400'} ${size}px R_${track.role}`;ctx.textAlign='center';ctx.textBaseline='alphabetic';
    if('letterSpacing'in ctx)ctx.letterSpacing=`${style.letterSpacing}px`;else if(style.letterSpacing)warnings.push('此浏览器不支持字距预览，参数仍可保存');
    const box=ctx.measureText(track.text),ascent=box.actualBoundingBoxAscent||size*.8;ctx.fillStyle=role.color;
    const extra=style.outlineWidth+(style.shadowEnabled?style.shadowBlur+Math.max(Math.abs(style.shadowX),Math.abs(style.shadowY)):0);
    if(box.width+extra*2>M.width*.9||(track.role==='mainCaption'&&track.y+ascent+(box.actualBoundingBoxDescent||0)+extra>M.height*.761))warnings.push(role.label+'可能超出读区，重渲染时需调整换行/排版');
    ctx.shadowColor=style.shadowEnabled?style.shadowColor+Math.round(style.shadowOpacity*255).toString(16).padStart(2,'0'):'transparent';ctx.shadowBlur=style.shadowBlur;ctx.shadowOffsetX=style.shadowX;ctx.shadowOffsetY=style.shadowY;
    if(style.outlineWidth>0){ctx.strokeStyle=style.outlineColor;ctx.lineWidth=style.outlineWidth*2;ctx.lineJoin='round';ctx.strokeText(track.text,track.x,track.y+ascent);ctx.shadowColor='transparent'}
    ctx.fillText(track.text,track.x,track.y+ascent);ctx.restore();
   }
   if(warnings.length)$('activeText').textContent+=' · '+[...new Set(warnings)].join('；');
  }
 }
 requestAnimationFrame(draw);
}
function fonts(){
 const host=$('fontControls');host.replaceChildren();
 for(const [id,role]of Object.entries(M.roles)){
  const row=el('div','fontRow'),h=el('div','fontHeading'),name=el('div'),sw=el('i','swatch');sw.style.background=role.color;name.append(sw,text(el('b'),role.label));h.append(name,text(el('small'),role.family));
  const inputs=el('div','fontInputs'),range=el('input'),number=el('input'),unit=text(el('small'),'px');range.type='range';range.min=12;range.max=100;range.step=1;range.value=state.fontSizes[id];number.type='number';number.min=12;number.max=120;number.step=1;number.value=state.fontSizes[id];range.setAttribute('aria-label',role.label+'字号滑块');number.setAttribute('aria-label',role.label+'字号');number.dataset.role=id;
  const update=value=>{const n=Number(value);if(!Number.isFinite(n)||n<12||n>120)return;state.fontSizes[id]=n;range.value=n;number.value=n;changed();setMode('live')};range.addEventListener('input',()=>update(range.value));number.addEventListener('input',()=>update(number.value));inputs.append(range,number,unit);row.append(h,inputs,styleEditor(id,state.fontStyles[id],()=>{changed();setMode('live')}));host.append(row);
 }
}
function styleEditor(id,values,onChange,prefix=''){
 const box=el('div','typeEditor'),flags=el('div','typeFlags');
 for(const [key,label]of [['bold','加粗'],['italic','斜体'],['shadowEnabled','阴影']]){const wrap=el('label'),input=el('input');input.type='checkbox';input.checked=values[key];input.dataset.style=key;input.dataset.roleStyle=id;input.setAttribute('aria-label',prefix+M.roles[id].label+label);input.addEventListener('change',()=>{values[key]=input.checked;onChange()});wrap.append(input,text(el('span'),label));flags.append(wrap)}
 const details=el('details'),summary=text(el('summary'),'阴影细节 · 描边 · 字间距'),grid=el('div','typeGrid');
 for(const [key,label,min,max,step,scale]of [['shadowOpacity','阴影强度 %',0,100,1,100],['shadowBlur','阴影柔化 px',0,24,.5,1],['shadowX','阴影水平 px',-20,20,.5,1],['shadowY','阴影垂直 px',-20,20,.5,1],['outlineWidth','描边宽度 px',0,8,.25,1],['letterSpacing','字间距 px',-2,12,.25,1]]){const wrap=el('label'),input=el('input');input.type='number';input.min=min;input.max=max;input.step=step;input.value=Number((values[key]*scale).toFixed(3));input.dataset.style=key;input.dataset.roleStyle=id;input.setAttribute('aria-label',prefix+M.roles[id].label+label);input.addEventListener('input',()=>{const n=Number(input.value);if(input.value!==''&&Number.isFinite(n)&&n>=min&&n<=max){values[key]=n/scale;onChange()}});wrap.append(text(el('span'),label),input);grid.append(wrap)}
 for(const [key,label]of [['shadowColor','阴影颜色'],['outlineColor','描边颜色']]){const wrap=el('label'),input=el('input');input.type='color';input.value=values[key];input.dataset.style=key;input.dataset.roleStyle=id;input.setAttribute('aria-label',prefix+M.roles[id].label+label);input.addEventListener('input',()=>{values[key]=input.value;onChange()});wrap.append(text(el('span'),label),input);grid.append(wrap)}
 details.append(summary,grid);box.append(flags,details);return box;
}
function picker(segment,field,kind,label){
 const row=el('div','groupRow');row.append(text(el('label'),label));const group=el('div','groupPicker'),search=el('input'),select=el('select'),preview=text(el('button'),'看原样');search.placeholder='搜索名称、用途或组ID';select.setAttribute('aria-label',label);select.dataset.field=field;search.setAttribute('aria-label','搜索'+label);
 const options=()=>{
  const q=search.value.toLowerCase();select.replaceChildren();const keep=el('option');keep.value='';keep.textContent='保持当前搭配';const none=el('option');none.value='none';none.textContent='本段不新增此类动效';select.append(keep,none);
  for(const item of M.library.filter(g=>g.kind===kind&&(`${g.uid} ${g.name} ${g.purpose}`.toLowerCase().includes(q)||g.uid===segment[field]))){const o=text(el('option'),`${item.name} · ${item.uid}`);o.value=item.uid;select.append(o)}select.value=segment[field]||'';select.disabled=field!=='comboGroup'&&Boolean(segment.comboGroup&&segment.comboGroup!=='none');preview.disabled=!M.library.find(g=>g.uid===select.value)?.hasPreview;
 };
 search.addEventListener('input',options);select.addEventListener('change',()=>{segment[field]=select.value;if(field==='comboGroup'){if(select.value&&select.value!=='none'){segment.pictureGroup='';segment.subtitleGroup=''}segments()}else options();changed()});preview.addEventListener('click',()=>{const item=M.library.find(g=>g.uid===select.value);if(!item?.hasPreview)return;$('previewTitle').textContent=item.name;$('libraryVideo').src='/api/library-preview?uid='+encodeURIComponent(item.uid);$('previewDialog').showModal();$('libraryVideo').play().catch(()=>{})});options();group.append(search,select,preview);row.append(group);return row;
}
function segments(){
 const host=$('segments');host.replaceChildren();$('jumpList').replaceChildren();
 for(const [i,s]of state.segments.entries()){
  const card=el('div','segment');card.dataset.segment=s.id;const h=el('div','segmentHeader'),title=text(el('b'),s.label||`指定片段 ${i+1}`),jump=text(el('button'),'播放此段');jump.addEventListener('click',()=>{video.currentTime=s.start;video.play().catch(()=>{})});h.append(title,jump);
  const time=el('div','timeRange');for(const [field,label]of [['start','从'],['end','到']]){time.append(text(el('span'),label));const input=el('input');input.type='number';input.step='.01';input.min=0;input.max=M.durationSeconds;input.value=s[field];input.setAttribute('aria-label',`${s.label||s.id}${label}秒`);input.addEventListener('change',()=>{const n=Number(input.value);if(Number.isFinite(n)){s[field]=n;changed()}});const now=text(el('button'),'取当前时间');now.addEventListener('click',()=>{input.value=s[field]=Number(video.currentTime.toFixed(2));changed()});time.append(input,text(el('span'),'秒'),now)}
  const current=text(el('p','hint'),s.current||'新增片段：填写希望出现的对象、动作和词点。');card.append(h,time,current,picker(s,'comboGroup','combo','完整原生组合（可选，含画面与字幕）'),picker(s,'pictureGroup','picture','画面动效组'),picker(s,'subtitleGroup','subtitle','辅助字幕动效组'));
  const details=el('details'),summary=text(el('summary'),'本段单独改字号（留空继承全局）'),local=el('div','localSizes');for(const [id,role]of Object.entries(M.roles)){const label=el('label');label.append(text(el('span'),role.label));const input=el('input');input.type='number';input.min=12;input.max=120;input.placeholder='继承';input.value=s.fontSizes[id]||'';input.setAttribute('aria-label',`${s.label||s.id} ${role.label}本段字号`);input.addEventListener('input',()=>{if(input.value==='')delete s.fontSizes[id];else if(Number(input.value)>=12&&Number(input.value)<=120)s.fontSizes[id]=Number(input.value);changed();setMode('live')});label.append(input);local.append(label)}details.append(summary,local);
  const styleDetails=el('details'),styleTitle=text(el('summary'),'本段单独改加粗 / 阴影 / 描边等样式'),styleList=el('div','localTypeList');
  for(const [id,role]of Object.entries(M.roles)){const localBox=el('div','localType'),enable=el('label'),check=el('input');check.type='checkbox';check.checked=Boolean(s.fontStyles[id]);check.setAttribute('aria-label',`${s.label||s.id} ${role.label}自定义样式`);enable.append(check,text(el('b'),role.label+'自定义样式'));const editor=el('div');const render=()=>{editor.replaceChildren();if(s.fontStyles[id])editor.append(styleEditor(id,s.fontStyles[id],()=>{changed();setMode('live')},`${s.label||s.id} `))};check.addEventListener('change',()=>{if(check.checked)s.fontStyles[id]=structuredClone(state.fontStyles[id]);else delete s.fontStyles[id];render();changed();setMode('live')});render();localBox.append(enable,editor);styleList.append(localBox)}styleDetails.append(styleTitle,styleList);
  const notes=el('textarea');notes.rows=3;notes.maxLength=8000;notes.placeholder='这段怎么改：例如先素材后人物、这个词落下时出现、不要挡住字幕……';notes.value=s.notes;notes.setAttribute('aria-label',`${s.label||s.id}修改意见`);notes.addEventListener('input',()=>{s.notes=notes.value;changed()});const remove=text(el('button','quiet'),'移除这条修改段');remove.addEventListener('click',()=>{state.segments=state.segments.filter(x=>x!==s);segments();changed()});card.append(details,styleDetails,notes,remove);host.append(card);
  const j=text(el('button'),`${tm(s.start)} ${s.label||'指定段'}`);j.addEventListener('click',()=>{video.currentTime=s.start});$('jumpList').append(j);
 }
}
function summarize(){
 const lines=['字号（原视频尺寸）'];for(const [id,r]of Object.entries(M.roles))lines.push(`${r.label}：${r.size} → ${state.fontSizes[id]}px`);
 const styleText=s=>`${s.bold?'加粗':'常规'}${s.italic?' / 斜体':''}；${s.shadowEnabled?`阴影${Math.round(s.shadowOpacity*100)}% 柔化${s.shadowBlur}px 偏移${s.shadowX},${s.shadowY}px ${s.shadowColor}`:'无阴影'}；描边${s.outlineWidth}px ${s.outlineColor}；字距${s.letterSpacing}px`;
 const typeChanges=Object.entries(state.fontStyles).filter(([id,s])=>JSON.stringify(s)!==JSON.stringify(M.roles[id].fontStyle));lines.push('\n全局字体样式：'+(typeChanges.length?'':'保持当前样片'));for(const [id,s]of typeChanges)lines.push(M.roles[id].label+'：'+styleText(s));
 const edits=state.segments.filter(s=>s.comboGroup||s.pictureGroup||s.subtitleGroup||s.notes||Object.keys(s.fontSizes).length||Object.keys(s.fontStyles).length);lines.push(`\n指定片段：${edits.length}处`);
 const groupName=uid=>uid==='none'?'不新增':M.library.find(x=>x.uid===uid)?.name||'保持';for(const s of edits){lines.push(`${tm(s.start)}–${tm(s.end)} ${s.label||''}\n${s.comboGroup&&s.comboGroup!=='none'?'完整组合：'+groupName(s.comboGroup):'画面：'+groupName(s.pictureGroup)+'；字效：'+groupName(s.subtitleGroup)}`);if(s.notes)lines.push(s.notes);if(Object.keys(s.fontSizes).length)lines.push('本段字号：'+Object.entries(s.fontSizes).map(([k,v])=>`${M.roles[k].label}${v}px`).join('，'));for(const [id,style]of Object.entries(s.fontStyles))lines.push(`本段${M.roles[id].label}：${styleText(style)}`)}
 lines.push('\n整体意见：'+(state.notes||'未填写'),state.scope==='style-candidate'?'用途：本片修改＋长期偏好候选（尚未发布）':'用途：只改当前样片');$('summary').textContent=lines.join('\n');
}
async function save(){
 for(const s of state.segments)if(!(s.start>=0&&s.end>s.start&&s.end<=M.durationSeconds)){setStatus('请修正片段起止时间。',true);return}
 $('save').disabled=true;try{const res=await fetch('/api/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request())}),result=await res.json();if(!res.ok)throw Error(result.error||'保存失败');revision=result.revision;dirty=false;localStorage.removeItem(key());setStatus(`已保存第${revision}版整批反馈。回到对话说“按已保存意见修改”即可，无需重述。`)}catch(e){setStatus(e.message+'；草稿仍保留在本浏览器。',true)}finally{$('save').disabled=false}
}
async function init(){
 M=await(await fetch('manifest.json',{cache:'no-store'})).json();$('title').textContent=M.title;document.title=M.title;canvas.width=M.width;canvas.height=M.height;
 for(const [id,r]of Object.entries(M.roles)){const face=new FontFace(`R_${id}`,`url(${r.fontUrl})`);await face.load();document.fonts.add(face)}
 const remote=await(await fetch('/api/feedback',{cache:'no-store'})).json();revision=remote.revision||0;
 const baseline={fontSizes:Object.fromEntries(Object.entries(M.roles).map(([k,r])=>[k,r.size])),fontStyles:Object.fromEntries(Object.entries(M.roles).map(([k,r])=>[k,structuredClone(r.fontStyle)])),segments:M.segments.map(s=>({...s,pictureGroup:'',subtitleGroup:'',comboGroup:'',fontSizes:{},fontStyles:{},notes:''})),notes:'',scope:'episode'};
 state=remote.data?.reviewId===M.reviewId?Object.fromEntries(['fontSizes','fontStyles','segments','notes','scope'].map(k=>[k,remote.data[k]])):baseline;
 try{const draft=JSON.parse(localStorage.getItem(key())||'null');if(draft&&draft.revision===revision){state=draft.state;dirty=true}}catch{}
 state.fontStyles=Object.fromEntries(Object.entries(M.roles).map(([id,r])=>[id,{...r.fontStyle,...state.fontStyles?.[id]}]));for(const s of state.segments)s.fontStyles||={};
 $('notes').value=state.notes;$('scope').value=state.scope;fonts();segments();summarize();video.src=M.videoUrl;
 setStatus(dirty?'已恢复本浏览器未提交草稿。':revision?`已读取第${revision}版反馈，可继续修改。`:'尚未提交反馈；修改会先作为浏览器草稿保留。');
 $('live').addEventListener('click',()=>setMode('live'));$('encoded').addEventListener('click',()=>setMode('encoded'));$('notes').addEventListener('input',()=>{state.notes=$('notes').value;changed()});$('scope').addEventListener('change',()=>{state.scope=$('scope').value;changed()});$('save').addEventListener('click',save);
 $('resetFonts').addEventListener('click',()=>{state.fontSizes=Object.fromEntries(Object.entries(M.roles).map(([k,r])=>[k,r.size]));state.fontStyles=Object.fromEntries(Object.entries(M.roles).map(([k,r])=>[k,structuredClone(r.fontStyle)]));fonts();segments();changed()});$('addSegment').addEventListener('click',()=>{const start=Math.min(Number(video.currentTime.toFixed(2)),Math.max(0,M.durationSeconds-.1));state.segments.push({id:crypto.randomUUID(),label:'新增指定段',start,end:Math.min(M.durationSeconds,Number((start+2).toFixed(2))),pictureGroup:'',subtitleGroup:'',comboGroup:'',notes:'',fontSizes:{},fontStyles:{}});segments();changed()});
 $('export').addEventListener('click',()=>{const u=URL.createObjectURL(new Blob([JSON.stringify(request(),null,2)],{type:'application/json'})),a=el('a');a.href=u;a.download=`样片反馈-${M.reviewId}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(u),5000)});
 $('closePreview').addEventListener('click',()=>{$('libraryVideo').pause();$('previewDialog').close()});$('previewDialog').addEventListener('close',()=>$('libraryVideo').pause());draw();
}
init().catch(e=>setStatus('页面初始化失败：'+e.message,true));
