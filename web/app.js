const $=selector=>document.querySelector(selector);
const controllerLabels={fixed_time:'固定時制',single_agent:'單一 Agent',multi_agent:'多 Agent 協作'};
const scenarioLabels={normal:'一般車流',peak:'尖峰車流',incident:'事故縮減容量',left_turn:'高左轉比例'};
const summaryState={scenarios:{},paired:{}};
let running=false,runTimer=null;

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
function density(){return{normal:25,peak:52,incident:40,left_turn:38}[$('#scenario').value]||30}
function resizeTraffic(){const rect=traffic.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);traffic.width=rect.width*d;traffic.height=rect.height*d;trafficCtx.setTransform(d,0,0,d,0,0);resetCars()}
function resetCars(){cars=Array.from({length:density()},()=>({horizontal:Math.random()>.5,road:Math.random()>.5?0:1,p:Math.random(),dir:Math.random()>.5?1:-1,speed:.0005+Math.random()*.001,color:Math.random()<.27?'#ff9e3d':Math.random()<.18?'#50dbb6':'#6ba8ff'}))}
function box(ctx,x,y,w,h,r,fill){ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fill;ctx.fill()}
function signal(ctx,x,y,green){ctx.fillStyle='#050505';ctx.fillRect(x,y,12,30);ctx.beginPath();ctx.arc(x+6,y+8,3.2,0,Math.PI*2);ctx.fillStyle=green?'#283238':'#f45f52';ctx.fill();ctx.beginPath();ctx.arc(x+6,y+22,3.2,0,Math.PI*2);ctx.fillStyle=green?'#50dbb6':'#283238';ctx.fill()}
function drawTraffic(now){const dt=now-lastFrame;lastFrame=now;simTime+=dt/1000;const w=traffic.clientWidth,h=traffic.clientHeight,road=Math.max(64,Math.min(92,w*.085)),xs=[w*.34,w*.68],ys=[h*.34,h*.66];trafficCtx.clearRect(0,0,w,h);const grad=trafficCtx.createLinearGradient(0,0,w,h);grad.addColorStop(0,'#12191d');grad.addColorStop(1,'#07090b');trafficCtx.fillStyle=grad;trafficCtx.fillRect(0,0,w,h);const xb=[0,xs[0]-road/2,xs[0]+road/2,xs[1]-road/2,xs[1]+road/2,w],yb=[0,ys[0]-road/2,ys[0]+road/2,ys[1]-road/2,ys[1]+road/2,h];for(let yi=0;yi<3;yi++)for(let xi=0;xi<3;xi++){const left=xb[xi*2]+10,top=yb[yi*2]+10,bw=xb[xi*2+1]-left-10,bh=yb[yi*2+1]-top-10;if(bw<25||bh<25)continue;box(trafficCtx,left,top,bw,bh,2,'#101a1f');trafficCtx.fillStyle='rgba(231,255,0,.08)';for(let wy=top+16;wy<top+bh-8;wy+=17)for(let wx=left+15;wx<left+bw-8;wx+=21)trafficCtx.fillRect(wx,wy,5,4)}trafficCtx.fillStyle='#242a2e';xs.forEach(x=>trafficCtx.fillRect(x-road/2,0,road,h));ys.forEach(y=>trafficCtx.fillRect(0,y-road/2,w,road));trafficCtx.strokeStyle='rgba(231,255,0,.42)';trafficCtx.setLineDash([10,14]);xs.forEach(x=>{trafficCtx.beginPath();trafficCtx.moveTo(x,0);trafficCtx.lineTo(x,h);trafficCtx.stroke()});ys.forEach(y=>{trafficCtx.beginPath();trafficCtx.moveTo(0,y);trafficCtx.lineTo(w,y);trafficCtx.stroke()});trafficCtx.setLineDash([]);const scenario=$('#scenario').value;if(scenario==='incident'){trafficCtx.fillStyle='rgba(244,95,82,.3)';trafficCtx.fillRect(xs[0]+road/2,ys[1]-road/2,w*.17,road);trafficCtx.fillStyle='#f45f52';trafficCtx.fillRect(xs[0]+road*.75,ys[1]-6,20,12)}const control=$('#controller').value,period=control==='fixed_time'?7:control==='single_agent'?5.2:6.1,phase=Math.floor(simTime/period)%2;for(const x of xs)for(const y of ys){const ns=phase===0;signal(trafficCtx,x-road*.66,y-road*.56,ns);signal(trafficCtx,x+road*.55,y+road*.34,!ns)}if(control==='multi_agent'){trafficCtx.strokeStyle='rgba(80,219,182,.38)';trafficCtx.lineWidth=2;trafficCtx.beginPath();trafficCtx.moveTo(xs[0],ys[0]);trafficCtx.lineTo(xs[1],ys[0]);trafficCtx.lineTo(xs[1],ys[1]);trafficCtx.lineTo(xs[0],ys[1]);trafficCtx.closePath();trafficCtx.stroke();for(const x of xs)for(const y of ys){trafficCtx.beginPath();trafficCtx.arc(x,y,road*.78,0,Math.PI*2);trafficCtx.stroke()}}else if(control==='single_agent'){trafficCtx.strokeStyle='rgba(107,168,255,.28)';trafficCtx.lineWidth=2;trafficCtx.beginPath();trafficCtx.arc(w/2,h/2,Math.min(w,h)*.38,0,Math.PI*2);trafficCtx.stroke()}for(const car of cars){let speed=car.speed*(running?1.65:1);if(scenario==='peak')speed*=.76;if(scenario==='incident')speed*=.66;car.p=(car.p+car.dir*speed+1)%1;let x,y,a=0;if(car.horizontal){x=car.p*w;y=ys[car.road]+(car.dir>0?-road*.23:road*.23)}else{x=xs[car.road]+(car.dir>0?road*.23:-road*.23);y=car.p*h;a=Math.PI/2}trafficCtx.save();trafficCtx.translate(x,y);trafficCtx.rotate(a);box(trafficCtx,-10,-4.5,20,9,2,car.color);trafficCtx.fillStyle='rgba(255,255,255,.72)';trafficCtx.fillRect(-4,-3,6,6);trafficCtx.restore()}requestAnimationFrame(drawTraffic)}

