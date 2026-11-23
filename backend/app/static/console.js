'use strict';
const words = {
he:{title:'מטבח מבוסס ידע',subtitle:'פעולה ברורה, הסבר ומקור לכל המלצה.',fullscreen:'מסך מלא',token:'אסימון הגישה של Chef Core',connect:'התחברות',disconnect:'ניתוק',tokenHelp:'השתמש באסימון המקומי מתוך CHEF_API_KEYS, לא במפתח OpenAI. החיבור נשמר בדפדפן הזה למשך 60 יום. התנתקות מבטלת אותו.',cook:'בישול עכשיו',knowledge:'מאגר הידע',review:'סקירת טיוטות',goal:'מה המטרה?',question:'מה קורה ומה השאלה שלך?',reports:'דיווחים ותנאים שאימתת — אחד בכל שורה',inventory:'המלאי שלי',addItem:'הוספת רכיב',kosher:'ללא ערבוב בשר וחלב',allergies:'אלרגיות — מופרדות בפסיקים',external:'שליחת השאלה והדיווחים ל־OpenAI לבחירת מקור מאושר',externalHelp:'בחירה זו עשויה לצרוך קרדיטים. ללא סימון, נעשה שימוש בידע המקומי בלבד.',ask:'קבלת הנחיה',newSession:'בישול חדש',guidance:'ההנחיה שלך',emptyDecision:'לאחר שליחת שאלה תופיע כאן פעולה עם הסבר, סימן לבדיקה ומקורות.',refresh:'רענון',sync:'סנכרון מהכספת',selectDraft:'בחר טיוטה כדי לקרוא את היחידות, המקור והרישיון לפני החלטה.',footer:'המערכת מסתמכת על הדיווח שלך. היא אינה רואה, טועמת או מודדת את המזון.',name:'רכיב',quantity:'כמות',unit:'יחידה',verified:'הכמות והזמינות אומתו',foodClass:'סיווג',unknown:'לא ידוע',meat:'בשרי',dairy:'חלבי',pareve:'פרווה',labelVerified:'תווית המוצר נבדקה',remove:'הסרה',loading:'טוען…',connected:'מחובר',disconnected:'מנותק',error:'הפעולה לא הושלמה. בדוק הרשאות, קלט וזמינות שירות.',loginFirst:'יש להתחבר תחילה.',empty:'אין פריטים להצגה.',open:'פתיחה',source:'מקור',license:'רישיון',attribution:'ייחוס',adaptation:'הערות עיבוד',conditions:'תנאים',action:'פעולה',principle:'הסבר',observations:'מה לבדוק',safety:'בטיחות',kashrut:'כשרות',required:'רכיבים נדרשים',exceptions:'חריגים',conflicts:'סתירות מוצהרות',tags:'תגיות',confidence:'ציון ביטחון פנימי',verifiedOn:'תאריך בדיקת המקור',reason:'נימוק להחלטת הסקירה',approve:'אישור והפעלה',reject:'דחייה',retire:'הוצאה מהמאגר הפעיל',rollback:'הפעלה מחדש',compare:'השוואה לגרסה הפעילה',revision:'גרסה',confirmReview:'האם לאשר את פעולת הסקירה עבור המקור הזה?',reasonRequired:'יש להזין נימוק של שלושה תווים לפחות.',saved:'הפעולה נשמרה.',profileChange:'שינית הגדרות תזונה בבישול קיים. לאשר את השינוי?',stateConflict:'מצב הבישול השתנה. פתח בישול חדש או טען את המצב הנוכחי.',loadSession:'טעינת המצב הנוכחי',newSessionConfirm:'להתחיל בישול חדש? השאלות הקודמות נשארות שמורות במערכת.',status_active:'פעיל',status_pending_review:'ממתין לסקירה',status_rejected:'נדחה',status_superseded:'הוחלף',status_retired:'הוצא מפעילות',decision_action:'פעולה',decision_clarify:'נדרש בירור',decision_blocked:'עצירה',decision_insufficient_evidence:'אין די ידע מאושר',success:'סימן לבדיקה',alternatives:'חלופות',citations:'מקורות ההנחיה',local:'ידע מקומי',model:'בחירת מקור בעזרת מודל',fallback:'המודל לא הופעל בהצלחה; ההנחיה מבוססת על הידע המקומי.',syncResult:'הסנכרון הסתיים. טיוטות ממתינות לסקירה.',noReference:'אין קישור חיצוני תקין.',openaiWarning:'השליחה כוללת את השאלה, המטרה והדיווחים שכתבת. להמשיך?',copyCondition:'העתקת תנאי לדיווחים',conditionCopied:'התנאי הועתק. אשר רק אם הוא אכן מתקיים.',limits:'עד 100 מקורות; מוצג המקטע הראשון.',more:'העמוד הבא',previous:'העמוד הקודם'},
en:{title:'Knowledge-led cooking',subtitle:'A clear action, a reason, and a source for every recommendation.',fullscreen:'Full screen',token:'Chef Core access token',connect:'Connect',disconnect:'Disconnect',tokenHelp:'Use the local token from CHEF_API_KEYS, not your OpenAI key. Your login is remembered on this browser for 60 days. Signing out revokes it.',cook:'Cook now',knowledge:'Knowledge library',review:'Review drafts',goal:'What is your goal?',question:'What is happening, and what is your question?',reports:'Reports and conditions you verified — one per line',inventory:'My inventory',addItem:'Add ingredient',kosher:'Keep meat and dairy separate',allergies:'Allergies — comma separated',external:'Send my question and reports to OpenAI to select approved knowledge',externalHelp:'This may consume API credits. Leave unchecked to use local knowledge only.',ask:'Get guidance',newSession:'New cooking session',guidance:'Your guidance',emptyDecision:'Send a question to see an action, its reason, what to check, and its sources.',refresh:'Refresh',sync:'Sync Vault',selectDraft:'Select a draft and read its units, source and license before deciding.',footer:'The system relies on your reports. It does not see, taste or measure your food.',name:'Ingredient',quantity:'Quantity',unit:'Unit',verified:'Quantity and availability verified',foodClass:'Classification',unknown:'Unknown',meat:'Meat',dairy:'Dairy',pareve:'Pareve',labelVerified:'Product label checked',remove:'Remove',loading:'Loading…',connected:'Connected',disconnected:'Disconnected',error:'The operation did not complete. Check permissions, input and service availability.',loginFirst:'Connect first.',empty:'No items to display.',open:'Open',source:'Source',license:'License',attribution:'Attribution',adaptation:'Adaptation notes',conditions:'Conditions',action:'Action',principle:'Reason',observations:'What to check',safety:'Safety',kashrut:'Kashrut',required:'Required ingredients',exceptions:'Exceptions',conflicts:'Declared conflicts',tags:'Tags',confidence:'Internal confidence score',verifiedOn:'Source review date',reason:'Reason for review decision',approve:'Approve and activate',reject:'Reject',retire:'Remove from active knowledge',rollback:'Reactivate',compare:'Compare with active revision',revision:'Revision',confirmReview:'Confirm this review operation for this source?',reasonRequired:'Enter a reason of at least three characters.',saved:'Operation saved.',profileChange:'You changed dietary settings in an existing session. Confirm the change?',stateConflict:'Cooking state changed. Start a new session or load its current state.',loadSession:'Load current state',newSessionConfirm:'Start a new cooking session? Earlier questions remain stored in the system.',status_active:'Active',status_pending_review:'Pending review',status_rejected:'Rejected',status_superseded:'Superseded',status_retired:'Retired',decision_action:'Action',decision_clarify:'Clarification needed',decision_blocked:'Stop',decision_insufficient_evidence:'Insufficient approved knowledge',success:'What to check',alternatives:'Alternatives',citations:'Sources for this guidance',local:'Local knowledge',model:'Model-assisted source selection',fallback:'The model did not complete; guidance uses local knowledge.',syncResult:'Vault sync completed. Drafts await review.',noReference:'No valid external link.',openaiWarning:'This sends the question, goal and reports you entered. Continue?',copyCondition:'Copy condition into reports',conditionCopied:'Condition copied. Confirm it only if it actually holds.',limits:'Up to 100 sources per page.',more:'Next page',previous:'Previous page'}
};
function newCookingId(){if(typeof crypto.randomUUID==='function')return crypto.randomUUID();const bytes=crypto.getRandomValues(new Uint8Array(16));return [...bytes].map(value=>value.toString(16).padStart(2,'0')).join('');}
let language='he', token='', role='', identityUser='', authEpoch=0, cookingId=newCookingId(), stateRevision=0, lastProfile=null, catalogOffset=0;
const $=id=>document.getElementById(id);
const t=key=>words[language][key] || key;
function el(tag,text='',className=''){const n=document.createElement(tag);n.textContent=text;if(className)n.className=className;return n;}
function translated(tag,key,className=''){const n=el(tag,t(key),className);n.dataset.i18n=key;return n;}
function notice(key,error=false){$('notice').textContent=t(key);$('notice').dataset.i18n=key;$('notice').className=error?'error':'';}
function localize(){document.documentElement.lang=language;document.documentElement.dir=language==='he'?'rtl':'ltr';document.querySelectorAll('[data-i18n]').forEach(n=>n.textContent=t(n.dataset.i18n));$('identity').textContent=identityUser?t('connected')+' '+identityUser:'';document.querySelectorAll('[data-revision-number]').forEach(n=>n.textContent=t('revision')+' '+n.dataset.revisionNumber);$('language').textContent=language==='he'?'English':'עברית';}
function show(view){document.querySelectorAll('.view').forEach(n=>n.hidden=n.id!==view);document.querySelectorAll('.tab').forEach(n=>n.setAttribute('aria-current',String(n.dataset.view===view)));}
async function api(path,method='GET',body){if(!token)throw new Error('loginFirst');const epoch=authEpoch,controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),['/v1/auth/remember','/v1/session'].includes(path)?15000:path==='/v1/coach/events'&&['ask','voice'].includes(body?.action)?75000:30000);if(path==='/v1/chef/respond')notice('requestSent');try{const response=await fetch(path,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',credentials:'same-origin',signal:controller.signal});if(epoch!==authEpoch)throw new Error('disconnected');if(!response.ok){let code='',message='';try{const payload=await response.json();code=payload.code;message=payload.message;}catch{}if(['MEAT_DAIRY_CONFLICT','INGREDIENT_COMPOSITION_UNKNOWN'].includes(code)){const error=new Error(message);error.cookingConstraint=true;throw error;}if(code==='METHOD_NOT_RECOMMENDED'){const error=new Error(message);error.methodPolicy=true;throw error;}throw new Error(code==='CHANGE_LOG_FULL'?'changeLogFull':['SOURCE_CONFLICT','INVALID_YAML','INVALID_SOURCE','INVALID_REFERENCE','ENTRY_EXISTS','INVALID_ENTRY'].includes(code)?code:response.status===401?'loginFirst':code==='STATE_CONFLICT'?'stateConflict':code==='ALLERGEN_CONFLICT'?'allergenConflict':code==='SAFETY_HOLD'?'safetyHold':response.status===422?'invalidForm':'error');}return await response.json();}catch(error){if(error.name==='AbortError')throw new Error('requestTimeout');throw error;}finally{clearTimeout(timeout);}}
async function task(button,fn){button.disabled=true;const asking=button.id==='ask';if(asking){button.dataset.i18n='working';button.textContent=t('working');$('decision').setAttribute('aria-busy','true');const pendingInstruction=$('decision').querySelector('.instruction');if(pendingInstruction)pendingInstruction.textContent=t('working');else $('decision').prepend(translated('p','working','instruction'));}try{await fn();}catch(error){const key=words[language][error.message]?error.message:'error';notice(key,true);if(asking){$('decision').replaceChildren(translated('p',key,'instruction error'));$('decision').scrollIntoView({behavior:'instant',block:'center'});}}finally{button.disabled=false;if(asking){button.dataset.i18n='ask';button.textContent=t('ask');$('decision').setAttribute('aria-busy','false');}}}
function field(labelKey,input){const label=el('label');label.append(translated('span',labelKey),input);return label;}
function checkbox(key,checked=false){const input=el('input');input.type='checkbox';input.checked=checked;return {input,label:field(key,input)};}
// Suggestions describe product types; they never certify a package label.
const productTypes=[
 ['meat',[],['בשר','עוף','הודו','בקר','כבש','כנפי הודו','כנפיים הודו','כנפי עוף','שוק הודו','חזה עוף','כתף בקר','chicken','turkey','beef','lamb','turkey wings','chicken wings']],
 ['dairy',['milk'],['חלב','גבינה','חמאה','יוגורט','שמנת','milk','cheese','butter','yogurt','cream']],
 ['pareve',['eggs'],['ביצה','ביצים','egg','eggs']],
 ['pareve',['fish'],['דג','סלמון','טונה','fish','salmon','tuna']],
 ['pareve',['peanuts'],['בוטנים','peanut','peanuts']],
 ['pareve',['sesame'],['שומשום','טחינה','sesame','tahini']],
 ['pareve',['soy'],['סויה','טופו','soy','tofu']],
 ['pareve',['wheat'],['חיטה','קמח חיטה','wheat','wheat flour']],
 ['pareve',['tree nuts'],['שקדים','אגוזים','almond','almonds','walnut','walnuts']],
 ['pareve',[],['בצל','שום','עגבניה','עגבנייה','גזר','תפוח אדמה','אורז','מלח','מים','שמן זית','שמן קנולה','onion','garlic','tomato','carrot','potato','rice','salt','water','olive oil','canola oil']]
];
let graphIngredientCatalog=[];
function productInfo(name){const value=name.trim().toLowerCase();const node=graphIngredientCatalog.find(item=>item.aliases.some(alias=>alias.toLowerCase()===value));return node?[node.food_class,node.allergens,node.aliases]:productTypes.find(type=>type[2].includes(value));}
let inventoryTimer, inventoryWrites=Promise.resolve();
function inventoryKey(){return 'chef-inventory-v3:'+identityUser;}
function displayInventoryAllergens(){const target=$('inventory-allergens');if(!target)return;const values=[...new Set(inventory().flatMap(item=>item.allergens))];target.textContent=values.map(value=>words[language]['allergen_'+value]||value).join(', ')||t('noKnownAllergens');}
function saveInventory(){
 displayInventoryAllergens();if(!identityUser){try{localStorage.setItem('chef-inventory-guest-v1',JSON.stringify(inventory()));}catch{}return;}
 const items=inventory(),epoch=authEpoch;
 try{localStorage.setItem(inventoryKey(),JSON.stringify({items,dirty:true,updated_at:new Date().toISOString()}));}catch{}
 clearTimeout(inventoryTimer);
 inventoryTimer=setTimeout(()=>{
   inventoryWrites=inventoryWrites.catch(()=>{}).then(async()=>{if(epoch!==authEpoch)return;try{const result=await api('/v1/inventory','PUT',{items});if(epoch===authEpoch&&JSON.stringify(inventory())===JSON.stringify(items)){try{localStorage.setItem(inventoryKey(),JSON.stringify({items,dirty:false,updated_at:result.updated_at||new Date().toISOString()}));}catch{}}}catch{if(epoch===authEpoch)notice('inventorySaveFailed',true);}});
 },400);
}
async function restoreInventory(){
 let local=null,legacy=null;try{local=JSON.parse(localStorage.getItem(inventoryKey())||'null');legacy=JSON.parse(localStorage.getItem('chef-inventory-v2:'+identityUser)||localStorage.getItem('chef-inventory-v1:'+identityUser)||'null');}catch{}
 const epoch=authEpoch;let remote;
 try{remote=await api('/v1/inventory');}catch{if(epoch!==authEpoch)return;notice('inventorySaveFailed',true);}
 if(epoch!==authEpoch)return;
 const localWins=local&&Array.isArray(local.items)&&(local.dirty||!remote||Date.parse(local.updated_at)>Date.parse(remote.updated_at||0));
 const saved=localWins?local.items:(remote?.origin==='saved'?remote.items:(legacy?.length?legacy:remote?.items||[]));
 $('inventory').replaceChildren();
 if(Array.isArray(saved))saved.slice(0,100).filter(item=>item&&typeof item.name==='string').forEach(addInventory);
 displayInventoryAllergens();
 document.dispatchEvent(new Event('chef-inventory-loaded'));
}
function addInventory(item={}){
 if($('inventory').children.length>=100)return;
 const box=el('div','','inventory-item'),row=el('div','','inventory-fields');
 const name=el('input');name.maxLength=160;name.value=item.name||'';name.dataset.field='name';
 const quantity=el('input');quantity.type='number';quantity.min='0';quantity.step='any';quantity.value=item.quantity??'';quantity.dataset.field='quantity';
 const unit=el('input');unit.maxLength=40;unit.value=item.unit||'';unit.dataset.field='unit';
 row.append(field('name',name),field('quantity',quantity),field('unit',unit));
 const classification=el('select');classification.dataset.field='food_class';
 for(const key of ['unknown','meat','dairy','pareve']){const option=translated('option',key);option.value=key;classification.append(option);}
 classification.value=item.food_class||'unknown';
 const allergens=el('input');allergens.value=(item.allergens||[]).join(', ');allergens.dataset.field='allergens';allergens.maxLength=500;
 box.dataset.verified=String(!!item.verified);box.dataset.labelVerified=String(!!item.label_verified);
 const remove=el('button','×','secondary remove-item');remove.type='button';remove.setAttribute('aria-label',t('remove'));remove.title=t('remove');
 remove.addEventListener('click',()=>{box.remove();saveInventory();});
 name.addEventListener('input',()=>{const info=productInfo(name.value);classification.value=info?info[0]:'unknown';allergens.value=info?info[1].join(', '):'';box.dataset.verified='false';box.dataset.labelVerified='false';});
 box.addEventListener('input',saveInventory);box.addEventListener('change',saveInventory);
 classification.hidden=true;allergens.hidden=true;
 box.append(row,classification,allergens,remove);$('inventory').append(box);
 for(const input of [name,quantity,unit]){const label=input.parentElement;label.classList.add('inventory-input');label.firstElementChild.classList.add('sr-only');input.setAttribute('aria-label',t(input.dataset.field));}
 if(name.value){const info=productInfo(name.value);if(info){classification.value=info[0];allergens.value=[...new Set([...info[1],...(item.allergens||[])])].join(', ');}}
 displayInventoryAllergens();
}
function inventory(){return [...$('inventory').children].map(row=>{const get=k=>row.querySelector(`[data-field="${k}"]`);return {name:get('name').value.trim(),quantity:get('quantity').value===''?null:Number(get('quantity').value),unit:get('unit').value.trim(),food_class:get('food_class').value,verified:row.dataset.verified==='true',label_verified:row.dataset.labelVerified==='true',allergens:get('allergens').value.split(',').map(s=>s.trim()).filter(Boolean)};}).filter(item=>item.name);}
function reference(container,value){try{const url=new URL(value);if(!['https:','http:'].includes(url.protocol))throw new Error();const link=el('a',value);link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';container.append(link);}catch{container.append(el('p',value||t('noReference')));}}
function section(container,key,value){if(value===undefined||value===null||value===''||(Array.isArray(value)&&!value.length))return;container.append(translated('h3',key),el('p',Array.isArray(value)?value.join(' · '):String(value)));}
function renderDecision(d){
 document.dispatchEvent(new CustomEvent('chef-decision',{detail:d}));
 const out=$('decision');out.replaceChildren(el('p',d.instruction,'instruction'));
 if(d.station_protocol?.blocks?.length){out.replaceChildren();renderStationProtocol(out,d.station_protocol);return;}
 if(d.safety_flags?.length)section(out,'safety',d.safety_flags);
 if(d.requires_confirmation!==false){
   const details=el('details','','guidance-details');details.append(translated('summary','details'));
   section(details,'principle',d.culinary_reason);section(details,'success',d.success_signal);section(details,'alternatives',d.alternatives);
   if(d.citations?.length){details.append(translated('h3','citations'));for(const citation of d.citations){const card=el('div','','citation');reference(card,citation.source_reference);card.append(el('p',citation.supporting_text),el('small',citation.attribution),el('small',citation.license_reference));details.append(card);}}
   out.append(details);
 }
 if(d.policy_flags?.includes('MODEL_UNAVAILABLE_EXTRACTIVE_FALLBACK'))out.append(translated('small','fallback'));
 if(d.basic_knowledge?.length){
   const basics=el('section','','culinary-basics');basics.append(translated('h3','basicKnowledge'));
   for(const entry of d.basic_knowledge){const card=el('article','','basic-card');card.append(el('h4',entry.title),el('p',entry.text));const links=el('small');reference(links,entry.source);card.append(links);basics.append(card);}
   out.append(basics);
 }
}
function renderStationProtocol(container,protocol,{compact=false}={}){
 const article=el('article','','station-protocol');
 const currentAction=protocol.current_action||{kind:'clarify',text:protocol.next_question||protocol.blocks[0]?.text||'השלם את פרטי המנה לפני שממשיכים.'};
 const action=el('section','','station-current-action');action.dataset.kind=currentAction.kind;action.setAttribute('role',['safety','warning'].includes(currentAction.kind)?'alert':'status');action.append(el('h3',currentAction.kind==='safety'?'לפני שממשיכים':'עכשיו'),el('p',currentAction.text));article.append(action);
 const blockContainer=el('details','','station-full-protocol');blockContainer.append(el('summary','רקע ומקורות — לפי הצורך'));article.append(blockContainer);
 const seen=new Set([currentAction.text.trim()].filter(Boolean));
 function additionalText(value){const paragraphs=String(value||'').split(/\n+/).map(text=>text.trim()).filter(Boolean);return paragraphs.filter(text=>{if(seen.has(text))return false;seen.add(text);return true;}).join('\n');}
 for(const [index,block] of protocol.blocks.entries()){
   const section=el('section','','station-block');section.dataset.stationBlock=String(index+1);
   if(index===2||index===4){
     const details=el('details','','station-background');details.append(el('summary',index===2?'למה עושים כך?':'קישורים ותגיות לשמירה'),el('p',additionalText(block.text)));section.append(details);
   }else{
     section.append(el('h4',block.title),el('p',additionalText(block.display_text||block.text)));
     for(const resource of block.resources||[]){const p=el('p');const link=el('a',resource.title);link.href=resource.url;link.target='_blank';link.rel='noopener noreferrer';p.append(link,el('small',resource.scope));section.append(p);}
     if(block.details_text){const details=el('details','','station-background');details.append(el('summary','* המקור בספר ומה עדיין לא בדקנו'),el('p',block.details_text));section.append(details);}
   }
   blockContainer.append(section);
 }
 if(protocol.next_question&&protocol.next_question.trim()!==currentAction.text.trim())article.append(el('p','הפרט הבא לביצוע: '+protocol.next_question,'station-next-question'));
 if(protocol.action_citations?.length){const details=el('details','','station-action-citations');details.append(el('summary','המקורות שתומכים בפעולה הזו'));for(const citation of protocol.action_citations){details.append(el('p',citation.supporting_text));reference(details,citation.source_reference);}article.append(details);}
 const download=el('button','הורד פתק תחנה כקובץ Markdown','secondary');download.type='button';
 download.addEventListener('click',()=>{const url=URL.createObjectURL(new Blob([protocol.obsidian_markdown],{type:'text/markdown;charset=utf-8'}));const link=el('a');link.href=url;link.download='culinary-station-log.md';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
 article.append(download);container.append(article);
}
function resetCooking(clear=false){document.dispatchEvent(new Event('chef-session-reset'));cookingId=newCookingId();stateRevision=0;lastProfile=null;$('decision').replaceChildren(translated('p','emptyDecision'));if(clear){for(const key of ['goal','question','reports','allergies'])$(key).value='';$('inventory').replaceChildren();$('kosher').checked=true;$('external').checked=false;}}
async function disconnect(revoke=false){if(revoke){try{const response=await fetch('/v1/auth/logout',{method:'POST',credentials:'same-origin'});if(!response.ok)throw new Error();}catch{notice('error',true);return;}}if(identityUser||$('inventory').children.length)saveInventory();authEpoch++;token='';role='';identityUser='';$('token').value='';$('identity').textContent='';$('sources').replaceChildren();$('pending').replaceChildren();$('review-detail').replaceChildren(translated('p','selectDraft'));document.querySelectorAll('.reviewer').forEach(n=>n.hidden=true);resetCooking(true);document.dispatchEvent(new Event('chef-auth-changed'));show('cook');notice('disconnected');}

// Source catalog and review are always authorized by the server, never by UI visibility alone.
function renderSourceProvenance(card,source){card.append(el('p',language==='he'?'מסמך רקע ליועץ המתקדם; אינו מתכון הבישול הפעיל. שימוש בהמלצות מותנה באישור המקור ובתנאים המתאימים.':'Background document for the advanced advisor, not the active cooking recipe. Use requires approval and matching conditions.'));if(source.source_reference){card.append(el('strong',language==='he'?'מקור המסמך':'Document source'));reference(card,source.source_reference);}if(source.attribution)card.append(el('p',source.attribution));if(source.tags?.length)card.append(el('p',(language==='he'?'תחומי התאמה: ':'Applies to: ')+source.tags.join(', ')));if(source.adaptation_notes){const details=el('details');details.append(el('summary',language==='he'?'על התרגום וההתאמה':'Translation and adaptation'),el('p',source.adaptation_notes));card.append(details);}}
async function loadSources(){const result=await api('/v1/knowledge/sources?offset='+catalogOffset);const list=$('sources');list.replaceChildren();if(!result.items.length)list.append(translated('p','empty'));for(const source of result.items){const card=el('article','','card');card.append(el('h3',source.title),translated('span','status_'+source.status,'badge'),el('p',source.source_id));renderSourceProvenance(card,source);section(card,'conditions',source.conditions);if(role==='reviewer'){const open=translated('button','open','secondary');open.addEventListener('click',()=>task(open,()=>openRevision(source.latest_revision_id)));card.append(open);}list.append(card);}const pages=el('div','','row');if(catalogOffset>0){const previous=translated('button','previous','secondary');previous.addEventListener('click',()=>task(previous,async()=>{catalogOffset=Math.max(0,catalogOffset-100);await loadSources();}));pages.append(previous);}if(result.has_more){const next=translated('button','more','secondary');next.addEventListener('click',()=>task(next,async()=>{catalogOffset+=100;await loadSources();}));pages.append(next);}list.append(pages);}
async function loadPending(){const result=await api('/v1/knowledge/pending');const list=$('pending');list.replaceChildren();if(!result.items.length)list.append(translated('p','empty'));for(const draft of result.items){const card=el('article','','card');const open=translated('button','open','secondary');open.addEventListener('click',()=>task(open,()=>openRevision(draft.id)));const number=el('p',t('revision')+' '+draft.revision);number.dataset.revisionNumber=draft.revision;card.append(el('h3',draft.document.title),number,open);list.append(card);}}
async function openRevision(id){const [draft,history]=await Promise.all([api('/v1/knowledge/'+id),api('/v1/knowledge/'+id+'/revisions')]);show('review');const out=$('review-detail');out.replaceChildren(el('h2',draft.document.title),translated('span','status_'+draft.status,'badge'));section(out,'source',draft.document.source_reference);section(out,'license',draft.document.license_reference);section(out,'attribution',draft.document.attribution);section(out,'adaptation',draft.document.adaptation_notes);const versions=el('select');versions.setAttribute('aria-label',t('revision'));for(const item of history.items){const option=el('option',t('revision')+' '+item.revision+' · '+t('status_'+item.status));option.value=item.id;versions.append(option);}versions.value=id;versions.addEventListener('change',()=>task(versions,()=>openRevision(versions.value)));out.append(versions);for(const unit of draft.document.units){const block=el('div','','unit');block.append(el('h3',unit.title));for(const [key,value] of [['principle',unit.principle],['action',unit.recommended_action],['conditions',unit.conditions],['observations',unit.observations],['exceptions',unit.exceptions],['safety',unit.safety_notes],['kashrut',unit.kashrut_notes],['required',unit.required_ingredients],['conflicts',unit.conflicts_with],['tags',unit.tags],['confidence',unit.confidence],['verifiedOn',unit.verified_on]])section(block,key,value);out.append(block);}if(history.active_revision_id&&history.active_revision_id!==id){const compare=translated('button','compare','secondary');compare.addEventListener('click',()=>task(compare,async()=>{const result=await api('/v1/knowledge/'+id+'/diff/'+history.active_revision_id);out.append(el('pre',result.diff));}));out.append(compare);}const reason=el('textarea');reason.maxLength=1000;reason.rows=2;out.append(field('reason',reason));const actions=el('div','','row');let operations=[];if(draft.status==='pending_review'&&history.items[0].id===id)operations=['approve','reject'];else if(draft.status==='active')operations=['retire'];else if(['retired','superseded'].includes(draft.status))operations=['rollback'];for(const operation of operations){const button=translated('button',operation,operation==='retire'?'danger':'');button.addEventListener('click',()=>task(button,async()=>{if(reason.value.trim().length<3)throw new Error('reasonRequired');if(!confirm(t('confirmReview')+'\n'+draft.document.title))return;const body=['approve','reject'].includes(operation)?{expected_revision:draft.revision,reason:reason.value}:{expected_active_revision_id:history.active_revision_id,reason:reason.value};await api('/v1/knowledge/'+id+'/'+operation,'POST',body);await openRevision(id);await loadPending();notice('saved');}));actions.append(button);}out.append(actions);}

let loginInProgress=false;
$('connect-form').addEventListener('submit',async event=>{
 event.preventDefault();if(loginInProgress)return;
 const supplied=$('token').value.trim();if(!supplied){$('token').focus();return;}
 const button=event.submitter||$('connect-form button[type=submit]')||$('connect-form button');
 loginInProgress=true;button.disabled=true;button.textContent=language==='he'?'מתחבר…':'Signing in…';
 await disconnect();const epoch=authEpoch;token=supplied;$('token').value='';notice('loading');
 try{
  await api('/v1/auth/remember','POST',{});if(epoch!==authEpoch)return;
  token='browser-session';
  let session;
  try{session=await api('/v1/session');}catch(error){if(error.message==='loginFirst')throw new Error('loginCookieBlocked');throw error;}
  if(epoch!==authEpoch)return;
  role=session.role;identityUser=session.user_id;$('identity').textContent=t('connected')+' · '+session.user_id;
  document.querySelectorAll('.reviewer').forEach(n=>n.hidden=role!=='reviewer');
  document.dispatchEvent(new Event('chef-auth-changed'));notice('connected');
  document.dispatchEvent(new Event('chef-login-complete'));
  void restoreInventory();
 }catch(error){
  if(epoch!==authEpoch)return;token='';
  const message=error.message==='loginCookieBlocked'?'החיבור לא נשמר בדפדפן. אפשר עוגיות לאתר ונסה שוב.':error.message==='loginFirst'?'קוד ההתחברות לא התקבל. בדוק שהועתק במלואו ונסה שוב.':error.message==='requestTimeout'?'השרת לא ענה בזמן. אפשר לנסות שוב; ההתחברות לא הושלמה.':'לא ניתן להתחבר כרגע. בדוק את החיבור לרשת ונסה שוב.';
  $('notice').textContent=message;$('notice').className='error';
 }finally{loginInProgress=false;button.disabled=false;button.textContent=t('connect');}
});
$('disconnect').addEventListener('click',()=>void disconnect(true));
$('language').addEventListener('click',()=>{language=language==='he'?'en':'he';localize();});
$('fullscreen').addEventListener('click',()=>task($('fullscreen'),async()=>{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}));
document.querySelectorAll('.tab').forEach(button=>button.addEventListener('click',()=>task(button,async()=>{show(button.dataset.view);if(button.dataset.view==='knowledge')await loadSources();if(button.dataset.view==='review')await loadPending();})));
$('add-item').addEventListener('click',()=>addInventory());
$('refresh-sources').addEventListener('click',()=>task($('refresh-sources'),loadSources));
$('refresh-pending').addEventListener('click',()=>task($('refresh-pending'),loadPending));
$('sync').addEventListener('click',()=>task($('sync'),async()=>{const report=await api('/v1/vault/sync','POST');await loadPending();if(report.errors.length)notice('error',true);else notice('syncResult');}));
$('new-session').addEventListener('click',()=>{if(!stateRevision||confirm(t('newSessionConfirm')))resetCooking();});
$('cook-form').noValidate=true;
$('cook-form').addEventListener('submit',event=>{event.preventDefault();task($('ask'),async()=>{
 if(!$('goal').value.trim()&&$('question').value.trim())$('goal').value=$('question').value.trim().slice(0,500);
 if(!$('cook-form').checkValidity())throw new Error('invalidForm');
 if(!token){$('token').focus();throw new Error('loginFirst');}
 const profile={forbid_meat_dairy:$('kosher').checked,allergies:$('allergies').value.split(',').map(s=>s.trim()).filter(Boolean),experience:'beginner',explanation:'short'};
 const changed=lastProfile&&JSON.stringify(profile)!==JSON.stringify(lastProfile);
 if(changed&&!confirm(t('profileChange'))){notice('cancelled');$('decision').replaceChildren(translated('p','cancelled'));return;}
 if($('external').checked&&!confirm(t('openaiWarning'))){notice('cancelled');$('decision').replaceChildren(translated('p','cancelled'));return;}
 const reports=$('reports').value.split('\n').map(s=>s.trim()).filter(Boolean);
 const body={cooking_id:cookingId,expected_state_revision:stateRevision,message:$('question').value.trim()||t('firstMessage')+$('goal').value.trim(),state:{current_goal:$('goal').value,reports},profile,confirm_profile_change:!!changed,inventory:inventory(),confirmed_conditions:[...reports,...[...document.querySelectorAll('[data-confirm-condition]:checked')].map(n=>n.dataset.confirmCondition)],allow_external_model:$('external').checked};
 const result=await api('/v1/chef/respond','POST',body);stateRevision=result.state_revision;lastProfile=profile;renderDecision(result);notice('received');
});});
const loadCurrent=translated('button','loadSession','secondary');loadCurrent.type='button';$('new-session').parentElement.append(loadCurrent);
loadCurrent.addEventListener('click',()=>task(loadCurrent,async()=>{const result=await api('/v1/cooking/'+cookingId);stateRevision=result.revision;lastProfile=result.state.profile;$('goal').value=result.state.reported_state.current_goal;$('reports').value=(result.state.reported_state.reports||[]).join('\n');$('allergies').value=lastProfile.allergies.join(', ');$('kosher').checked=lastProfile.forbid_meat_dairy;$('inventory').replaceChildren();result.state.inventory.forEach(addInventory);saveInventory();renderDecision(result.decision);notice('saved');}));
disconnect();localize();

Object.assign(words.en,{SOURCE_CONFLICT:'Source changed. Copy your edits, reload, and try again.',INVALID_YAML:'Invalid YAML: check syntax, duplicate keys, aliases and size.',INVALID_SOURCE:'Keep the original four sections; entries must be mappings and recipe_paths a list.',INVALID_REFERENCE:'A recipe refers to a missing ingredient, method or archetype.',ENTRY_EXISTS:'This entry ID already exists. Edit the document to update it.',INVALID_ENTRY:'Choose a section and provide a YAML mapping with an entry ID (except recipe paths).',sourceLoadFirst:'Load the selected source first.',sourceSaveFirst:'Save your document edits before adding an entry.'});
Object.assign(words.he,{SOURCE_CONFLICT:'המקור השתנה. העתק את השינויים וטען מחדש.',INVALID_YAML:'YAML לא תקין: בדוק תחביר, מפתחות כפולים, הפניות וגודל.',INVALID_SOURCE:'יש לשמור על ארבעת המקטעים המקוריים; recipe_paths הוא רשימה ושאר המקטעים הם מפות.',INVALID_REFERENCE:'מתווה מפנה לרכיב, שיטה או משפחת רכיבים חסרים.',ENTRY_EXISTS:'המזהה כבר קיים. לעדכון יש לערוך את המסמך.',INVALID_ENTRY:'בחר מקטע וספק מפה ב־YAML ומזהה רשומה (למעט מתווים).',sourceLoadFirst:'יש לטעון תחילה את המקור שנבחר.',sourceSaveFirst:'שמור את שינויי המסמך לפני הוספת רשומה.'});
