'use strict';
(() => {
 let options={default_provider:'openai',local_model:'phi4-mini:latest',openai_model:'',openai_configured:false},allowExternal=false;
 let preference={};try{preference=JSON.parse(localStorage.getItem('chef-assistant-preference-v1')||'{}');}catch{}
 function save(){try{localStorage.setItem('chef-assistant-preference-v1',JSON.stringify(preference));}catch{}}
 window.chefAssistantCommand=()=>({assistant_provider:preference.provider||options.default_provider,assistant_model:preference.model||'',allow_external_assistant:!!$('assistant-external-consent')?.checked});
 function paint(){
   const form=$('user-report-form');if(!form)return;
   $('chef-assistant-settings')?.remove();$('chef-assistant-reply')?.remove();
   const controls=el('fieldset','','chef-assistant-settings');controls.id='chef-assistant-settings';controls.append(el('legend','מי יענה על השאלה?'));
   const provider=el('select');provider.id='assistant-provider';provider.setAttribute('aria-label','מקור תשובת השף');
   for(const [value,label] of [['rules','כללים ומקורות מקומיים — ללא שיחה חופשית'],['openai','OpenAI — שיחה דרך API'],['local','Ollama — מודל מקומי']]){const option=el('option',label);option.value=value;provider.append(option);}
   provider.value=preference.provider||options.default_provider;
   const model=el('input');model.id='assistant-model';model.maxLength=100;model.pattern='[a-zA-Z0-9_.:/-]*';model.setAttribute('aria-label','שם המודל');
   model.value=preference.model||(provider.value==='local'?options.local_model:options.openai_model);
   const consent=el('input');consent.id='assistant-external-consent';consent.type='checkbox';consent.checked=allowExternal;
   const label=el('label');label.append(consent,document.createTextNode('אני מאשר לשלוח ל־OpenAI את השאלות שאשלח בלבד. ייתכן חיוב API; פרטי המנה וההיסטוריה לא נשלחים.'));
   consent.addEventListener('change',()=>{allowExternal=consent.checked;});
   const help=el('p','לשיחה חופשית בחר OpenAI או מודל Ollama מקומי. שם המודל ניתן לשינוי.');
   function sync(){model.hidden=provider.value==='rules';label.hidden=provider.value!=='openai';if(provider.value==='openai'&&!options.openai_configured)help.textContent='לא הוגדר מפתח OpenAI בשרת. אפשר לבחור מודל מקומי או להגדיר מפתח בשרת.';else help.textContent=provider.value==='local'?'Ollama צריך לפעול במחשב השרת, עם המודל שבחרת. פרטי המנה נשארים במחשב המקומי.':provider.value==='openai'?'המודל יקבל רק את השאלה. כלול בה את הפרטים הדרושים לתשובה.':'לשיחה חופשית בחר OpenAI או מודל Ollama מקומי.';}
   provider.addEventListener('change',()=>{preference={provider:provider.value,model:provider.value==='local'?options.local_model:provider.value==='openai'?options.openai_model:''};model.value=preference.model;consent.checked=allowExternal=false;save();sync();});
   model.addEventListener('input',()=>{preference={provider:provider.value,model:model.value.trim()};save();});
   controls.append(provider,model,label,help);form.prepend(controls);sync();
   const reply=mentor.state?.assistant_reply;
   if(reply?.text){const title=(reply.provider==='openai'?'OpenAI':'Ollama')+' · '+reply.model+' · '+(reply.status==='answered'?'תשובת מודל':'מצב החיבור');
     const voice=$('voice-explanation');
     if(voice){voice.textContent=reply.text;voice.hidden=false;const origin=document.querySelector('#cockpit-voice .chef-answer-source');if(origin)origin.textContent=title+' — מידע כללי, לא אישור למתכון.';}
     else{const response=el('section','','chef-assistant-reply');response.id='chef-assistant-reply';response.setAttribute('role','status');response.append(el('h3',title),el('p',reply.question),el('p',reply.text));form.after(response);}
   }
 }
 const render=renderCoach;renderCoach=function(){render();paint();};
 document.addEventListener('chef-auth-changed',()=>{allowExternal=false;paint();});
 fetch('/v1/coach/assistant/options').then(response=>response.ok?response.json():null).then(value=>{if(value){options=value;paint();}}).catch(()=>{});
 paint();
})();