function animateNumber(selector,to,digits=0){const el=$(selector),from=Number(el.textContent)||0,start=performance.now();function step(now){const p=Math.min(1,(now-start)/650),e=1-Math.pow(1-p,3);el.textContent=(from+(to-from)*e).toFixed(digits);if(p<1)requestAnimationFrame(step)}requestAnimationFrame(step)}
function updateMode(){const c=$('#controller').value,s=$('#scenario').value;$('#liveMode').textContent=`${controllerLabels[c]} / ${scenarioLabels[s]}`;$('#agentPulse').innerHTML=c==='multi_agent'?'4 LOCAL AGENTS<br><b>1 COORDINATOR</b>':c==='single_agent'?'1 GLOBAL AGENT<br><b>CENTRALIZED</b>':'FIXED CYCLE<br><b>NO LIVE STATE</b>';resetCars()}
$('#controller').addEventListener('change',updateMode);$('#scenario').addEventListener('change',updateMode);

async function loadSummary(){const response=await fetch('/api/summary'),data=await response.json();summaryState.scenarios=data.scenarios;summaryState.paired=data.paired;$('#runCount').textContent=data.runs;const select=$('#seedSelect');select.innerHTML='';for(let seed=1;seed<=data.seed_count;seed++){const option=document.createElement('option');option.value=seed;option.textContent=`Seed ${seed}`;select.append(option)}select.value='1';renderComparison()}
function renderComparison(){const scenario=$('#compareScenario').value,seed=Number($('#seedSelect').value||1),pair=summaryState.paired[scenario];if(!pair)return;const row=pair.seeds.find(item=>item.seed===seed)||pair.seeds[0],single=row.single,multi=row.multi;$('#singleQueue').textContent=single.queue.toFixed(2);$('#singleThroughput').textContent=single.throughput.toFixed(3);$('#singleSwitches').textContent=single.switches;$('#multiQueue').textContent=multi.queue.toFixed(2);$('#multiThroughput').textContent=multi.throughput.toFixed(3);$('#multiSwitches').textContent=multi.switches;$('#queueWins').textContent=`${pair.multi_queue_wins}/${pair.seed_count}`;$('#switchDelta').textContent=`${pair.mean_switch_delta.toFixed(1)}`;const q=pair.mean_queue_delta,t=pair.mean_throughput_delta,sw=pair.mean_switch_delta;$('#pairedText').textContent=`10 個配對種子平均：多 Agent 排隊${q>0?'多':'少'} ${Math.abs(q).toFixed(2)} 輛／步，通行率差 ${t>=0?'+':''}${t.toFixed(3)}，但號誌切換平均少 ${Math.abs(sw).toFixed(1)} 次。`;const agg=summaryState.scenarios[scenario],values=[agg.fixed_time.average_queue,agg.single_agent.average_queue,agg.multi_agent.average_queue],max=Math.max(...values)*1.08;[['#barFixed','#valueFixed',values[0]],['#barSingle','#valueSingle',values[1]],['#barMulti','#valueMulti',values[2]]].forEach(([bar,value,v])=>{$(bar).style.width=`${v/max*100}%`;$(value).textContent=v.toFixed(2)})}
$('#compareScenario').addEventListener('change',renderComparison);$('#seedSelect').addEventListener('change',renderComparison);

$('#run').addEventListener('click',async()=>{const button=$('#run'),circle=$('#runProgress'),controller=$('#controller').value,scenario=$('#scenario').value,steps=Math.max(60,Math.min(600,Number($('#steps').value)||180));running=true;button.disabled=true;$('#liveState').textContent='RUNNING';let progress=4;circle.style.strokeDashoffset=289*(1-progress/100);runTimer=setInterval(()=>{progress=Math.min(92,progress+(94-progress)*.075);circle.style.strokeDashoffset=289*(1-progress/100)},300);try{const response=await fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({controller,scenario,steps})}),data=await response.json();if(!response.ok)throw new Error(data.error||'SUMO execution failed');clearInterval(runTimer);circle.style.strokeDashoffset=0;animateNumber('#queue',data.average_queue,2);animateNumber('#throughput',data.throughput,3);animateNumber('#maxQueue',data.max_queue,0);animateNumber('#switches',data.phase_switches,0);$('#liveState').textContent='COMPLETE';setTimeout(()=>circle.style.strokeDashoffset=289,1000)}catch(error){clearInterval(runTimer);circle.style.strokeDashoffset=289;$('#liveState').textContent='ERROR';console.error(error)}finally{running=false;button.disabled=false}});

addEventListener('resize',()=>{resizeHero();resizeTraffic()});resizeHero();resizeTraffic();updateMode();loadSummary();requestAnimationFrame(drawHero);requestAnimationFrame(drawTraffic);
