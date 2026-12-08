const $=selector=>document.querySelector(selector);
const controllerLabels={fixed_time:'固定時制',single_agent:'單一 Agent',multi_agent:'多 Agent 協作'};
const scenarioLabels={normal:'一般車流',peak:'尖峰車流',incident:'事故縮減容量',left_turn:'高左轉比例',rain:'雨天降速',event:'大型活動車流'};
const scenarioSignals={normal:'基準需求與一般速限',peak:'全路網到車率同步提高',incident:'A0 東西向容量受到事故影響',left_turn:'轉向車流比例提高並啟用保護左轉',rain:'雨天車輛降速至約 70%，車距與反應時間增加',event:'第 45–240 秒，場館周邊指定路線到車率 ×2.6'};
const summaryState={scenarios:{},paired:{}};
let running=false,runTimer=null;
let decisionTraces=[],activeTraceIndex=0,traceFeedback=null;

// Page motion
const reveals=[...document.querySelectorAll('.reveal')];
const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{if(entry.isIntersecting)entry.target.classList.add('is-visible')}),{threshold:.13});
reveals.forEach(element=>observer.observe(element));
function updateScroll(){const max=document.documentElement.scrollHeight-innerHeight;$('#scrollProgress').style.width=`${max?scrollY/max*100:0}%`;}
addEventListener('scroll',updateScroll,{passive:true});updateScroll();
function jumpToRequestedSection(){
  const requested=new URLSearchParams(location.search).get('section')||location.hash.slice(1);
  if(!requested)return;
  const target=document.getElementById(requested);
  if(!target)return;
  target.querySelectorAll('.reveal').forEach(element=>element.classList.add('is-visible'));
  const previousScrollBehavior=document.documentElement.style.scrollBehavior;
  document.documentElement.style.scrollBehavior='auto';
  target.scrollIntoView({behavior:'auto',block:'start'});
  requestAnimationFrame(()=>{document.documentElement.style.scrollBehavior=previousScrollBehavior});
  updateScroll();
}
setTimeout(jumpToRequestedSection,350);
addEventListener('hashchange',jumpToRequestedSection);

// Hero traffic-flow overlay, aligned to the cover's night-city visual language.
const hero=$('#heroCanvas'),heroCtx=hero.getContext('2d');
const heroRoutes=[
  [[.02,.27],[.98,.27]],[[.02,.52],[.98,.52]],[[.02,.76],[.98,.76]],
  [[.25,.02],[.25,.98]],[[.54,.02],[.54,.98]],[[.82,.02],[.82,.98]]
];
let heroParticles=[],heroPointer={x:0,y:0};
function resizeHero(){
  const rect=hero.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);
  hero.width=rect.width*d;hero.height=rect.height*d;heroCtx.setTransform(d,0,0,d,0,0);
  heroParticles=Array.from({length:30},(_,i)=>({route:i%heroRoutes.length,p:Math.random(),speed:.000035+Math.random()*.00006,color:i%4===0?'#f2b45f':'#75e1c4'}));
}
hero.addEventListener('pointermove',event=>{const r=hero.getBoundingClientRect();heroPointer.x=(event.clientX-r.left)/r.width-.5;heroPointer.y=(event.clientY-r.top)/r.height-.5});
function drawHero(time){
  const w=hero.clientWidth,h=hero.clientHeight;
  heroCtx.clearRect(0,0,w,h);
  heroCtx.save();heroCtx.translate(heroPointer.x*5,heroPointer.y*5);
  heroRoutes.forEach((route,index)=>{const [a,b]=route;heroCtx.strokeStyle=index%3===0?'rgba(242,180,95,.24)':'rgba(117,225,196,.22)';heroCtx.lineWidth=1.2;heroCtx.setLineDash([8,12]);heroCtx.beginPath();heroCtx.moveTo(a[0]*w,a[1]*h);heroCtx.lineTo(b[0]*w,b[1]*h);heroCtx.stroke()});
  heroCtx.setLineDash([]);
  for(const particle of heroParticles){particle.p=(particle.p+particle.speed*16.7)%1;const [a,b]=heroRoutes[particle.route];const x=(a[0]+(b[0]-a[0])*particle.p)*w,y=(a[1]+(b[1]-a[1])*particle.p)*h;heroCtx.shadowBlur=12;heroCtx.shadowColor=particle.color;heroCtx.fillStyle=particle.color;heroCtx.beginPath();heroCtx.arc(x,y,2.2,0,Math.PI*2);heroCtx.fill();heroCtx.shadowBlur=0}
  const nodes=[[.25,.27],[.54,.27],[.82,.27],[.25,.76],[.54,.76],[.82,.76]];nodes.forEach((node,index)=>{const pulse=8+Math.sin(time*.002+index)*3;heroCtx.strokeStyle='rgba(117,225,196,.45)';heroCtx.lineWidth=1;heroCtx.beginPath();heroCtx.arc(node[0]*w,node[1]*h,pulse,0,Math.PI*2);heroCtx.stroke()});
  heroCtx.restore();requestAnimationFrame(drawHero);
}

