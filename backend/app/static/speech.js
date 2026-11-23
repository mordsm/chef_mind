'use strict';
// Shared reading preferences for command mode and the manual read button.
(() => {
 const key='chef-speech-preferences-v1';
 let preferences={voice:'',rate:0.95,engine:'local'};
 let playback=0,controller=null,audio=null,audioUrl='',optionsPromise;
 try{const saved=JSON.parse(localStorage.getItem(key)||'{}');preferences.voice=typeof saved.voice==='string'?saved.voice:'';if(saved.engine==='browser')preferences.engine='browser';if(Number.isFinite(saved.rate)&&saved.rate>=0.75&&saved.rate<=1.2)preferences.rate=saved.rate;}catch{}
 const language=voice=>voice.lang.replace('_','-').toLowerCase();
 function voices(locale='he'){
  return (window.speechSynthesis?.getVoices()||[]).filter(voice=>locale==='he'?/^(he|iw)(-|$)/.test(language(voice)):language(voice).startsWith(locale));
 }
 function voiceId(voice){return voice.voiceURI||voice.name;}
 function selectedVoice(locale='he'){
  const available=voices(locale),chosen=available.find(voice=>voiceId(voice)===preferences.voice);
  if(chosen)return chosen;
  const score=voice=>(/neural|natural|online/i.test(voice.name)?30:0)+(/google/i.test(voice.name)?10:0)+(voice.default?1:0);
  return available.slice().sort((a,b)=>score(b)-score(a))[0];
 }
 function setPreferences(update){
  if(['local','browser'].includes(update.engine)){cancel();preferences.engine=update.engine;}
  if(typeof update.voice==='string')preferences.voice=update.voice;
  if(Number.isFinite(update.rate))preferences.rate=Math.min(1.2,Math.max(0.75,update.rate));
  try{localStorage.setItem(key,JSON.stringify(preferences));}catch{}
 }
 function prepareText(text){
  return String(text)
   .replace(/\[([^\]]+)\]\(https?:\/\/[^)]+\)/g,'$1')
   .replace(/https?:\/\/\S+/g,'')
   .replace(/[*_`#]/g,'')
   .replace(/^\s*(?:[-•]|\d+[.)])\s+/gm,'')
   .replace(/(-?\d+(?:\.\d+)?)\s*°\s*C\b/gi,(_,value)=>(value.startsWith('-')?'מינוס '+value.slice(1):value)+' מעלות צלזיוס')
   .replace(/°\s*C\b/gi,' מעלות צלזיוס')
   .replace(/½|\b1\/2\b/g,'חצי')
   .replace(/¼|\b1\/4\b/g,'רבע')
   .replace(/¾|\b3\/4\b/g,'שלושת רבעי')
   .replace(/ק[״"׳']?ג(?=\s|[.,;:!?]|$)/g,'קילוגרם')
   .replace(/מ[״"׳']ל(?=\s|[.,;:!?]|$)/g,'מיליליטר')
   .replace(/ס[״"׳']מ(?=\s|[.,;:!?]|$)/g,'סנטימטר')
   .replace(/דק[׳'](?=\s|[.,;:!?]|$)/g,'דקות')
   .replace(/(\d)\s*(kg|ml|g)\b/gi,(_,number,unit)=>number+' '+({kg:'קילוגרם',ml:'מיליליטר',g:'גרם'}[unit.toLowerCase()]))
   .replace(/\s*;\s*/g,'. ')
   .replace(/\n+/g,'. ')
   .replace(/([.!?])\s*\./g,'$1')
   .replace(/[ \t]+/g,' ').trim();
 }
 function createUtterance(text){
  const locale=/[\u0590-\u05ff]/.test(text)?'he':'en',voice=selectedVoice(locale);
  if(!voice)return null;
  const utterance=new SpeechSynthesisUtterance(prepareText(text));
  utterance.voice=voice;utterance.lang=locale==='he'?'he-IL':voice.lang;utterance.rate=preferences.rate;utterance.pitch=1;
  return utterance;
 }
 function ready(){
  if(voices().length||!window.speechSynthesis?.addEventListener)return Promise.resolve();
  return new Promise(resolve=>{
   const finish=()=>{clearTimeout(timeout);speechSynthesis.removeEventListener('voiceschanged',changed);resolve();};
   const changed=()=>{if(voices().length)finish();};
   const timeout=setTimeout(finish,1500);speechSynthesis.addEventListener('voiceschanged',changed);changed();
  });
 }
 function cancel(){
  playback++;controller?.abort();controller=null;
  if(audio){audio.onended=audio.onerror=null;audio.pause();audio.removeAttribute('src');audio.load();audio=null;}
  if(audioUrl){URL.revokeObjectURL(audioUrl);audioUrl='';}
  window.speechSynthesis?.cancel();
 }
 function options(){
  if(!optionsPromise)optionsPromise=fetch('/v1/speech/options',{cache:'no-store'}).then(response=>{if(!response.ok)throw Error();return response.json();}).catch(()=>({available:false}));
  return optionsPromise;
 }
 function readingVoices(){return preferences.engine==='local'?[{name:'Noa — Piper מקומי',voiceURI:'local:noa',lang:'he-IL'}]:voices();}
 function selectedReadingVoice(){return preferences.engine==='local'?readingVoices()[0]:selectedVoice();}
 async function play(text,{onend=()=>{},onerror=()=>{}}={}){
  cancel();const turn=playback;
  if(preferences.engine==='browser'){
   await ready();if(turn!==playback)return;
   const utterance=createUtterance(text);if(!utterance)throw Error('לא נמצא קול עברי בדפדפן.');
   utterance.onend=()=>{if(turn===playback)onend();};utterance.onerror=event=>{if(turn===playback)onerror(event);};speechSynthesis.speak(utterance);return;
  }
  const capability=await options();if(turn!==playback)return;
  if(!capability.available||capability.provider!=='local')throw Error('מנוע ההקראה המקומי אינו זמין. קול המכשיר זמין לבחירה בהגדרות.');
  controller=new AbortController();const abort=controller;const timeout=setTimeout(()=>abort.abort(),60000);
  try{
   const response=await fetch('/v1/speech',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:prepareText(text)}),signal:abort.signal});
   if(!response.ok)throw Error(response.status===429?'מנוע ההקראה עסוק. נסה שוב בעוד רגע.':'יצירת הקול המקומי נכשלה. נסה שוב.');
   const blob=await response.blob();if(turn!==playback)return;
   if(!blob.size||!blob.type.startsWith('audio/'))throw Error('לא התקבל קובץ שמע תקין.');
   audioUrl=URL.createObjectURL(blob);audio=new Audio(audioUrl);audio.playbackRate=preferences.rate;audio.preservesPitch=true;
   audio.onended=()=>{if(turn===playback){cancel();onend();}};
   audio.onerror=()=>{if(turn===playback){cancel();onerror({error:'audio-playback'});}};
   await audio.play();
  }catch(error){if(turn!==playback)return;cancel();throw error;}finally{clearTimeout(timeout);if(controller===abort)controller=null;}
 }
 window.chefSpeech={voices,voiceId,selectedVoice,readingVoices,selectedReadingVoice,setPreferences,prepareText,createUtterance,ready,play,cancel,get preferences(){return {...preferences};}};
 window.speechSynthesis?.addEventListener?.('voiceschanged',()=>document.dispatchEvent(new Event('chef-speech-voices')));
})();
