'use strict';
(() => {
 let lastTipRequest=0,pending=false;
 function drawTimers(){const host=$('voice-command-controls');if(!host)return;let list=$('voice-timers');if(!list){list=el('section');list.id='voice-timers';host.append(list);}list.replaceChildren();
  const timers=mentor.state?.voice_timers||[];if(!timers.length)return;list.append(el('h4','טיימרים קוליים'));
  for(const timer of timers){const seconds=Math.max(0,Math.ceil(timer.deadline-Date.now()/1000));list.append(el('p',timer.label+' · '+(timer.status==='running'?`${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`:timer.status==='expired'?'הסתיים — בדוק את הבישול':'בוטל')));}
 }
 async function tick(){drawTimers();const runtime=window.chefVoiceRuntime,state=mentor.state;if(pending||!runtime?.enabled||runtime.busy||document.hidden||!state||state.status!=='active'||Date.now()-runtime.lastSpeechAt<2000)return;
  const due=(state.voice_timers||[]).find(timer=>timer.status==='running'&&timer.deadline<=Date.now()/1000);
  const step=state.custom_steps?.[state.current_step];
  const waiting=step&&/המתן|המתיני|הנח.*לנוח|מנוחה|תפיחה|צנן|צנני|להתקרר|מקרר/.test(step.instruction)&&!/טגן|שמן חם|טיגון|הקפצ|רתיח|סכין|צריב/.test(step.instruction);
  if(!due&&(runtime.speaking||!waiting||state.voice_preferences?.tips==='quiet'||Date.now()-runtime.lastUserAt<30000||Date.now()-lastTipRequest<120000))return;
  pending=true;const epoch=authEpoch,journey=state.id;
  try{if(due&&runtime.speaking)runtime.stopSpeech();if(!due)lastTipRequest=Date.now();
   const result=await coachCommand('voice',{message:'',voice_signal:due?'timer_due':'tip_request',voice_timer_id:due?.id||''});
   if(epoch!==authEpoch||mentor.state?.id!==journey)return;
   const reply=result?.voice_reply;if(reply?.text&&!reply.noop)runtime.speak(reply.text);
  }finally{pending=false;}
 }
 setInterval(()=>void tick(),1000);document.addEventListener('chef-auth-changed',()=>{lastTipRequest=0;pending=false;});
})();