// Traffic stage
const traffic=$('#trafficCanvas'),trafficCtx=traffic.getContext('2d');
let cars=[],simTime=0,lastFrame=performance.now();
function density(){return{normal:25,peak:52,incident:40,left_turn:38,rain:36,event:58}[$('#scenario').value]||30}
function resizeTraffic(){const rect=traffic.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);traffic.width=rect.width*d;traffic.height=rect.height*d;trafficCtx.setTransform(d,0,0,d,0,0);resetCars()}
function resetCars(){cars=Array.from({length:density()},()=>({horizontal:Math.random()>.5,road:Math.random()>.5?0:1,p:Math.random(),dir:Math.random()>.5?1:-1,speed:.0005+Math.random()*.001,color:Math.random()<.27?'#ff9e3d':Math.random()<.18?'#50dbb6':'#6ba8ff'}))}
function box(ctx,x,y,w,h,r,fill){ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fill;ctx.fill()}
function signal(ctx,x,y,green){ctx.fillStyle='#050505';ctx.fillRect(x,y,12,30);ctx.beginPath();ctx.arc(x+6,y+8,3.2,0,Math.PI*2);ctx.fillStyle=green?'#283238':'#f45f52';ctx.fill();ctx.beginPath();ctx.arc(x+6,y+22,3.2,0,Math.PI*2);ctx.fillStyle=green?'#50dbb6':'#283238';ctx.fill()}
function drawScenarioOverlay(ctx,scenario,w,h,xs,ys,road,now){
  if(scenario==='rain'){
    ctx.fillStyle='rgba(54,105,150,.16)';ctx.fillRect(0,0,w,h);ctx.strokeStyle='rgba(150,205,245,.42)';ctx.lineWidth=1;
    for(let i=0;i<42;i++){const x=(i*73+now*.18)%w,y=(i*47+now*.32)%h;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x-9,y+22);ctx.stroke()}
  }
  if(scenario==='event'){
    const x=xs[1]+road*.95,y=ys[0]-road*1.15,pulse=20+Math.sin(now*.005)*5;ctx.strokeStyle='rgba(242,180,95,.8)';ctx.lineWidth=2;ctx.beginPath();ctx.arc(x,y,pulse,0,Math.PI*2);ctx.stroke();ctx.fillStyle='rgba(242,180,95,.92)';ctx.font='700 12px Inter, sans-serif';ctx.fillText('EVENT',x-20,y+4)
  }
}
function drawTraffic(now){const dt=now-lastFrame;lastFrame=now;simTime+=dt/1000;const w=traffic.clientWidth,h=traffic.clientHeight,road=Math.max(64,Math.min(92,w*.085)),xs=[w*.34,w*.68],ys=[h*.34,h*.66];trafficCtx.clearRect(0,0,w,h);const grad=trafficCtx.createLinearGradient(0,0,w,h);grad.addColorStop(0,'#12191d');grad.addColorStop(1,'#07090b');trafficCtx.fillStyle=grad;trafficCtx.fillRect(0,0,w,h);const xb=[0,xs[0]-road/2,xs[0]+road/2,xs[1]-road/2,xs[1]+road/2,w],yb=[0,ys[0]-road/2,ys[0]+road/2,ys[1]-road/2,ys[1]+road/2,h];for(let yi=0;yi<3;yi++)for(let xi=0;xi<3;xi++){const left=xb[xi*2]+10,top=yb[yi*2]+10,bw=xb[xi*2+1]-left-10,bh=yb[yi*2+1]-top-10;if(bw<25||bh<25)continue;box(trafficCtx,left,top,bw,bh,2,'#101a1f');trafficCtx.fillStyle='rgba(231,255,0,.08)';for(let wy=top+16;wy<top+bh-8;wy+=17)for(let wx=left+15;wx<left+bw-8;wx+=21)trafficCtx.fillRect(wx,wy,5,4)}trafficCtx.fillStyle='#242a2e';xs.forEach(x=>trafficCtx.fillRect(x-road/2,0,road,h));ys.forEach(y=>trafficCtx.fillRect(0,y-road/2,w,road));trafficCtx.strokeStyle='rgba(231,255,0,.42)';trafficCtx.setLineDash([10,14]);xs.forEach(x=>{trafficCtx.beginPath();trafficCtx.moveTo(x,0);trafficCtx.lineTo(x,h);trafficCtx.stroke()});ys.forEach(y=>{trafficCtx.beginPath();trafficCtx.moveTo(0,y);trafficCtx.lineTo(w,y);trafficCtx.stroke()});trafficCtx.setLineDash([]);const scenario=$('#scenario').value;if(scenario==='incident'){trafficCtx.fillStyle='rgba(244,95,82,.3)';trafficCtx.fillRect(xs[0]+road/2,ys[1]-road/2,w*.17,road);trafficCtx.fillStyle='#f45f52';trafficCtx.fillRect(xs[0]+road*.75,ys[1]-6,20,12)}const control=$('#controller').value,period=control==='fixed_time'?7:control==='single_agent'?5.2:6.1,phase=Math.floor(simTime/period)%2;for(const x of xs)for(const y of ys){const ns=phase===0;signal(trafficCtx,x-road*.66,y-road*.56,ns);signal(trafficCtx,x+road*.55,y+road*.34,!ns)}if(control==='multi_agent'){trafficCtx.strokeStyle='rgba(80,219,182,.38)';trafficCtx.lineWidth=2;trafficCtx.beginPath();trafficCtx.moveTo(xs[0],ys[0]);trafficCtx.lineTo(xs[1],ys[0]);trafficCtx.lineTo(xs[1],ys[1]);trafficCtx.lineTo(xs[0],ys[1]);trafficCtx.closePath();trafficCtx.stroke();for(const x of xs)for(const y of ys){trafficCtx.beginPath();trafficCtx.arc(x,y,road*.78,0,Math.PI*2);trafficCtx.stroke()}}else if(control==='single_agent'){trafficCtx.strokeStyle='rgba(107,168,255,.28)';trafficCtx.lineWidth=2;trafficCtx.beginPath();trafficCtx.arc(w/2,h/2,Math.min(w,h)*.38,0,Math.PI*2);trafficCtx.stroke()}for(const car of cars){let speed=car.speed*(running?1.65:1);if(scenario==='peak')speed*=.76;if(scenario==='incident')speed*=.66;if(scenario==='rain')speed*=.58;if(scenario==='event'&&running)speed*=.82;car.p=(car.p+car.dir*speed+1)%1;let x,y,a=0;if(car.horizontal){x=car.p*w;y=ys[car.road]+(car.dir>0?-road*.23:road*.23)}else{x=xs[car.road]+(car.dir>0?road*.23:-road*.23);y=car.p*h;a=Math.PI/2}trafficCtx.save();trafficCtx.translate(x,y);trafficCtx.rotate(a);box(trafficCtx,-10,-4.5,20,9,2,car.color);trafficCtx.fillStyle='rgba(255,255,255,.72)';trafficCtx.fillRect(-4,-3,6,6);trafficCtx.restore()}drawScenarioOverlay(trafficCtx,scenario,w,h,xs,ys,road,now);requestAnimationFrame(drawTraffic)}

