const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../backend/app/static/speech.js'),'utf8');
const local={name:'Microsoft Asaf',lang:'he-IL',voiceURI:'asaf',localService:true};
const natural={name:'Hebrew Natural Online',lang:'he-IL',voiceURI:'natural',localService:false};
function setup(voices=[local,natural],saved='{}',globals={}){
 const listeners=new Set(),storage=new Map([['chef-speech-preferences-v1',saved]]);
 const synth={getVoices:()=>voices,cancel(){},addEventListener:(_,callback)=>listeners.add(callback),removeEventListener:(_,callback)=>listeners.delete(callback)};
 const context={window:{speechSynthesis:synth},speechSynthesis:synth,localStorage:{getItem:key=>storage.get(key),setItem:(key,value)=>storage.set(key,value)},document:{dispatchEvent(){}},Event:class {},SpeechSynthesisUtterance:class {constructor(text){this.text=text;}},setTimeout,clearTimeout,AbortController,...globals};
 vm.runInNewContext(source,context);
 return {speech:context.window.chefSpeech,storage,load(next){voices=next;for(const callback of [...listeners])callback();}};
}
test('automatic voice selection does not force local Asaf over a natural Hebrew voice',()=>{
 const {speech}=setup();
 assert.equal(speech.selectedVoice().voiceURI,'natural');
 speech.setPreferences({voice:'asaf'});
 assert.equal(speech.createUtterance('ערבב').voice.voiceURI,'asaf');
 assert.equal(speech.createUtterance('ערבב').lang,'he-IL');
});
test('local engine plays server audio without using browser speech',async()=>{
 let media,ended=0,requests=[];
 class Audio {constructor(){media=this;}async play(){this.played=true;}pause(){}removeAttribute(){}load(){}}
 const {speech}=setup([], '{}', {Audio,URL:{createObjectURL:()=> 'blob:local',revokeObjectURL(){}},fetch:async(url,options)=>{
  requests.push({url,options});
  return url.endsWith('/options')?{ok:true,json:async()=>({provider:'local',available:true})}:{ok:true,blob:async()=>({size:44,type:'audio/wav'})};
 }});
 await speech.play('ערבב',{onend:()=>ended++});
 assert.equal(speech.preferences.engine,'local');
 assert.equal(media.played,true);
 assert.equal(JSON.parse(requests[1].options.body).text,'ערבב');
 media.onended();assert.equal(ended,1);
});
test('stopping local synthesis prevents delayed audio playback',async()=>{
 let complete,played=false;
 const {speech}=setup([], '{}', {Audio:class {async play(){played=true;}},URL:{createObjectURL:()=> 'blob:local'},fetch:async(url)=>url.endsWith('/options')?{ok:true,json:async()=>({provider:'local',available:true})}:new Promise(resolve=>complete=resolve)});
 const pending=speech.play('ערבב');
 while(!complete)await new Promise(resolve=>setTimeout(resolve,0));
 speech.cancel();complete({ok:true,blob:async()=>({size:44,type:'audio/wav'})});
 await pending;assert.equal(played,false);
});
test('unavailable local engine reports failure without silently returning to browser speech',async()=>{
 const {speech}=setup([local], '{}', {fetch:async()=>({ok:true,json:async()=>({available:false})})});
 await assert.rejects(speech.play('ערבב'),/אינו זמין/);
 assert.equal(speech.preferences.engine,'local');
});
test('spoken text expands cooking units while preserving safety values and signs',()=>{
 const {speech}=setup();
 const text=speech.prepareText('מדוד 74°C; הוסף 250g, 1/2 כוס ו־20 מ״ל.\nאין להגיש לפני המדידה. שמור ב־-18°C.');
 assert.equal(text,'מדוד 74 מעלות צלזיוס. הוסף 250 גרם, חצי כוס ו־20 מיליליטר. אין להגיש לפני המדידה. שמור ב־מינוס 18 מעלות צלזיוס.');
 assert.equal(speech.prepareText('0.5 ק״ג, 2 ס״מ, 3 דק׳, ¼ כוס.'),'0.5 קילוגרם, 2 סנטימטר, 3 דקות, רבע כוס.');
 assert.equal(speech.prepareText('**ערבב**. [מקור](https://example.com/a)'),'ערבב. מקור');
});
test('voice and bounded rate preferences survive reload',()=>{
 const {speech,storage}=setup();
 speech.setPreferences({voice:'asaf',rate:0.85});
 const restored=setup([local,natural],storage.get('chef-speech-preferences-v1')).speech;
 assert.equal(restored.createUtterance('ערבב').rate,0.85);
 assert.equal(restored.selectedVoice().voiceURI,'asaf');
 restored.setPreferences({rate:5});
 assert.equal(restored.createUtterance('ערבב').rate,1.2);
});
test('waits for delayed Hebrew voices and accepts the legacy Hebrew locale',async()=>{
 const {speech,load}=setup([]);
 assert.equal(speech.createUtterance('ערבב'),null);
 const ready=speech.ready();
 load([{...local,lang:'iw-IL'}]);
 await ready;
 assert.equal(speech.createUtterance('ערבב').voice.voiceURI,'asaf');
});
