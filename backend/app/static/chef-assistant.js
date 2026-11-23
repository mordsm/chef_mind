'use strict';
(() => {
 let options={default_provider:'openai',local_model:'phi4-mini:latest',openai_model:'',openai_configured:false};
 let preference={};try{preference=JSON.parse(localStorage.getItem('chef-assistant-preference-v1')||'{}');}catch{}
 try{if(!localStorage.getItem('chef-assistant-external-default-v2')){preference={provider:'openai',model:''};save();localStorage.setItem('chef-assistant-external-default-v2','1');}}catch{}
 function save(){try{localStorage.setItem('chef-assistant-preference-v1',JSON.stringify(preference));}catch{}}
 window.chefAssistantCommand=()=>({assistant_provider:preference.provider||options.default_provider,assistant_model:preference.model||'',allow_external_assistant:true});
 function paint(){
   const form=$('user-report-form');if(!form)return;
   $('chef-assistant-settings')?.remove();$('chef-assistant-reply')?.remove();$('chef-assistant-tips')?.remove();
   const controls=el('fieldset','','chef-assistant-settings');controls.id='chef-assistant-settings';controls.append(el('legend','מי יענה על השאלה?'));
   const provider=el('select');provider.id='assistant-provider';provider.setAttribute('aria-label','מקור תשובת השף');
   for(const [value,label] of [['rules','כללים ומקורות מקומיים — ללא שיחה חופשית'],['openai','OpenAI — שיחה דרך API'],['local','Ollama — מודל מקומי']]){const option=el('option',label);option.value=value;provider.append(option);}
   provider.value=preference.provider||options.default_provider;
   const model=el('input');model.id='assistant-model';model.maxLength=100;model.pattern='[a-zA-Z0-9_.:/-]*';model.setAttribute('aria-label','שם המודל');
   model.value=preference.model||(provider.value==='local'?options.local_model:options.openai_model);
   const help=el('p','לשיחה חופשית בחר OpenAI או מודל Ollama מקומי. שם המודל ניתן לשינוי.');
   function sync(){model.hidden=provider.value==='rules';if(provider.value==='openai'&&!options.openai_configured)help.textContent='לא הוגדר מפתח OpenAI בשרת. אפשר לבחור מודל מקומי או להגדיר מפתח בשרת.';else help.textContent=provider.value==='local'?'Ollama צריך לפעול במחשב השרת, עם המודל שבחרת. פרטי המנה נשארים במחשב המקומי.':provider.value==='openai'?'באישור הקבוע שלך, פרטי המנה והשיחה במנה זו נשלחים עם השאלה ל־OpenAI. ייתכן חיוב API.':'לשיחה חופשית בחר OpenAI או מודל Ollama מקומי.';}
   provider.addEventListener('change',()=>{preference={provider:provider.value,model:provider.value==='local'?options.local_model:provider.value==='openai'?options.openai_model:''};model.value=preference.model;save();sync();});
   model.addEventListener('input',()=>{preference={provider:provider.value,model:model.value.trim()};save();});
   controls.append(provider,model,help);form.prepend(controls);sync();
   const tips=mentor.state?.assistant_tips;
   if(tips?.text&&!document.body.classList.contains('cooking-live')){const box=el('section','','panel');box.id='chef-assistant-tips';box.append(el('h3','הצעות לתכנון המנה'),el('p',tips.text),el('small','הצעת מודל · '+tips.model));form.after(box);}
   const reply=mentor.state?.assistant_reply;
   if(reply?.text){const title=(reply.provider==='openai'?'OpenAI':'Ollama')+' · '+reply.model+' · '+(reply.status==='answered'?'תשובת מודל':'מצב החיבור');
     const voice=$('voice-explanation');
     if(voice){voice.textContent=reply.text;voice.hidden=false;const origin=document.querySelector('#cockpit-voice .chef-answer-source');if(origin)origin.textContent=title+' — מידע כללי, לא אישור למתכון.';}
     else{const response=el('section','','chef-assistant-reply');response.id='chef-assistant-reply';response.setAttribute('role','status');response.append(el('h3',title),el('p',reply.question),el('p',reply.text));form.after(response);}
   }
 }
 const render=renderCoach;renderCoach=function(){const state=mentor.state,reply=state?.assistant_reply;if(reply?.text&&!reply.channel&&['בדוק את המנה והשלב הנוכחי.','בדוק את המתכון שצורף ואת השלב הראשון.'].some(prefix=>reply.question?.startsWith(prefix))){state.assistant_tips=reply;state.assistant_reply={};}render();paint();};
 document.addEventListener('chef-auth-changed',()=>{paint();});
 document.addEventListener('chef-recipe-attached',event=>{
   const epoch=authEpoch;
   setTimeout(()=>{if(epoch!==authEpoch||mentor.busy||mentor.state?.id!==event.detail.journey_id||mentor.state?.recipe_snapshot?.id!==event.detail.recipe_id||window.chefAssistantCommand().assistant_provider==='rules')return;
     void coachCommand('ask',{assistant_advice_only:true,message:'בדוק את המתכון שצורף ואת השלב הראשון. הצע בקצרה מה להכין ומה לבדוק לאחר הפעולה.'});
   },0);
 });
 fetch('/v1/coach/assistant/options').then(response=>response.ok?response.json():null).then(value=>{if(value){options=value;paint();}}).catch(()=>{});
 paint();
})();