function animateNumber(selector,to,digits=0){const el=$(selector),from=Number(el.textContent)||0,start=performance.now();function step(now){const p=Math.min(1,(now-start)/650),e=1-Math.pow(1-p,3);el.textContent=(from+(to-from)*e).toFixed(digits);if(p<1)requestAnimationFrame(step)}requestAnimationFrame(step)}
function setMetricState(value){['#queue','#throughput','#maxQueue','#switches'].forEach(selector=>$(selector).textContent=value)}
const reasonLabels={'fixed cycle':'依照固定週期切換，不讀取即時車流','coordinator emergency priority':'協調器偵測緊急方向並給予優先','coordinator prevented downstream spillback':'協調器阻止車流進入接近飽和的下游','coordinator aligned a near-tie with network corridor consensus':'局部壓力接近時，協調器依全路網方向對齊'};
const executionLabels={pending_transition:'前一次安全轉換尚未結束，本輪暫不套用',kept_current_phase:'維持目前綠燈方向',blocked_by_minimum_green:'受最短綠燈限制，本輪不切換',started_safe_transition:'開始黃燈、全紅，再切換目標方向'};
function zhReason(reason=''){if(reasonLabels[reason])return reasonLabels[reason];if(reason.startsWith('global comparison'))return `中央 Agent ${reason.replace('global comparison ','').replace('ns=','南北分數 ').replace(', ew=','、東西分數 ')}`;if(reason.startsWith('local pressure'))return `在地 Agent ${reason.replace('local pressure ','').replace('ns=','南北壓力 ').replace(', ew=','、東西壓力 ')}`;return reason||'依控制策略產生相位指令'}
function compactIntersection(item){return `${item.intersection}：南北 ${item.ns_queue} 輛、東西 ${item.ew_queue} 輛，下游占用 ${Math.round(Math.max(item.ns_downstream,item.ew_downstream)*100)}%`}
function renderDecisionTrace(index=activeTraceIndex){
  if(!decisionTraces.length)return;
  activeTraceIndex=(index+decisionTraces.length)%decisionTraces.length;
  const trace=decisionTraces[activeTraceIndex],perception=[...trace.perception].sort((a,b)=>(b.ns_queue+b.ew_queue)-(a.ns_queue+a.ew_queue))[0],decision=trace.decisions[0],changed=trace.coordination?.find(item=>item.changed),coordination=changed||trace.coordination?.[0],switched=trace.execution?.find(item=>item.result==='started_safe_transition'),execution=switched||trace.execution?.[0],action=trace.actions.find(item=>item.intersection===execution?.intersection)||trace.actions[0];
  $('#tracePolicy').textContent=trace.policy.label;
  $('#traceStep').textContent=`SUMO 第 ${trace.step} 秒｜決策 ${activeTraceIndex+1} / ${decisionTraces.length}`;
  $('#tracePerception').textContent=perception?compactIntersection(perception):'固定週期不使用車流感知';
  $('#traceDecision').textContent=decision?`${decision.agent} 提議 ${decision.proposal}；${zhReason(decision.reason)}`:'依計時器決定相位';
  if(trace.controller==='multi_agent')$('#traceCoordination').textContent=coordination?(coordination.changed?`${coordination.intersection}：${coordination.from} 改為 ${coordination.to}；${zhReason(coordination.message)}`:`${coordination.intersection}：接受在地提案；${zhReason(coordination.message)}`):'各在地 Agent 提案一致，協調器不介入';
  else if(trace.controller==='single_agent')$('#traceCoordination').textContent='單一中央 Agent 直接決定四個路口，沒有代理人間訊息';
  else $('#traceCoordination').textContent='固定時制沒有 Agent，也沒有協調訊息';
  $('#traceAction').textContent=action&&execution?`${action.intersection}：${action.current_phase} → ${action.target_phase}；${executionLabels[execution.result]||execution.result}`:'依安全號誌流程套用相位';
  $('#traceFeedback').textContent=traceFeedback?`本次結果：平均排隊 ${traceFeedback.average_queue.toFixed(2)}、通行率 ${traceFeedback.throughput.toFixed(3)}、切換 ${traceFeedback.phase_switches} 次`:'執行後重新感知，5 秒後進入下一輪決策';
  $('#tracePrev').disabled=decisionTraces.length<2;$('#traceNext').disabled=decisionTraces.length<2;
}
function resetDecisionTrace(controller){decisionTraces=[];traceFeedback=null;$('#tracePolicy').textContent=controller==='multi_agent'?'規則式多代理人：等待實際執行':controller==='single_agent'?'規則式單一 Agent：等待實際執行':'固定週期基準：不是 Agent';$('#traceStep').textContent='按下「執行 SUMO」取得真實紀錄';$('#tracePerception').textContent=controller==='fixed_time'?'固定時制不讀取車流狀態':'將讀取佇列、下游占用率與事件狀態';$('#traceDecision').textContent=controller==='multi_agent'?'四個在地 Agent 各自比較方向壓力':'中央控制器比較各方向壓力';$('#traceCoordination').textContent=controller==='multi_agent'?'協調 Agent 檢查外溢、緊急優先與走廊共識':controller==='single_agent'?'單一 Agent 沒有代理人間協調':'固定時制沒有 Agent 協調';$('#traceAction').textContent='遵守最短綠燈、黃燈、全紅與保護左轉';$('#traceFeedback').textContent='執行後顯示本次 SUMO 指標';$('#tracePrev').disabled=true;$('#traceNext').disabled=true}
function updateMode(configurationChanged=true){const c=$('#controller').value,s=$('#scenario').value;$('#liveMode').textContent=`${controllerLabels[c]} / ${scenarioLabels[s]}`;$('#scenarioSignal').textContent=scenarioSignals[s];$('#agentPulse').innerHTML=c==='multi_agent'?'4 LOCAL AGENTS<br><b>1 COORDINATOR</b>':c==='single_agent'?'1 GLOBAL AGENT<br><b>CENTRALIZED</b>':'FIXED CYCLE<br><b>NO LIVE STATE</b>';resetCars();resetDecisionTrace(c);if(configurationChanged){$('#liveState').textContent='CONFIG CHANGED';$('#traceStep').textContent='設定已變更，請按「執行 SUMO」重新計算';setMetricState('—')}}
$('#controller').addEventListener('change',()=>updateMode(true));$('#scenario').addEventListener('change',()=>updateMode(true));$('#steps').addEventListener('input',()=>{if(!running){$('#liveState').textContent='CONFIG CHANGED';$('#traceStep').textContent='模擬秒數已變更，請按「執行 SUMO」重新計算';setMetricState('—')}});
$('#tracePrev').addEventListener('click',()=>renderDecisionTrace(activeTraceIndex-1));$('#traceNext').addEventListener('click',()=>renderDecisionTrace(activeTraceIndex+1));

