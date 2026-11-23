'use strict';
(() => {
 window.chefGuestDefault=dish=>{const book=localBook(),chosen=book.defaults.find(item=>item.normalized===dish.trim().replace(/\s+/g,' ').toLocaleLowerCase()),row=book.items.find(item=>item.recipe_id===chosen?.recipe_id);return chosen?.version_id?row?.versions.find(version=>version.recipe.id===chosen.version_id)?.recipe:row?.edited_recipe||row?.original;};
 function localBook(){return JSON.parse(localStorage.getItem('chef-personal-recipes-v1')||'{"items":[],"defaults":[]}');}
 async function guestBookWrite(fn){if(navigator.locks?.request)return navigator.locks.request('chef-personal-recipes-v1',fn);return fn();}
 window.chefSaveGuestRecipe=async(recipe,cookingId='')=>guestBookWrite(()=>{const book=localBook();let row=book.items.find(item=>item.recipe_id===recipe.id);if(!row){row={kind:'recipe_library',recipe_id:recipe.id,original:structuredClone(recipe),saved_at:new Date().toISOString(),favorite:false,assessments:[],versions:[],cooking_ids:[],revision:1};book.items.push(row);}if(cookingId&&!row.cooking_ids.includes(cookingId))row.cooking_ids.push(cookingId);localStorage.setItem('chef-personal-recipes-v1',JSON.stringify(book));return row;});
 const view=el('section','','view');view.id='personal-recipes';view.hidden=true;
 const tab=el('button','ספר המתכונים','tab');tab.type='button';tab.dataset.view=view.id;document.querySelector('main>nav').append(tab);
 const status=el('p');status.setAttribute('role','status');const cards=el('div','','cards'),reviewsBox=el('details'),gapsBox=el('details');reviewsBox.id='personal-change-reviews';reviewsBox.append(el('summary','בחירות משינויים בבישול'));gapsBox.id='personal-knowledge-gaps';gapsBox.append(el('summary','מידע חסר בטיוטות'));
 const refresh=el('button','רענן מתכונים','secondary');refresh.type='button';
 const save=el('button','שמור את המתכון הנוכחי');save.type='button';
 view.append(el('h2','ספר המתכונים שלי'),el('p','מתכון שמור, מתכון מועדף וברירת מחדל למנה הם בחירות נפרדות. דירוגים נשמרים עם ההיסטוריה שלהם.'),save,refresh,status,reviewsBox,gapsBox,cards);document.querySelector('main').append(view);
 if(!navigator.locks?.request)view.append(el('p','בדפדפן הזה מומלץ לערוך את ספר המתכונים בלשונית אחת בלבד, כדי למנוע דריסה בין שמירות.'));
 const search=el('input');search.type='search';search.placeholder='חפש מנה גם בשם חלופי או בכתיב שונה';search.setAttribute('aria-label','חיפוש בספר המתכונים');view.insertBefore(search,cards);search.addEventListener('input',draw);
 function normalized(text){return text.normalize('NFKD').replace(/[\u0591-\u05c7]/g,'').toLocaleLowerCase().replace(/[ךםןףץ]/g,c=>({'ך':'כ','ם':'מ','ן':'נ','ף':'פ','ץ':'צ'}[c])).replace(/[^\p{L}\p{N}]+/gu,' ').trim();}
 function near(a,b){if(a===b||b.startsWith(a))return true;if(a.length<4||Math.abs(a.length-b.length)>1)return false;let i=0,j=0,n=0;while(i<a.length&&j<b.length){if(a[i]===b[j]){i++;j++;continue;}if(++n>1)return false;if(a.length>=b.length)i++;if(b.length>=a.length)j++;}return n+(a.length-i)+(b.length-j)<=1;}
 function matches(row){const query=normalized(search.value).split(' ').filter(Boolean);return [row.display_name||'',row.original.title,...(row.aliases||[])].some(name=>{const words=normalized(name).split(' ');return query.every(word=>words.some(candidate=>near(word,candidate)));});}
 let rows=[],defaults=[];
 function guestGapNotes(gapId){
  const legacy=JSON.parse(localStorage.getItem('chef-guest-gap-notes-v1')||'{}');
  if(!legacy||Array.isArray(legacy)||typeof legacy!=='object'||(legacy[gapId]&&!Array.isArray(legacy[gapId])))throw Error('invalid notes');
  const notes=[...(legacy[gapId]||[])];
  for(let index=0;index<localStorage.length;index++){
   const key=localStorage.key(index);if(!key?.startsWith('chef-guest-gap-entry-v1:'))continue;
   const entry=JSON.parse(localStorage.getItem(key));
   if(!entry||typeof entry.gap_id!=='string'||typeof entry.text!=='string')throw Error('invalid note entry');
   if(entry.gap_id===gapId)notes.push(entry.text);
  }
  if(notes.some(item=>typeof item!=='string'))throw Error('invalid notes');
  return notes;
 }
 function loadGuestGaps(epoch){
  const recipe=mentor.state?.recipe_snapshot;
  if(!recipe?.id||!Array.isArray(recipe.steps)){gapsBox.append(el('p','בחר מתכון פעיל כדי לראות את המידע החסר במכשיר הזה.'));return;}
  const ids=recipe.steps.map(step=>step.id);
  if(new Set(ids).size!==ids.length){gapsBox.append(el('p','אי אפשר לבדוק את הטיוטה: מזהי שלבים חוזרים.'));return;}
  const labels={technique:'טכניקה',why:'למה',how:'איך'},gaps=[];
  for(const [index,step] of recipe.steps.entries()){
   for(const field of ['technique','why','how'])if(!(field==='technique'?step.action_type:step[field]))gaps.push({step,index,field});
   for(const [actionIndex,action] of (step.action_explanations||[]).entries())for(const field of ['why','how'])if(!action[field])gaps.push({step,index,field,action,actionIndex});
  }
  gapsBox.replaceChildren(el('summary','מידע חסר במתכון הפעיל ('+gaps.length+')'),el('p','הבדיקה מבוססת על השדות בלבד. המקורות והבטיחות לא נבדקו. הערות אורח נשמרות במכשיר הזה בלבד.'));
  if(!navigator.locks)gapsBox.append(el('p','הדפדפן אינו מתאם עריכות בין כרטיסיות. כדי לא לאבד שינויים, ערוך בכרטיסייה אחת בכל פעם.'));
  const storageKey='chef-guest-gap-notes-v1';
  try{const records=JSON.parse(localStorage.getItem(storageKey)||'{}');if(!records||Array.isArray(records)||typeof records!=='object')throw Error('invalid');}
  catch{gapsBox.append(el('p','לא ניתן לקרוא את ההערות המקומיות. לא יבוצע שינוי בשמירה הקיימת.'));return;}
  function appendGuestGaps(batch){for(const gap of batch){
   const id=JSON.stringify([recipe.id,gap.step.id,gap.field,gap.actionIndex??null]);
   const section=el('section'),list=el('ul');let existing;
   try{existing=guestGapNotes(id);}catch{section.append(el('p','הערות הפער אינן ניתנות לקריאה; השמירה לא תשתנה.'));gapsBox.append(section);continue;}
   section.append(el('h4',(labels[gap.field]||gap.field)+' · שלב '+(gap.index+1)+(gap.action?' · פעולה '+(gap.actionIndex+1)+': '+gap.action.action:'')),el('p',gap.step.text));
   if(!Array.isArray(existing)||existing.some(item=>typeof item!=='string')){section.append(el('p','הערות הפער אינן ניתנות לקריאה; השמירה לא תשתנה.'));gapsBox.append(section);continue;}
   for(const item of existing)list.append(el('li',item));if(existing.length)section.append(el('p','הערות אישיות שלא אומתו:'),list);
   const input=el('textarea');input.maxLength=2000;input.setAttribute('aria-label','הערה פרטית לפער בשלב '+(gap.index+1));
   const saveNote=el('button','שמור הערה במכשיר','secondary'),feedback=el('p');saveNote.type='button';feedback.setAttribute('role','status');
   saveNote.addEventListener('click',async()=>{
    if(epoch!==authEpoch||identityUser)return;const note=input.value.trim();if(!note){feedback.textContent='יש לכתוב הערה לפני השמירה.';return;}
    saveNote.disabled=true;
    try{
     const write=()=>{
      if(epoch!==authEpoch||identityUser)throw Error('identity changed');
      const previous=guestGapNotes(id);if(previous.length>=100)throw Error('full');
      localStorage.setItem('chef-guest-gap-entry-v1:'+(crypto.randomUUID?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('')),JSON.stringify({gap_id:id,text:note}));
      return [...previous,note];
     };
     const locked=!!navigator.locks,updated=locked?await navigator.locks.request(storageKey,write):write();
     if(epoch!==authEpoch||identityUser)return;
     list.replaceChildren(...updated.map(item=>el('li',item)));if(!list.isConnected)section.insertBefore(list,input);input.value='';feedback.textContent='ההערה נשמרה במכשיר בלבד; היא לא אומתה.'+(locked?'':' מומלץ להימנע מעריכה בכמה כרטיסיות בו־זמנית.');
    }catch{if(epoch===authEpoch&&!identityUser)feedback.textContent='ההערה לא נשמרה. הטקסט נשאר כאן כדי שתוכל להעתיק אותו.';}
    finally{saveNote.disabled=false;}
   });
   section.append(input,saveNote,feedback);gapsBox.append(section);
  }}
  let shown=0;const more=el('button','הצג עוד פערים','secondary');more.type='button';
  function showMore(){if(epoch!==authEpoch)return;appendGuestGaps(gaps.slice(shown,shown+30));shown+=30;more.hidden=shown>=gaps.length;}
  more.addEventListener('click',showMore);showMore();gapsBox.append(more);
 }
 async function loadGaps(){
  const epoch=authEpoch;
  gapsBox.replaceChildren(el('summary','מידע חסר בטיוטות'));
  if(!identityUser){loadGuestGaps(epoch);return;}
  try{
   const [result,research]=await Promise.all([api('/v1/recipes/knowledge-gaps'),api('/v1/recipes/knowledge-gaps/research').catch(()=>null)]);
   if(epoch!==authEpoch)return;
   const gaps=result.items,notes=new Map((research?.items||[]).map(item=>[item.gap_id,item]));
   gapsBox.replaceChildren(el('summary','מידע חסר בטיוטות ('+gaps.length+')'),el('p','הבדיקה מסתמכת על שדות המתכון בלבד; הוויקי והמקורות לא נבדקו.'));
   const labels={technique:'טכניקה',why:'למה',how:'איך'};
   function appendOwnerGaps(batch){for(const gap of batch){
    const section=el('section'),record=notes.get(gap.gap_id),list=el('ul');
    section.append(el('h4',(labels[gap.field]||gap.field)+' · '+gap.step_text+(gap.action_text?' · פעולה '+gap.action_index+': '+gap.action_text:'')),el('p',gap.recipes.map(recipe=>recipe.title).join(', ')));
    const kinds={note:'הערה',source_checked:'מקור שלדבריי בדקתי',source_proposed:'מקור מוצע',decision:'החלטה'};
    for(const item of record?.notes||[])list.append(el('li',(kinds[item.kind]||kinds.note)+': '+item.text));
    if(record?.notes?.length)section.append(el('p','הערות פרטיות שלא אומתו:'),list);
    if(record?.proposals?.length){const proposals=el('details');proposals.append(el('summary','הצעות שממתינות לבדיקה ('+record.proposals.length+')'));for(const [proposalIndex,proposal] of record.proposals.entries()){proposals.append(el('p',proposal.text+' · מקור: '+proposal.source_title+' · '+proposal.source_reference+' · גרסה '+proposal.revision_number+' · מזהה תוכן '+proposal.content_hash+' · לא אומת'));if(['why','how'].includes(proposal.field))for(const linked of proposal.recipes||[]){const row=rows.find(item=>item.recipe_id===linked.recipe_id);if(!row)continue;const apply=el('button','צור גרסה אישית עם ההצעה: '+linked.title,'secondary'),feedback=el('p');apply.type='button';feedback.setAttribute('role','status');apply.addEventListener('click',async()=>{apply.disabled=true;try{await api('/v1/recipes/knowledge-gaps/apply-proposal','POST',{gap_id:gap.gap_id,proposal_index:proposalIndex,recipe_id:linked.recipe_id,expected_research_revision:notes.get(gap.gap_id).revision,expected_recipe_revision:row.revision});if(epoch!==authEpoch)return;feedback.textContent='נוצרה גרסה אישית עם הצעה שלא אומתה. המקור וברירת המחדל לא שונו.';await load();}catch{if(epoch===authEpoch)feedback.textContent='לא נוצרה גרסה. המקור, הפער או המתכון השתנו; רענן ובדוק שוב.';}finally{apply.disabled=false;}});proposals.append(apply,feedback);}}section.append(proposals);}
    if(record?.searches?.length){const history=el('details');history.append(el('summary','חיפושים קודמים ('+record.searches.length+')'));for(const search of record.searches)history.append(el('p',search.searched_at+' · '+search.query+' · '+search.returned_count+' תוצאות אישיות · ויקי משותף: '+(search.shared_wiki?.status==='OK'?'נבדק': 'לא זמין או לא נבדק')));section.append(history);}
    if(!research){section.append(el('p','לא ניתן לטעון הערות מחקר כרגע.'));gapsBox.append(section);continue;}
    const input=el('textarea');input.maxLength=2000;input.setAttribute('aria-label','הערת מחקר לפער '+gap.step_text);input.placeholder='תעד מה לבדוק או מה כבר בדקת';
    const kind=el('select');kind.setAttribute('aria-label','סוג רישום המחקר');for(const [value,label] of Object.entries(kinds)){const option=el('option',label);option.value=value;kind.append(option);}
    const saveNote=el('button','שמור הערה פרטית','secondary'),feedback=el('p');saveNote.type='button';feedback.setAttribute('role','status');
    saveNote.addEventListener('click',async()=>{
     const note=input.value.trim();if(!note){feedback.textContent='יש לכתוב הערה לפני השמירה.';return;}
     saveNote.disabled=true;
     try{
      if(research.truncated&&!notes.has(gap.gap_id)){
       const existing=(await api('/v1/recipes/knowledge-gaps/research/'+gap.gap_id)).item;
       if(epoch!==authEpoch)return;
       if(existing){notes.set(gap.gap_id,existing);for(const item of existing.notes||[])list.append(el('li',(kinds[item.kind]||kinds.note)+': '+item.text));}
      }
      const saved=await api('/v1/recipes/knowledge-gaps/research','POST',{gap_id:gap.gap_id,note,kind:kind.value,expected_revision:notes.get(gap.gap_id)?.revision||0});
      if(epoch!==authEpoch)return;
      notes.set(gap.gap_id,saved);list.append(el('li',kinds[kind.value]+': '+note));if(!list.isConnected)section.insertBefore(list,input);input.value='';feedback.textContent='ההערה נשמרה באופן פרטי; היא לא אומתה.';
     }catch(error){if(epoch===authEpoch)feedback.textContent='ההערה לא נשמרה. אפשר להעתיק אותה, לרענן ולנסות שוב.';}
     finally{saveNote.disabled=false;}
    });
    const candidates=el('div'),find=el('button','חפש בידע האישי הפעיל','secondary');find.type='button';
    find.addEventListener('click',async()=>{
     find.disabled=true;candidates.replaceChildren(el('p','מחפש במאגר האישי…'));
     try{
      if(research.truncated&&!notes.has(gap.gap_id)){
       const existing=(await api('/v1/recipes/knowledge-gaps/research/'+gap.gap_id)).item;
       if(epoch!==authEpoch)return;
       if(existing){notes.set(gap.gap_id,existing);for(const item of existing.notes||[])list.append(el('li',(kinds[item.kind]||kinds.note)+': '+item.text));if(!list.isConnected)section.insertBefore(list,input);}
      }
      const result=await api('/v1/recipes/knowledge-gaps/search','POST',{gap_id:gap.gap_id,expected_revision:notes.get(gap.gap_id)?.revision||0});if(epoch!==authEpoch)return;
      notes.set(gap.gap_id,{...(notes.get(gap.gap_id)||{notes:[]}),revision:result.research_revision});
      candidates.replaceChildren(el('p','אלה הצעות לפי דמיון בלבד. התאמה למתכון ובטיחות לא אומתו.'));
      const wiki=result.shared_wiki;if(!wiki||wiki.status!=='OK')candidates.append(el('p','הוויקי לא נבדק: הקטלוג או הגישה אינם זמינים. אין בכך הוכחה שלא קיים מקור.'));else{candidates.append(el('h5','מקורות משותפים מהוויקי'),el('p','רק רשומות משותפות מאושרות עם מקור מאומת. התאמתן למתכון ובטיחותן לא נבדקו.'));if(!wiki.items.length)candidates.append(el('p','לא נמצאו התאמות בקטלוג המשותף שנבדק.'));for(const item of wiki.items){const shared=el('article');shared.append(el('h5',item.title),el('p',item.text),el('p','דף: '+item.note_path+' · מקור: '+item.source_path+' · טביעת מקור: '+item.source_sha256));candidates.append(shared);}}
      if(!result.items.length)candidates.append(el('p','לא נמצאו הצעות במאגר האישי הפעיל.'));
      for(const item of result.items){const article=el('article');article.append(el('h5',item.title),el('p',item.principle),el('p','תנאי תחולה: '+(item.conditions.join(' · ')||'לא צוינו')),el('p','חריגים: '+(item.exceptions.join(' · ')||'לא צוינו')),el('p','הערות בטיחות במקור: '+(item.safety_notes.join(' · ')||'לא צוינו')),el('p','רכיבים נדרשים: '+(item.required_ingredients.join(' · ')||'לא צוינו')),el('p','מקור: '+item.source_title+' · '+item.source_reference+' · גרסה '+item.revision_number));
       const suggestion=el('textarea');suggestion.maxLength=1000;suggestion.setAttribute('aria-label','הצעה להסבר '+item.title);suggestion.placeholder='כתוב הצעה לבדיקה לפי המקור';const propose=el('button','שמור הצעה לבדיקה','secondary'),proposalStatus=el('p');propose.type='button';const prefill=el('button','טיוטה מן המקור','secondary');prefill.type='button';prefill.addEventListener('click',()=>{suggestion.value=(item.principle||'').slice(0,1000);});article.append(prefill);proposalStatus.setAttribute('role','status');propose.addEventListener('click',async()=>{const text=suggestion.value.trim();if(!text){proposalStatus.textContent='יש לכתוב הצעה לפני השמירה.';return;}propose.disabled=true;try{const saved=await api('/v1/recipes/knowledge-gaps/proposals','POST',{gap_id:gap.gap_id,source_id:item.source_id,revision_id:item.revision_id,knowledge_id:item.knowledge_id,content_hash:item.content_hash,text,expected_revision:notes.get(gap.gap_id)?.revision||0});if(epoch!==authEpoch)return;notes.set(gap.gap_id,{...(notes.get(gap.gap_id)||{}),revision:saved.revision});proposalStatus.textContent='ההצעה נשמרה לבדיקה בלבד; היא אינה הוראת בישול ולא אומתה לבטיחות.';suggestion.value='';}catch{if(epoch===authEpoch)proposalStatus.textContent='ההצעה לא נשמרה. ייתכן שהמקור או רישום המחקר השתנו; חפש שוב.';}finally{propose.disabled=false;}});article.append(suggestion,propose,proposalStatus);candidates.append(article);}
     }catch{if(epoch===authEpoch)candidates.replaceChildren(el('p','החיפוש לא הושלם; אין בכך הוכחה שאין מקור מתאים.'));}
     finally{find.disabled=false;}
    });
    section.append(kind,input,saveNote,feedback,find,candidates);gapsBox.append(section);
   }}
   let shown=0;const more=el('button','הצג עוד פערים','secondary');more.type='button';
   function showMore(){if(epoch!==authEpoch)return;appendOwnerGaps(gaps.slice(shown,shown+30));shown+=30;more.hidden=shown>=gaps.length;}
   more.addEventListener('click',showMore);showMore();gapsBox.append(more);
   if(research){
    const current=new Set(gaps.map(gap=>gap.gap_id));
    const past=research.items.filter(item=>!current.has(item.gap_id));
    if(past.length){
     const history=el('details');history.append(el('summary','רישומי מחקר שאינם ברשימת הטיוטות הנוכחית ('+past.length+')'),el('p','היעדר פער מהרשימה אינו מוכיח שהוא נפתר או שהבטיחות נבדקה.'));
     for(const item of past){history.append(el('h4',(labels[item.field]||item.field||'פער')+' · '+(item.step_text||'שלב לא זמין')+(item.action_text?' · פעולה '+item.action_index+': '+item.action_text:'')));for(const note of item.notes||[])history.append(el('p',note.text));for(const search of item.searches||[])history.append(el('p',search.searched_at+' · '+search.query+' · '+search.returned_count+' תוצאות שהוחזרו'));}
     gapsBox.append(history);
    }
   }
   if(result.unassessed_drafts)gapsBox.append(el('p',result.unassessed_drafts+' טיוטות לא ניתנות לבדיקה עד שיתוקנו.'));
   if(result.truncated)gapsBox.append(el('p','הבדיקה כוללת את 100 הטיוטות האחרונות בלבד.'));
   if(research?.truncated)gapsBox.append(el('p','הערות המחקר מוצגות עבור עד 100 פערים אחרונים.'));
  }catch{if(epoch===authEpoch)gapsBox.append(el('p','לא ניתן לטעון את הרשימה כרגע.'));}
 }
 async function prepare(recipe){const state=await coachCommand('start_custom',{dish_title:recipe.title,ingredients:recipe.ingredients,assistant_provider:'rules'});if(!state)return;const result=await coachCommand('attach_recipe',{recipe_snapshot:recipe});if(result){show('cook');$('mode-live')?.click();}}
 async function saveVersion(row,ingredientsText,stepsText,editCurrent=false){const ingredients=ingredientsText.split('\n').map(x=>x.trim()).filter(Boolean),texts=stepsText.split(/\n\s*\n/).map(x=>x.trim()).filter(Boolean);if(!texts.length||texts.length>30||ingredients.length>100||texts.some(text=>text.length>1000))throw new Error('נדרשים בין שלב אחד ל־30 שלבים ועד 100 רכיבים.');const id=editCurrent?row.recipe_id:'personal_'+(crypto.randomUUID?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('')),snapshot=structuredClone(editCurrent?(row.edited_recipe||row.original):row.original);snapshot.id=id;if(!editCurrent)snapshot.title=(row.original.title+' — גרסה אישית').slice(0,200);const sameIngredients=JSON.stringify(snapshot.ingredients)===JSON.stringify(ingredients),originalSteps=snapshot.steps;
 const sameSteps=originalSteps.length===texts.length&&texts.every((text,i)=>originalSteps[i].text===text);
 snapshot.ingredients=ingredients;if(!sameIngredients)snapshot.ingredient_details=[];
 snapshot.steps=texts.map((text,i)=>sameIngredients&&sameSteps?{...originalSteps[i],id:id+'_s'+i}:{id:id+'_s'+i,text});snapshot.acquisition='pasted';const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify({original:row.recipe_id,ingredients,texts})));snapshot.source_sha256=[...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,'0')).join('');await mutate({action:editCurrent?'edit':'version',recipe_id:row.recipe_id,recipe:snapshot,note:'עריכה אישית על בסיס המקור',expected_revision:row.revision});}
 async function mutate(body){if(identityUser){const result=await api('/v1/recipes/library','POST',body);await load();return result;}if(body.action==='save'){await window.chefSaveGuestRecipe(body.recipe);await load();return;}await guestBookWrite(()=>{const book=localBook(),row=book.items.find(item=>item.recipe_id===body.recipe_id);if(!row||row.revision!==body.expected_revision)throw new Error('המתכון השתנה. רענן ונסה שוב.');if(body.action==='edit'){row.edit_history=[...(row.edit_history||[]),{recipe:structuredClone(row.edited_recipe||row.original),at:new Date().toISOString()}];row.edited_recipe=body.recipe;}if(body.action==='metadata'){if(!body.display_name.trim())throw new Error('יש למלא שם מנה.');row.display_name=body.display_name.trim();row.aliases=body.aliases;}if(body.action==='version'){if(body.recipe.id===row.recipe_id||row.versions.some(version=>version.recipe.id===body.recipe.id))throw new Error('מזהה הגרסה כבר קיים.');row.versions.push({recipe:body.recipe,note:body.note,based_on_original_id:row.original.id,at:new Date().toISOString()});}if(body.action==='favorite')row.favorite=body.favorite;if(body.action==='assess')row.assessments.push({score:body.score,cook_again:body.cook_again,note:body.note,cooking_id:body.cooking_id,at:new Date().toISOString()});if(body.action==='default'){if(!body.dish.trim())throw new Error('בחר שם מנה.');row.default_dish=body.dish.trim();const normalized=body.dish.trim().replace(/\s+/g,' ').toLocaleLowerCase();book.defaults=book.defaults.filter(item=>item.normalized!==normalized);book.defaults.push({dish:body.dish,normalized,recipe_id:row.recipe_id,version_id:body.version_id||''});}row.revision++;localStorage.setItem('chef-personal-recipes-v1',JSON.stringify(book));});await load();}
 async function load(){const epoch=authEpoch;cards.replaceChildren();try{const data=identityUser?await api('/v1/recipes/library'):localBook();if(epoch!==authEpoch)return;rows=data.items;defaults=data.defaults;draw();try{const reviews=identityUser?(await api('/v1/recipes/change-reviews')).items:JSON.parse(localStorage.getItem('chef-change-reviews-guest-v1')||'[]');if(epoch!==authEpoch)return;reviewsBox.replaceChildren(el('summary','בחירות משינויים בבישול ('+reviews.length+')'));for(const review of reviews){const title=rows.find(row=>row.recipe_id===review.recipe_id)?.original.title||'מתכון אישי';reviewsBox.append(el('h4',title));for(const change of review.changes||[]){const label={one_time:'תיעוד חד פעמי',personal:'רעיון אישי',shared_proposal:'הצעה פרטית שלא פורסמה'}[change.disposition]||'בחירה';const value=typeof change.after==='string'?change.after:Array.isArray(change.after)?change.after.map(item=>typeof item==='string'?item:item.instruction).join(' · '):'פרטי המנה עודכנו';const before=typeof change.before==='string'&&change.before.trim()?change.before.trim()+' ← ':'';const line=el('p',label+': '+before+value);reviewsBox.append(line);if(change.disposition==='personal'){const draft=el('button','הוסף לטיוטת גרסה אישית','secondary');draft.type='button';draft.addEventListener('click',()=>draftReportedChange(review.recipe_id,change));reviewsBox.append(draft);}}}}catch{reviewsBox.replaceChildren(el('summary','בחירות משינויים בבישול'),el('p','לא ניתן לטעון את הבחירות כרגע.'));}}catch{status.textContent='לא ניתן לטעון את ספר המתכונים כרגע.';}}
 function draw(){cards.replaceChildren();status.textContent=rows.length+' מתכונים שמורים.'+(identityUser?' בחשבון שלך.':' במכשיר הזה בלבד.');for(const row of rows.filter(matches)){
  const card=el('article','','card'),recipe={...(row.edited_recipe||row.original),title:row.display_name||row.original.title};card.dataset.recipeId=row.recipe_id;card.append(el('h3',recipe.title));
  const name=el('input');name.value=recipe.title;name.maxLength=200;name.setAttribute('aria-label','שם המנה');
  const aliases=el('input');aliases.value=(row.aliases||[]).join(', ');aliases.maxLength=6000;aliases.setAttribute('aria-label','שמות חלופיים למנה');aliases.placeholder='למשל: כנפי הודו, כנפיים הודו';
  const saveNames=el('button','שמור שם ושמות חלופיים','secondary');saveNames.type='button';saveNames.addEventListener('click',()=>void run(()=>mutate({action:'metadata',recipe_id:row.recipe_id,display_name:name.value,aliases:aliases.value.split(',').map(x=>x.trim()).filter(Boolean),expected_revision:row.revision})));card.append(el('label','שם המנה'),name,el('label','שמות חלופיים לחיפוש — הפרד בפסיקים'),aliases,saveNames);
  const rating=row.assessments.at(-1);card.append(el('p',(rating?'דירוג אחרון: '+rating.score+' מתוך 5':'טרם דורג')+' · '+row.cooking_ids.length+' בישולים שתועדו'));
  const defaultNames=defaults.filter(item=>item.recipe_id===row.recipe_id).map(item=>item.dish);if(defaultNames.length)card.append(el('p','ברירת מחדל עבור: '+defaultNames.join(', ')));
  const preview=el('details');preview.append(el('summary','המתכון המקורי והגרסאות'));const list=el('ul');for(const item of recipe.ingredients)list.append(el('li',item));preview.append(list);for(const [i,step] of recipe.steps.entries())preview.append(el('p',(i+1)+'. '+step.text));if(recipe.url){const link=el('a','מקור המתכון');link.href=recipe.url;link.target='_blank';link.rel='noopener noreferrer';preview.append(link);}for(const assessment of row.assessments)preview.append(el('small',assessment.at+' · '+assessment.score+'/5 · '+assessment.note));for(const version of row.versions)preview.append(el('small','גרסה אישית: '+version.at+' · '+version.note));card.append(preview);
  const use=el('button','להכין שוב');use.type='button';use.addEventListener('click',()=>void run(()=>prepare(recipe)));
  const favorite=el('button',row.favorite?'הסר ממועדפים':'סמן כמועדף','secondary');favorite.type='button';favorite.addEventListener('click',()=>void run(()=>mutate({action:'favorite',recipe_id:row.recipe_id,favorite:!row.favorite,expected_revision:row.revision})));
  const score=el('select');score.setAttribute('aria-label','דירוג '+recipe.title);for(let i=0;i<=5;i++){const option=el('option',i+' מתוך 5');option.value=String(i);score.append(option);}score.value=String(rating?.score??5);
  const again=el('select');again.setAttribute('aria-label','האם להכין שוב '+recipe.title);for(const [value,text] of [['','טרם החלטתי אם להכין שוב'],['yes','אכין שוב'],['no','לא אכין שוב']]){const option=el('option',text);option.value=value;again.append(option);}
  const note=el('input');note.placeholder='איך יצא?';note.maxLength=2000;note.setAttribute('aria-label','הערכה '+recipe.title);
  const assess=el('button','שמור הערכה','secondary');assess.type='button';assess.addEventListener('click',()=>void run(()=>mutate({action:'assess',recipe_id:row.recipe_id,score:Number(score.value),cook_again:again.value?again.value==='yes':null,note:note.value,cooking_id:mentor.state?.recipe_snapshot?.id===row.recipe_id?mentor.state.id:'',expected_revision:row.revision})));
  const dish=el('input');dish.placeholder='שם המנה לברירת המחדל';dish.maxLength=200;dish.value=defaultNames[0]||row.default_dish||recipe.title;dish.setAttribute('aria-label','מנה לברירת מחדל '+recipe.title);
  const choose=el('button','קבע כברירת מחדל למנה','secondary');choose.type='button';choose.addEventListener('click',()=>void run(()=>mutate({action:'default',recipe_id:row.recipe_id,dish:dish.value,expected_revision:row.revision})));
  const contentEdit=el('details','','recipe-content-editor');contentEdit.append(el('summary','ערוך את המתכון'));
  const contentIngredients=el('textarea');contentIngredients.value=recipe.ingredients.join('\n');contentIngredients.maxLength=20000;contentIngredients.setAttribute('aria-label','רכיבי המתכון');
  const contentSteps=el('textarea');contentSteps.value=recipe.steps.map(step=>step.text).join('\n\n');contentSteps.maxLength=30000;contentSteps.setAttribute('aria-label','שלבי הכנה');
  const contentSave=el('button','שמור שינויים במתכון');contentSave.type='button';contentSave.addEventListener('click',()=>void run(()=>saveVersion(row,contentIngredients.value,contentSteps.value,true)));
  const cancelEdit=el('button','ביטול','secondary');cancelEdit.type='button';cancelEdit.addEventListener('click',()=>{contentIngredients.value=recipe.ingredients.join('\n');contentSteps.value=recipe.steps.map(step=>step.text).join('\n\n');contentEdit.open=false;});
  contentEdit.append(el('p','רכיב בכל שורה. הפרד בין שלבי ההכנה בשורה ריקה. המקור נשמר בנפרד.'),el('label','רכיבים וכמויות'),contentIngredients,el('label','שלבי הכנה'),contentSteps,contentSave,cancelEdit);card.append(contentEdit);
  const edit=el('details','','personal-version-editor');edit.append(el('summary','צור גרסה אישית מהמקור'));const ingredientEdit=el('textarea');ingredientEdit.value=row.original.ingredients.join('\n');ingredientEdit.maxLength=20000;ingredientEdit.setAttribute('aria-label','רכיבים לגרסה אישית של '+recipe.title);const stepEdit=el('textarea');stepEdit.value=row.original.steps.map(step=>step.text).join('\n\n');stepEdit.maxLength=30000;stepEdit.setAttribute('aria-label','שלבים לגרסה אישית של '+recipe.title);const versionSave=el('button','שמור כגרסה אישית','secondary');versionSave.type='button';versionSave.addEventListener('click',()=>void run(()=>saveVersion(row,ingredientEdit.value,stepEdit.value)));edit.append(el('p','העריכה מתחילה תמיד מהמקור. רכיב בכל שורה ושלבים מופרדים בשורה ריקה. המקור נשמר.'),ingredientEdit,stepEdit,versionSave);
  if(row.edited_recipe){const original=el('details');original.append(el('summary','המתכון המקורי לפני העריכה'));for(const item of row.original.ingredients)original.append(el('p',item));for(const step of row.original.steps)original.append(el('p',step.text));preview.append(original);}for(const version of row.versions){const useVersion=el('button','הכן גרסה אישית מתאריך '+version.at,'secondary');useVersion.type='button';useVersion.addEventListener('click',()=>void run(()=>prepare(version.recipe)));const defaultVersion=el('button','קבע גרסה זו כברירת מחדל למנה','secondary');defaultVersion.type='button';defaultVersion.addEventListener('click',()=>void run(()=>mutate({action:'default',recipe_id:row.recipe_id,version_id:version.recipe.id,dish:dish.value,expected_revision:row.revision})));preview.append(useVersion,defaultVersion);}
  if(row.edit_history?.length){const history=el('details');history.append(el('summary','היסטוריית עריכות ושחזור'));for(const entry of [...row.edit_history].reverse()){if(!entry.recipe||entry.recipe.id!==row.recipe_id)continue;const previous=el('details');previous.append(el('summary','גרסה קודמת · '+entry.at));for(const item of entry.recipe.ingredients||[])previous.append(el('p',item));for(const [i,step] of (entry.recipe.steps||[]).entries())previous.append(el('p',(i+1)+'. '+step.text));const restore=el('button','שחזר גרסה זו למתכון האישי','secondary');restore.type='button';restore.addEventListener('click',()=>void run(()=>mutate({action:'edit',recipe_id:row.recipe_id,recipe:structuredClone(entry.recipe),expected_revision:row.revision})));previous.append(restore);history.append(previous);}card.append(history);}
  card.append(use,favorite,score,again,note,assess,dish,choose,edit);cards.append(card);
 }}
 function draftReportedChange(recipeId,change){
  let card=[...cards.querySelectorAll('article')].find(item=>item.dataset.recipeId===recipeId);
  if(!card&&search.value){search.value='';draw();card=[...cards.querySelectorAll('article')].find(item=>item.dataset.recipeId===recipeId);}
  const editor=card?.querySelector('.personal-version-editor'),input=editor?.querySelector('textarea');
  if(!input){status.textContent='יש לשמור את המתכון בספר לפני יצירת גרסה אישית.';return;}
  editor.open=true;editor.scrollIntoView({block:'nearest'});
  const before=typeof change.before==='string'?change.before.trim():'',after=typeof change.after==='string'?change.after.trim():'';
  const lines=input.value.split('\n');
  if(change.kind==='ingredient_added'&&after&&!lines.some(line=>line.trim()===after)){
   input.value=[...lines.filter(line=>line.trim()),after].join('\n');
  }else if(['quantity','substitution'].includes(change.kind)&&before&&after){
   const matches=lines.map((line,index)=>line.trim()===before?index:-1).filter(index=>index>=0);
   if(matches.length!==1){status.textContent='לא נמצאה התאמה יחידה לרכיב המקורי. ערוך את הגרסה ידנית ובדוק אותה.';return;}
   lines[matches[0]]=after;input.value=lines.join('\n');
  }else{status.textContent='השינוי דורש עריכה ידנית בגרסה האישית. שום דבר לא נשמר עדיין.';return;}
  status.textContent='השינוי הוכנס לטיוטת העריכה בלבד. בדוק את המתכון ולחץ על שמירת גרסה אישית אם הוא מתאים.';
 }
 async function run(fn){try{await fn();status.textContent+=' ✓ השינויים נשמרו.';}catch(error){status.textContent=error.message||'העדכון לא נשמר.';}}
 save.addEventListener('click',()=>void run(async()=>{const recipe=mentor.state?.recipe_snapshot;if(!recipe){status.textContent='בחר מתכון לפני שמירה.';return;}await mutate({action:'save',recipe});}));
 tab.addEventListener('click',()=>{show(view.id);void load();void loadGaps();});refresh.addEventListener('click',()=>{void load();void loadGaps();});document.addEventListener('chef-auth-changed',()=>{rows=[];defaults=[];cards.replaceChildren();reviewsBox.replaceChildren(el('summary','בחירות משינויים בבישול'));gapsBox.replaceChildren(el('summary','מידע חסר בטיוטות'));if(!view.hidden){void load();void loadGaps();}});
})();
