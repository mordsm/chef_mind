'use strict';
// Explicit cooking-command mode; ordinary dictation remains available.
(() => {
 let enabled=false,speaking=false,busy=false,generation=0,lastReply='',lastTranscript='',spokenText='',lastUserAt=0,lastSpeechAt=0;
 let interrupt=false;try{interrupt=localStorage.getItem('chef-voice-interrupt-v1')==='1';}catch{}
 let wake=null,keepAwake=true,wakeVersion=0;
 let settingsOpen=false,commandDraft='',refreshVoiceChoices=()=>{};
 let spokenGuidanceKey='',guidanceTimer;
 function currentGuidance(){
  const state=mentor.state;if(!state||state.status!=='active')return null;
  const step=currentSmartStep();
  let text=state.safety_hold?(state.method_warning||state.messages?.filter(message=>message.role==='chef').at(-1)?.text||'יש לטפל בסיכון שדווח לפני שממשיכים.'):
   state.method_warning||state.station_protocol?.current_action?.text||step?.instruction||state.station_protocol?.text||step?.chefInstructions?.[0]||state.messages?.filter(message=>message.role==='chef').at(-1)?.text;
  const sourceStep=state.recipe_snapshot?.steps?.find(item=>item.id===step?.id);
  if(!state.safety_hold&&!state.method_warning&&text===step?.instruction){const level=state.voice_preferences?.guidance_level||'intermediate';const extra=level==='beginner'?(sourceStep?.guidance_beginner||(!sourceStep?.how_provenance&&sourceStep?.how)):level==='intermediate'?sourceStep?.guidance_intermediate:'';if(extra)text+=' '+extra;}
  return text?{text,key:JSON.stringify([state.id,state.recipe_snapshot?.id,state.current_step,text])}:null;
 }
 function readGuidance(force=false){
  if(!enabled||document.hidden||busy||mentor.busy)return;
  const guidance=currentGuidance();if(!guidance){if(force)status('בחר מתכון והתחל בישול כדי לשמוע הנחיה.');return;}
  if(!force&&guidance.key===spokenGuidanceKey)return;
  spokenGuidanceKey=guidance.key;
  if(mentor.state.safety_hold||mentor.state.method_warning){speak(guidance.text);return;}
  if(mentor.state.voice_reply?.intent==='NEXT_STEP'){void speak(guidance.text);return;}
  void command('',1,guidance.text);
 }
 function scheduleGuidance(){clearTimeout(guidanceTimer);guidanceTimer=setTimeout(()=>readGuidance(),0);}
 async function syncWake(){const version=++wakeVersion;try{if(enabled&&keepAwake&&!document.hidden&&navigator.wakeLock){if(!wake||wake.released){const lock=await navigator.wakeLock.request('screen');if(version!==wakeVersion||!enabled||!keepAwake||document.hidden)await lock.release();else wake=lock;}}else if(wake){await wake.release();wake=null;}}catch{status('לא ניתן להשאיר את המסך דולק אוטומטית. השאר את Chrome פתוח בזמן הבישול.');}}
 function listen(){if(!enabled||document.hidden||(speaking&&!interrupt)||busy||voiceSession?.commands)return;document.dispatchEvent(new CustomEvent('coach-dictate',{detail:{target:mentor.state?'work-report':'custom-dish-title',commands:true,duringSpeech:speaking}}));}
 function status(text){const node=$('voice-command-status');if(node)node.textContent=text;}
 async function speak(text){
  lastReply=text;spokenText=text;status(text);if(!interrupt)document.dispatchEvent(new Event('coach-stop-dictation'));
  speaking=true;const turn=++generation;
  const finish=()=>{if(turn!==generation)return;speaking=false;if(enabled)setTimeout(listen,350);};
  try{await window.chefSpeech.play(text,{onend:finish,onerror:()=>{finish();status('השמעת הקול נכשלה. לחץ על הקרא הנחיה כדי לנסות שוב.');}});if(turn===generation&&interrupt)listen();}
  catch(error){finish();if(turn===generation)status(error.message||'ההקראה נכשלה. נסה שוב.');}
 }
 function stopSpeech(){generation++;speaking=false;window.chefSpeech.cancel();status('ההקראה נעצרה. הבישול לא שונה.');if(enabled&&!voiceSession)setTimeout(listen,300);}
 async function command(text,confidence=null,guidanceText=''){
  lastTranscript=text;const normalized=text.replace(/[!?.,]/g,'').trim();
  if(speaking){if(interrupt&&/^(?:השף|שף)\s+(?:עצור|עצרי|שקט)$/.test(normalized)&&!spokenText.replace(/[!?.,״"']/g,' ').replace(/\s+/g,' ').includes(normalized)){lastUserAt=Date.now();stopSpeech();}return;}
  lastUserAt=Date.now();
  if(/^(?:(?:השף|שף)\s+)?(?:עצור|עצרי|שקט|די|עצור לדבר|תפסיקי לדבר)$/.test(normalized)){stopSpeech();return;}
  if(busy||mentor.busy){status('הפקודה לא נשלחה כי בקשה קודמת עדיין בטיפול. אמור אותה שוב לאחר התשובה.');return;}
  if(!mentor.state){
   const dish=normalized.match(/^(?:(?:השף|שף)\s+)?(?:אני רוצה להכין|אני רוצה לבשל|הכן לי|הכיני לי)\s+(.+)$/);
   if(!dish){status('אמור: אני רוצה להכין, ואחריו שם המנה.');return;}
   if(confidence!==null&&confidence<0.6){status('לא שמעתי בבירור. חזור על שם המנה.');return;}
   busy=true;const epoch=authEpoch;
   try{
    const saved=!identityUser?(window.chefGuestDefault?.(dish[1])||(typeof savedHomeRecipes!=='undefined'?savedHomeRecipes.find(recipe=>recipe.title===dish[1]):null)):null;
    let state=await coachCommand('start_custom',{dish_title:dish[1],...(saved?{ingredients:saved.ingredients}:{}),assistant_provider:'rules'});
    if(epoch!==authEpoch||!state)return;
    if(saved){state=await coachCommand('attach_recipe',{recipe_snapshot:saved,assistant_provider:'rules'});if(epoch!==authEpoch||!state)return;}
    spokenGuidanceKey=currentGuidance()?.key||'';speak(state.messages.at(-1)?.text||'בחר מתכון כדי להתחיל.');
   }finally{busy=false;}
   return;
  }
  busy=true;status('בודק את הפקודה…');const epoch=authEpoch,journey=mentor.state.id;
  try{const state=await coachCommand('voice',{message:text,voice_confidence:confidence,...(guidanceText?{voice_signal:'guidance_read'}:{})});if(epoch!==authEpoch||mentor.state?.id!==journey)return;
   const reply=state?.voice_reply?.text||coachNotice.textContent||'הפקודה לא בוצעה. אפשר לתקן את התמלול ולנסות שוב.';
   busy=false;spokenGuidanceKey=currentGuidance()?.key||'';paint();if(guidanceText&&!enabled)return;speak(guidanceText?guidanceText+' '+reply:reply);
  }finally{busy=false;}
 }
 function paint(){
  const host=$('cook');if(!host)return;if($('voice-command-text'))commandDraft=$('voice-command-text').value;$('voice-command-controls')?.remove();
  let prominent=$('voice-command-prominent');if(!prominent){prominent=el('div');prominent.id='voice-command-prominent';host.prepend(prominent);}const box=el('section','','voice-command-controls');box.id='voice-command-controls';box.setAttribute('aria-label','מצב דיבור');
  const toggle=el('button',enabled?'🎙 מצב דיבור פעיל — כבה':'🎙 הפעל מצב דיבור');toggle.type='button';toggle.id='voice-command-toggle';toggle.setAttribute('aria-pressed',String(enabled));
  toggle.addEventListener('click',()=>{if(!enabled&&!(window.SpeechRecognition||window.webkitSpeechRecognition)){status('הדפדפן אינו תומך בזיהוי דיבור. אפשר להקליד פקודה כאן.');return;}enabled=!enabled;paint();if(enabled){readGuidance(true);if(!speaking)listen();}else{clearTimeout(guidanceTimer);generation++;speaking=false;window.chefSpeech.cancel();document.dispatchEvent(new Event('coach-stop-dictation'));}void syncWake();});
  const stop=el('button','עצור הקראה','secondary');stop.type='button';stop.id='voice-command-stop';stop.addEventListener('click',stopSpeech);
  const read=el('button','הקרא הנחיה','secondary');read.type='button';read.id='voice-command-read';read.addEventListener('click',()=>readGuidance(true));
  const interruptLabel=el('label'),interruptInput=el('input');interruptInput.type='checkbox';interruptInput.id='voice-interrupt';interruptInput.checked=interrupt;interruptLabel.append(interruptInput,document.createTextNode('האזנה בזמן הקראה — ניסיוני; מומלץ עם אוזניות. אמור ״שף עצור״.'));interruptInput.addEventListener('change',()=>{interrupt=interruptInput.checked;try{localStorage.setItem('chef-voice-interrupt-v1',interrupt?'1':'0');}catch{}if(interrupt)listen();});
  const wakeLabel=el('label'),wakeInput=el('input');wakeInput.type='checkbox';wakeInput.checked=keepAwake;wakeInput.id='voice-keep-awake';wakeLabel.append(wakeInput,document.createTextNode('השאר את המסך דולק בזמן מצב פקודות'));wakeInput.addEventListener('change',()=>{keepAwake=wakeInput.checked;void syncWake();});
  const input=el('input');input.id='voice-command-text';input.setAttribute('aria-label','תמלול פקודה לתיקון');input.value=commandDraft||lastTranscript;input.maxLength=2000;input.placeholder='הקלד פקודה או תקן את התמלול';
  const send=el('button','בצע פקודה מתוקנת','secondary');send.type='button';send.addEventListener('click',()=>{if(input.value.trim())void command(input.value.trim(),1);});
  const reply=el('p',lastReply);reply.id='voice-command-status';reply.setAttribute('role','status');reply.style.whiteSpace='pre-wrap';
  const toolbar=el('div','','voice-command-toolbar'),settingsButton=el('button','הגדרות','secondary');settingsButton.type='button';settingsButton.id='voice-command-settings-toggle';settingsButton.setAttribute('aria-controls','voice-command-settings');settingsButton.setAttribute('aria-expanded',String(settingsOpen));
  const settings=el('div','','voice-command-settings');settings.id='voice-command-settings';settings.hidden=!settingsOpen;
  const levelLabel=el('label','רמת הדרכה בבישול הנוכחי'),levelSelect=el('select');levelSelect.id='voice-guidance-level';
  for(const [value,label] of [['intermediate','ביניים'],['beginner','מתחיל'],['experienced','מנוסה']]){const option=el('option',label);option.value=value;levelSelect.append(option);}
  levelSelect.value=mentor.state?.voice_preferences?.guidance_level||'intermediate';levelSelect.disabled=!mentor.state;
  levelSelect.addEventListener('change',()=>{if(busy||mentor.busy){levelSelect.value=mentor.state?.voice_preferences?.guidance_level||'intermediate';status('ממתין לסיום הבקשה הקודמת. נסה לשנות את הרמה שוב.');return;}if(speaking)stopSpeech();void command({beginner:'רמת מתחיל',intermediate:'רמת ביניים',experienced:'רמת מנוסה'}[levelSelect.value],1);});levelLabel.append(levelSelect);
  const defaultLabel=el('label','רמת הדרכה כברירת מחדל במכשיר הזה'),defaultSelect=el('select');defaultSelect.id='voice-guidance-default';
  for(const [value,label] of [['','ללא העדפה'],['intermediate','ביניים'],['beginner','מתחיל'],['experienced','מנוסה']]){const option=el('option',label);option.value=value;defaultSelect.append(option);}
  const defaultKey='chef-guidance-default-v1:'+encodeURIComponent(identityUser||'guest');try{defaultSelect.value=localStorage.getItem(defaultKey)||'';}catch{}
  defaultSelect.addEventListener('change',()=>{try{if(defaultSelect.value)localStorage.setItem(defaultKey,defaultSelect.value);else localStorage.removeItem(defaultKey);}catch{status('לא ניתן לשמור העדפה בדפדפן הזה.');}});defaultLabel.append(defaultSelect);
  const engineLabel=el('label','מנוע ההקראה'),engineSelect=el('select');engineSelect.id='voice-synthesis-engine';engineSelect.setAttribute('aria-label','מנוע ההקראה');for(const [value,label] of [['local','Piper — קול עברי מקומי, ללא תשלום לפי שימוש'],['browser','קול המכשיר']]){const option=el('option',label);option.value=value;engineSelect.append(option);}engineSelect.value=window.chefSpeech.preferences.engine;engineLabel.append(engineSelect);engineSelect.addEventListener('change',()=>{stopSpeech();window.chefSpeech.setPreferences({engine:engineSelect.value});refreshVoiceChoices();});
  const voiceLabel=el('label','קול להקראה'),voiceSelect=el('select');voiceSelect.id='voice-synthesis-voice';voiceSelect.setAttribute('aria-label','קול להקראה');voiceLabel.append(voiceSelect);
  const voiceInfo=el('p');voiceInfo.id='voice-synthesis-info';
  const populateVoices=()=>{const voices=window.chefSpeech.readingVoices(),chosen=window.chefSpeech.selectedReadingVoice(),local=window.chefSpeech.preferences.engine==='local';voiceSelect.replaceChildren();const automatic=el('option','בחירה אוטומטית');automatic.value='';voiceSelect.append(automatic);for(const voice of voices){const option=el('option',voice.name||'קול עברי');option.value=window.chefSpeech.voiceId(voice);voiceSelect.append(option);}voiceSelect.value=voices.some(voice=>window.chefSpeech.voiceId(voice)===window.chefSpeech.preferences.voice)?window.chefSpeech.preferences.voice:'';voiceInfo.textContent=local?'קול AI שנוצר במחשב שמריץ את המטבח, ללא חיוב לפי הקראה.':chosen?'הקול שנבחר: '+(chosen.name||'קול עברי')+(voices.length===1?'. זה הקול העברי היחיד שהדפדפן מציע כרגע.':''): 'לא נמצא עדיין קול עברי בדפדפן. רשימת הקולות תתעדכן כשהטעינה תסתיים.';};populateVoices();
  refreshVoiceChoices=populateVoices;
  voiceSelect.addEventListener('change',()=>{window.chefSpeech.setPreferences({voice:voiceSelect.value});populateVoices();});
  const rateLabel=el('label','מהירות ההקראה'),rate=el('input'),rateValue=el('span');rate.type='range';rate.id='voice-synthesis-rate';rate.min='0.75';rate.max='1.2';rate.step='0.05';rate.value=String(window.chefSpeech.preferences.rate);rate.setAttribute('aria-label','מהירות ההקראה');rateValue.textContent=Number(rate.value).toFixed(2);rate.addEventListener('input',()=>{window.chefSpeech.setPreferences({rate:Number(rate.value)});rateValue.textContent=Number(rate.value).toFixed(2);});rateLabel.append(rate,rateValue);
  const sample=el('button','השמע דוגמה','secondary');sample.type='button';sample.id='voice-synthesis-sample';sample.addEventListener('click',()=>void speak('זו דוגמת הקראה בעברית. הוסף חצי כוס מים. ערבב בעדינות, ואז בדוק אם הירקות התרככו.'));
  settings.append(levelLabel,defaultLabel,engineLabel,voiceLabel,voiceInfo,rateLabel,sample);
  settingsButton.addEventListener('click',()=>{settingsOpen=!settingsOpen;settings.hidden=!settingsOpen;settingsButton.setAttribute('aria-expanded',String(settingsOpen));});
  settings.append(wakeLabel,interruptLabel,el('p','אשר גישה למיקרופון והשאר את העמוד פתוח. ״שלב הבא״ מאשר ביצוע ומעביר מיד; ״כן״ עונה לשאלת הסיום. ברירת המחדל מפסיקה האזנה בזמן הקראה.'),input,send);toolbar.append(toggle,read,stop,settingsButton);box.append(toolbar,settings,reply);prominent.append(box);
 }
 document.addEventListener('chef-voice-command',event=>void command(event.detail.text,event.detail.confidence));
 document.addEventListener('chef-voice-transcript',()=>{lastSpeechAt=Date.now();});
 document.addEventListener('chef-speech-voices',()=>refreshVoiceChoices());
 document.addEventListener('coach-guidance',scheduleGuidance);
 document.addEventListener('chef-voice-disabled',()=>{enabled=false;paint();void syncWake();});
 document.addEventListener('chef-auth-changed',()=>{enabled=false;generation++;speaking=false;busy=false;lastReply=lastTranscript='';window.chefSpeech.cancel();document.dispatchEvent(new Event('coach-stop-dictation'));paint();void syncWake();});
 document.addEventListener('visibilitychange',()=>{if(document.hidden){enabled=false;generation++;speaking=false;paint();void syncWake();}});
 const render=renderCoach;renderCoach=function(){render();paint();scheduleGuidance();};paint();
 window.chefVoiceCommand=command;
 window.chefVoiceRuntime={get enabled(){return enabled;},get speaking(){return speaking;},get busy(){return busy||mentor.busy;},get lastUserAt(){return lastUserAt;},get lastSpeechAt(){return lastSpeechAt;},speak,stopSpeech};
})();