async function loadSummary(){try{const response=await fetch('/api/summary');if(!response.ok)throw new Error('summary unavailable');const data=await response.json();summaryState.scenarios=data.scenarios;summaryState.paired=data.paired;$('#runCount').textContent=data.runs;const select=$('#seedSelect');select.innerHTML='';for(let seed=1;seed<=data.seed_count;seed++){const option=document.createElement('option');option.value=seed;option.textContent=`Seed ${seed}`;select.append(option)}select.value='1';renderComparison()}catch(error){$('#liveState').textContent='BACKEND OFFLINE';$('#tracePolicy').textContent='網站後端未連線，無法啟動 SUMO';$('#traceStep').textContent='請雙擊「啟動網站DEMO.bat」，並使用它新開的網頁';setMetricState('—');console.error(error)}}
function renderComparison(){const scenario=$('#compareScenario').value,seed=Number($('#seedSelect').value||1),pair=summaryState.paired[scenario];if(!pair)return;const row=pair.seeds.find(item=>item.seed===seed)||pair.seeds[0],single=row.single,multi=row.multi;$('#singleQueue').textContent=single.queue.toFixed(2);$('#singleThroughput').textContent=single.throughput.toFixed(3);$('#singleSwitches').textContent=single.switches;$('#multiQueue').textContent=multi.queue.toFixed(2);$('#multiThroughput').textContent=multi.throughput.toFixed(3);$('#multiSwitches').textContent=multi.switches;$('#queueWins').textContent=`${pair.multi_queue_wins}/${pair.seed_count}`;$('#switchDelta').textContent=`${pair.mean_switch_delta.toFixed(1)}`;const q=pair.mean_queue_delta,t=pair.mean_throughput_delta,sw=pair.mean_switch_delta;$('#pairedText').textContent=`10 個配對種子平均：多 Agent 排隊${q>0?'多':'少'} ${Math.abs(q).toFixed(2)} 輛／步，通行率差 ${t>=0?'+':''}${t.toFixed(3)}，但號誌切換平均少 ${Math.abs(sw).toFixed(1)} 次。`;const agg=summaryState.scenarios[scenario],values=[agg.fixed_time.average_queue,agg.single_agent.average_queue,agg.multi_agent.average_queue],max=Math.max(...values)*1.08;[['#barFixed','#valueFixed',values[0]],['#barSingle','#valueSingle',values[1]],['#barMulti','#valueMulti',values[2]]].forEach(([bar,value,v])=>{$(bar).style.width=`${v/max*100}%`;$(value).textContent=v.toFixed(2)})}
$('#compareScenario').addEventListener('change',renderComparison);$('#seedSelect').addEventListener('change',renderComparison);

$('#run').addEventListener('click',async()=>{const button=$('#run'),circle=$('#runProgress'),controller=$('#controller').value,scenario=$('#scenario').value,steps=Math.max(60,Math.min(600,Number($('#steps').value)||180));running=true;button.disabled=true;$('#liveState').textContent='RUNNING';$('#tracePolicy').textContent='SUMO 正在產生實際 Agent 決策紀錄';$('#traceStep').textContent=`正在計算 ${steps} 秒模擬，完成後才會更新右側數值`;setMetricState('…');let progress=4;circle.style.strokeDashoffset=289*(1-progress/100);runTimer=setInterval(()=>{progress=Math.min(92,progress+(94-progress)*.075);circle.style.strokeDashoffset=289*(1-progress/100)},300);try{const response=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({controller,scenario,steps})}),data=await response.json();if(!response.ok)throw new Error(data.error||'SUMO execution failed');clearInterval(runTimer);circle.style.strokeDashoffset=0;animateNumber('#queue',data.average_queue,2);animateNumber('#throughput',data.throughput,3);animateNumber('#maxQueue',data.max_queue,0);animateNumber('#switches',data.phase_switches,0);decisionTraces=data.decision_traces||[];traceFeedback=data;const meaningful=decisionTraces.findIndex(trace=>trace.coordination?.some(item=>item.changed)||trace.execution?.some(item=>item.result==='started_safe_transition'));activeTraceIndex=meaningful>=0?meaningful:Math.max(0,decisionTraces.length-1);if(decisionTraces.length)renderDecisionTrace(activeTraceIndex);$('#liveState').textContent='COMPLETE';setTimeout(()=>circle.style.strokeDashoffset=289,1000)}catch(error){clearInterval(runTimer);circle.style.strokeDashoffset=289;setMetricState('—');$('#liveState').textContent='ERROR';const offline=error instanceof TypeError||/fetch|network/i.test(error.message);$('#tracePolicy').textContent=offline?'網站後端未連線，不能執行 SUMO':'SUMO / TraCI 執行失敗';$('#traceStep').textContent=offline?'請關閉這個舊分頁，雙擊「啟動網站DEMO.bat」，使用新開的網頁':'請查看啟動視窗中的錯誤訊息，再重新執行';console.error(error)}finally{running=false;button.disabled=false}});

addEventListener('resize',()=>{resizeHero();resizeTraffic()});resizeHero();resizeTraffic();updateMode(false);loadSummary();requestAnimationFrame(drawHero);requestAnimationFrame(drawTraffic);
