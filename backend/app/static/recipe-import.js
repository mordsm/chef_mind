'use strict';
// A user reviews the source snapshot before adopting its instructions.
(() => {
 let lastPromptJourney=null;
 function copiedRecipeText(html){
   const template=document.createElement('template');template.innerHTML=html;
   template.content.querySelectorAll('script,style,noscript,button,input,select,textarea,img,svg,iframe,object,embed,meta,link,title').forEach(node=>node.remove());
   const inline=node=>node.nodeType===Node.TEXT_NODE?node.textContent:[...node.childNodes].map(inline).join(' ');
   const blocks=new Set(['DIV','P','SECTION','ARTICLE','H1','H2','H3','H4','UL','OL','TABLE','TBODY']);
   function read(node){
     if(node.nodeType===Node.TEXT_NODE)return node.textContent;
     if(node.nodeName==='BR')return '\n';
     if(['LI','TR'].includes(node.nodeName))return '\n'+inline(node)+'\n';
     const content=[...node.childNodes].map(read).join(' ');
     return blocks.has(node.nodeName)?'\n'+content+'\n':content;
   }
   return read(template.content).split('\n').map(line=>line.replace(/\s+/g,' ').replace(/(\d)\s*\/\s*(\d)/g,'$1/$2').trim()).filter(Boolean).join('\n');
 }
 function guestDraftHistory(){
  const items=JSON.parse(localStorage.getItem('chef-guest-draft-history-v1')||'[]');if(!Array.isArray(items))throw Error('invalid history');
  for(let i=0;i<localStorage.length;i++){const key=localStorage.key(i);if(key?.startsWith('chef-guest-draft-entry-v1:'))items.push(JSON.parse(localStorage.getItem(key)));}
  if(items.some(item=>!item?.recipe?.id))throw Error('invalid history entry');return items;
 }
 function recipeContext(){const state=mentor.state,recipe=state?.recipe_snapshot;const current=selectedStep();return {type:'chef-recipe-context',recipe:recipe||null,defaults:recipe?null:state?.intake_guidance?.defaults||null,step_id:current?.id||'',legacy_timer:state&&(state.timer_deadline||state.paused_remaining!==null)?{deadline:state.timer_deadline,paused:state.status==='paused',remaining:state.paused_remaining}:null};}
 function sendContext(){const frame=window.chefReportFrame;if(frame)frame.contentWindow.postMessage(recipeContext(),location.origin);}
 function renderRecipeImport(){
   const state=mentor.state,source=$('intake-source');if(!source||!state)return;
   source.querySelector('summary').textContent=state.recipe_snapshot?'החלף את המתכון השמור':'צרף מתכון שבחרתי';
   $('export-cooking-note')?.remove();
   const exportNote=actionButton('export-cooking-note',identityUser?'שמור פתק באובסידיאן':'הורד פתק לאובסידיאן',async()=>{exportNote.disabled=true;try{if(identityUser){const result=await api('/v1/coach/obsidian-export','POST',{action:'ask',journey_id:state.id});exportStatus.textContent='הפתק נשמר בכספת אובסידיאן: '+result.relative_path;}else{const recipe=state.recipe_snapshot;const markdown='# '+state.dish_title+'\n\n'+(recipe?.url||'')+'\n\n'+(recipe?.ingredients||state.ingredients).map(x=>'- '+x).join('\n')+'\n\n'+state.custom_steps.map((step,i)=>`${i+1}. ${step.instruction}`).join('\n\n')+'\n\n'+(state.assistant_history||[]).map(message=>message.content).join('\n\n');const url=URL.createObjectURL(new Blob([markdown],{type:'text/markdown;charset=utf-8'})),link=el('a');link.href=url;link.download='chef-recipe.md';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);exportStatus.textContent='הפתק הורד כקובץ Markdown. אפשר להעביר אותו לכספת אובסידיאן.';}}catch{exportStatus.textContent='הפתק לא נשמר. בדוק חיבור ונסה שוב.';}finally{exportNote.disabled=false;}});
   const exportStatus=el('p');exportStatus.setAttribute('role','status');const exportBox=el('section');exportBox.append(exportNote,exportStatus);($('cooking-live-stage')||source).append(exportBox);
   const explanation=source.querySelector('p');if(explanation)explanation.textContent='הדבק מתכון לדוגמה עם מצרכים ואופן הכנה, או צרף קישור. אציג רכיבים, כמויות שנמצאו, ציוד ושלבים לבדיקה. מידע שלא מופיע במקור לא יושלם בניחוש. השמירה היא טיוטה אישית ואינה אישור בטיחות או הפעלה במאגר הידע.';
   const text=$('intake-recipe_text');if(text){text.maxLength=20000;text.placeholder='הדבק מצרכים ואופן הכנה. רשימות וטבלאות מהאתר יישמרו לפי השורות.';text.addEventListener('paste',event=>{
     const html=event.clipboardData?.getData('text/html');if(!html||html.length>500000)return;
     const pasted=copiedRecipeText(html);if(!pasted)return;
     event.preventDefault();if(text.value.length-(text.selectionEnd-text.selectionStart)+pasted.length>text.maxLength){const status=$('recipe-import-status');if(status)status.textContent='הטקסט ארוך מדי. העתק רק את המצרכים והוראות ההכנה; ההדבקה לא שינתה את הטקסט הקיים.';return;}text.setRangeText(pasted,text.selectionStart,text.selectionEnd,'end');text.dispatchEvent(new Event('input',{bubbles:true}));
   });}
   const textLabel=source.querySelector('label[for="intake-recipe_text"]');if(textLabel)textLabel.textContent='המתכון לדוגמה — מצרכים ואופן הכנה';
   const urlInput=$('intake-recipe_url'),urlLabel=source.querySelector('label[for="intake-recipe_url"]');
   const modeLabel=el('label','מאיפה לקלוט?'),mode=el('select');mode.id='recipe-import-mode';mode.setAttribute('aria-label','מקור המתכון לקליטה');
   for(const [value,label] of [['url','מהקישור למתכון'],['text','מהטקסט שהדבקתי']]){const option=el('option',label);option.value=value;mode.append(option);}mode.value=urlInput.value.trim()?'url':'text';modeLabel.append(mode);source.append(modeLabel);
   urlInput.addEventListener('input',()=>{if(urlInput.value.trim())mode.value='url';});text.addEventListener('input',()=>{if(text.value.trim())mode.value='text';});
   const discovery=state.intake_guidance?.discovery;
   if(discovery){
     if(discovery.safety_warning){const warning=el('p',discovery.safety_warning);warning.id='recipe-safety-warning';warning.setAttribute('role','alert');source.before(warning);}
     const search=el('a','אין לי מתכון — חפש דוגמה למנה ברשת');search.className='recipe-discovery-link';search.href=discovery.search_url;search.target='_blank';search.rel='noopener noreferrer';source.append(search);
     const books=el('a','חיפוש בקטלוג הספרים Google Books');books.href=discovery.book_search_url;books.target='_blank';books.rel='noopener noreferrer';source.append(el('br'),books,el('p','הקישורים פותחים חיפוש חיצוני. תוצאות לא נקראות או מאושרות אוטומטית.'));
     for(const item of discovery.reading||[]){const link=el('a',item.title);link.href=item.url;link.target='_blank';link.rel='noopener noreferrer';const catalog=el('a','רשומת המתכון באינדקס הספרים');catalog.href=item.catalog_url;catalog.target='_blank';catalog.rel='noopener noreferrer';source.append(link,el('p',item.scope),catalog);}
   }
   const titleLabel=el('label','שם המתכון החדש');const titleInput=el('input');titleInput.id='import-recipe-title';titleInput.value=state.recipe_snapshot?.title||state.dish_title;titleInput.maxLength=200;titleLabel.append(titleInput);source.append(titleLabel);
   const button=actionButton('import-selected-recipe','קלוט מתכון מקישור / מהוראות שהדבקתי',async()=>{
     const status=$('recipe-import-status');button.disabled=true;status.textContent='קורא את המתכון…';$('recipe-import-preview').replaceChildren();
     try{
       const response=await fetch('/v1/coach/recipe-import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:urlInput.value.trim(),text:text.value.trim(),title:titleInput.value.trim()||state.dish_title,mode:mode.value})});
       const recipe=await response.json();if(!response.ok)throw new Error(recipe.message||'לא ניתן לקלוט את המתכון. אפשר להדביק את הוראות ההכנה.');
       const preview=$('recipe-import-preview');preview.replaceChildren(el('h4',recipe.title),el('p',`${recipe.steps.length} שלבי הכנה נקלטו. בדוק שהם שייכים למתכון שבחרת.`));
       const heading=$('unknown-dish-title');if(heading)heading.textContent='המתכון נקלט — בדוק ואשר את ההוספה לפעולות';
       source.querySelectorAll('.recipe-discovery-link').forEach(link=>link.hidden=true);
       preview.append(el('h4','רכיבים וכמויות כפי שנמצאו במקור'));const ingredients=el('ul');for(const item of recipe.ingredient_details||[])ingredients.append(el('li',item.raw+(item.quantity==='UNKNOWN'?' — הכמות לא זוהתה':'')));preview.append(ingredients,el('p','ציוד שצוין: '+((recipe.equipment||[]).join(', ')||'לא זוהה')));
       for(const gap of recipe.missing_details||[])preview.append(el('p',gap));
       try{const coverage=await publicApi('/v1/coach/recipe-coverage',recipe);const info=el('details');info.id='recipe-coverage-review';info.append(el('summary',coverage.gaps.length?'מידע להכנה שטרם הושלם ('+coverage.gaps.length+' שלבים)':'בדיקת שדות ההדרכה'),el('p','הבדיקה בוחנת רק את השדות במתכון שנקלט. הוויקי והמקורות עדיין לא נבדקו, ובטיחות המזון לא אומתה.'));const labels={technique:'טכניקה',why:'למה',how:'איך'};for(const gap of coverage.gaps)info.append(el('p','שלב '+gap.step_number+': חסר '+gap.missing.map(item=>labels[item]).join(', ')));for(const gap of coverage.action_gaps||[])info.append(el('p','שלב '+gap.step_number+', פעולה '+gap.action+': חסר '+gap.missing.map(item=>labels[item]).join(', ')));if((coverage.action_gaps||[]).length)info.append(el('p','בדיקת הפעולות הרשומות אינה מאמתת שכל הפעולות בשלב זוהו.'));preview.append(info);}catch{preview.append(el('p','לא ניתן לבדוק כיסוי ידע כרגע; המקורות לא נבדקו.'));}
       const steps=el('ol'),actionEditors=[],stepEditors=[];
       for(const [index,step] of recipe.steps.entries()){
        const item=el('li',step.text+(step.time_text?' (זמן מהמקור: '+step.time_text+')':''));
        const explanations=el('details');explanations.append(el('summary','הסברים אישיים לפעולות בשלב '+(index+1)),el('p','רשות: תעד פעולות והסברי למה ואיך. ההסברים שתוסיף לא נבדקו על ידי המערכת; בדיקת החוסרים מתעדכנת לאחר צירוף המתכון.'));
        const stepWhy=el('textarea'),stepHow=el('textarea');stepWhy.maxLength=1000;stepHow.maxLength=1000;stepWhy.value=step.why||'';stepHow.value=step.how||'';stepWhy.setAttribute('aria-label','למה לשלב '+(index+1));stepHow.setAttribute('aria-label','איך לשלב '+(index+1));stepWhy.placeholder='למה מבצעים את השלב';stepHow.placeholder='איך מבצעים את השלב';stepEditors.push({why:stepWhy,how:stepHow});explanations.append(el('p','הסבר אישי לכל השלב:'),stepWhy,stepHow);
        const rows=el('div');actionEditors.push(rows);
        const add=el('button','הוסף פעולה','secondary');add.type='button';
        const addRow=(value={})=>{
         if(rows.children.length>=5)return;
         const row=el('div'),action=el('input'),why=el('textarea'),how=el('textarea');
         action.maxLength=200;why.maxLength=500;how.maxLength=500;
         action.setAttribute('aria-label','שם הפעולה בשלב '+(index+1));why.setAttribute('aria-label','למה מבצעים את הפעולה בשלב '+(index+1));how.setAttribute('aria-label','איך מבצעים את הפעולה בשלב '+(index+1));
         action.placeholder='למשל: חיתוך';why.placeholder='למה';how.placeholder='איך';action.value=value.action||'';why.value=value.why||'';how.value=value.how||'';
         const remove=el('button','הסר פעולה מהטיוטה','secondary');remove.type='button';remove.addEventListener('click',()=>{row.remove();add.disabled=false;});
         row.append(action,why,how,remove);rows.append(row);add.disabled=rows.children.length>=5;
        };
        add.addEventListener('click',()=>addRow());for(const action of step.action_explanations||[])addRow(action);
        explanations.append(rows,add);item.append(explanations);steps.append(item);
       }
       preview.append(steps,el('p','בדוק את הפירוק. לתיקון, ערוך את הטקסט או הקישור וקלוט שוב.'));
       const adopt=actionButton('adopt-imported-recipe','אשר והצג פעולות',async()=>{if(mentor.busy){status.textContent='השף עדיין מטפל בבקשה הקודמת. המתכון החדש מוכן כאן; נסה שוב כשהטיפול יסתיים.';return;}
         const editedActions=[];for(const rows of actionEditors){const actions=[];for(const row of rows.children){const [name,why,how]=row.querySelectorAll('input,textarea');const action=name.value.trim(),whyText=why.value.trim(),howText=how.value.trim();if(!action&&(whyText||howText)){status.textContent='יש למלא שם לכל פעולה שהוספת לה הסבר.';name.focus();return;}if(action)actions.push({action,why:whyText,how:howText});}editedActions.push(actions);}for(const [index,actions] of editedActions.entries()){recipe.steps[index].action_explanations=actions;recipe.steps[index].why=stepEditors[index].why.value.trim();recipe.steps[index].how=stepEditors[index].how.value.trim();}
         if(mentor.state?.id!==state.id){status.textContent='המנה השתנתה מאז קליטת המתכון. קלוט אותו שוב במנה הנוכחית.';return;}adopt.disabled=true;status.textContent='מחיל את המתכון ומעדכן את הפעולות…';const result=await coachCommand('attach_recipe',{recipe_snapshot:recipe});if(result){
         let saved=identityUser?'הטיוטה נשמרה בחשבון שלך ובמנה.':'הטיוטה נשמרה במכשיר הזה ובמנה; היא לא סונכרנה לחשבון.';
         if(!identityUser&&coachNotice.textContent)saved=coachNotice.textContent;
         supportDrafts.delete(state.id);renderCoach();if(result.custom_steps.length)$('mode-live')?.click();const notice=el('p',saved);notice.setAttribute('role','status');($('cooking-live-stage')||$('cooking-intake')).prepend(notice);$('cooking-live-stage')?.scrollIntoView({block:'start',behavior:'instant'});
       }else{adopt.disabled=false;status.textContent=coachNotice.textContent||'המתכון לא הוחל. התצוגה המקדימה נשמרה; אפשר לנסות שוב.';}});preview.append(adopt);status.textContent=(recipe.acquisition==='structured_web'?'המתכון נשאב מהקישור. ':'הטקסט נותח. ')+'להחלפת הפעולות במתכון שבחרת לחץ על ״אשר והצג פעולות״.';preview.scrollIntoView({block:'nearest'});
     }catch(error){status.textContent=error.message;}finally{button.disabled=false;}
   });
   const status=el('p');status.id='recipe-import-status';status.setAttribute('role','status');const preview=el('section');preview.id='recipe-import-preview';source.append(button,status,preview);
   const library=el('details');library.id='recipe-draft-library';library.append(el('summary','הטיוטות ששמרתי — לשימוש חוזר'));source.append(library);
   library.addEventListener('toggle',async()=>{if(!library.open||library.dataset.loaded)return;const libraryEpoch=authEpoch,signedIn=!!identityUser;try{const recipes=signedIn?(await api('/v1/coach/recipe-drafts')).items:JSON.parse(localStorage.getItem('chef-recipe-drafts-v1')||'[]');if(libraryEpoch!==authEpoch||!library.isConnected)return;library.dataset.loaded='1';if(!recipes.length)library.append(el('p','עדיין לא נשמרו טיוטות.'));for(const recipe of recipes){
    library.append(actionButton('use-draft-'+recipe.id,recipe.title+' — טיוטה אישית',()=>coachCommand('attach_recipe',{recipe_snapshot:recipe})));
    const history=el('details');history.append(el('summary','גרסאות קודמות של '+recipe.title));library.append(history);
    history.addEventListener('toggle',async()=>{if(!history.open||history.dataset.loaded||libraryEpoch!==authEpoch)return;const epoch=authEpoch;
     try{let items;
      if(identityUser)items=(await api('/v1/coach/recipe-drafts/'+encodeURIComponent(recipe.id)+'/history')).items;
      else{items=guestDraftHistory().filter(item=>item.recipe.id===recipe.id&&JSON.stringify(item.recipe)!==JSON.stringify(recipe));const unique=new Set();items=items.filter(item=>{const value=JSON.stringify(item.recipe);if(unique.has(value))return false;unique.add(value);return true;});}
      if(epoch!==authEpoch||!history.isConnected)return;history.dataset.loaded='1';if(!items.length)history.append(el('p','אין גרסאות קודמות.'));
      for(const [index,item] of items.entries())history.append(actionButton('use-draft-history-'+recipe.id+'-'+index,'השתמש בגרסה מתאריך '+(item.saved_at||'לא ידוע'),()=>coachCommand('attach_recipe',{recipe_snapshot:item.recipe})));
     }catch{if(epoch===authEpoch)history.append(el('p','לא ניתן לקרוא את היסטוריית הטיוטה כרגע.'));}
    });
   }
   if(!signedIn){
    const currentIds=new Set(recipes.map(item=>item.id)),missing=guestDraftHistory().filter(item=>!currentIds.has(item.recipe.id));
    if(missing.length){const recovery=el('details');recovery.append(el('summary','טיוטות שמורות שניתן לשחזר ('+missing.length+')'),el('p','עותקים שנשמרו במכשיר ואינם ברשימת הטיוטות הנוכחית.'));
     let shown=0;const more=el('button','הצג עוד עותקים','secondary');more.type='button';
     function showMore(){const end=Math.min(shown+30,missing.length);for(;shown<end;shown++){const index=shown,item=missing[index];recovery.insertBefore(actionButton('recover-draft-'+index,'שחזר '+item.recipe.title+' · '+(item.saved_at||'תאריך לא ידוע'),()=>coachCommand('attach_recipe',{recipe_snapshot:item.recipe})),more);}more.hidden=shown>=missing.length;}
     more.addEventListener('click',showMore);recovery.append(more);showMore();library.append(recovery);}
   }}catch{library.append(el('p','לא ניתן לטעון את הטיוטות כרגע. אפשר לנסות שוב.'));}});
   if(state.recipe_snapshot){const recipe=state.recipe_snapshot,attached=el('details','','attached-recipe');attached.id='attached-recipe';attached.append(el('summary','המתכון שלי: '+recipe.title));if(recipe.url){const link=el('a','פתח את המתכון המקורי');link.href=recipe.url;link.target='_blank';link.rel='noopener noreferrer';attached.append(link);}if(recipe.ingredients.length){attached.append(el('h4','מצרכים כפי שנקלטו'));const ingredients=el('ul');for(const item of recipe.ingredients)ingredients.append(el('li',item));attached.append(ingredients);}const steps=el('ol');for(const step of recipe.steps)steps.append(el('li',step.text));attached.append(steps);$('cooking-intake').prepend(attached);}
   if(state.recipe_snapshot)source.querySelectorAll('.recipe-discovery-link').forEach(link=>link.remove());
   const needsRecipe=!!discovery?.needs_recipe&&state.status!=='completed';
   document.body.classList.toggle('needs-recipe',needsRecipe);
   if(needsRecipe){
     const card=el('section','','unknown-dish-onboarding');card.id='unknown-dish-onboarding';card.setAttribute('aria-labelledby','unknown-dish-title');
     const heading=el('h2','אין עדיין במאגר תוכנית מוכנה ל־״'+state.dish_title+'״');heading.id='unknown-dish-title';
     card.append(heading,el('p','הדבק כאן מתכון לדוגמה. אציג את הרכיבים והשלבים לבדיקה שלך לפני שנשמור ונמשיך.'));
     const warning=$('recipe-safety-warning');if(warning)card.append(warning);
     const summary=source.querySelector(':scope > summary');summary.textContent='המתכון לדוגמה';
     const secondary=el('details','','recipe-other-options');secondary.append(el('summary','קישור למתכון, חיפוש וספרים, וטיוטות ששמרתי'));
     for(const child of [...source.children])if(![summary,titleLabel,urlLabel,urlInput,modeLabel,textLabel,text,button,status,preview].includes(child))secondary.append(child);
     source.append(titleLabel,urlLabel,urlInput,modeLabel,textLabel,text,button,status,preview,secondary);source.open=true;
     card.append(source);($('cooking-mode-bar')||workspace).before(card);
     if(lastPromptJourney!==state.id){lastPromptJourney=state.id;requestAnimationFrame(()=>card.scrollIntoView({block:'start',behavior:'instant'}));}
   }
   sendContext();
 }
 document.addEventListener('chef-auth-changed',()=>{const library=$('recipe-draft-library');if(library){library.open=false;library.replaceChildren(el('summary','הטיוטות ששמרתי — לשימוש חוזר'));delete library.dataset.loaded;}});
 window.addEventListener('message',event=>{const frame=window.chefReportFrame;if(event.origin!==location.origin||!frame||event.source!==frame.contentWindow)return;if(event.data?.type==='chef-report-ready')sendContext();if(event.data?.type==='chef-cancel-legacy-timer')void coachCommand('timer_cancel');});
 const render=renderCoach;renderCoach=function(){$('unknown-dish-onboarding')?.remove();document.body.classList.remove('needs-recipe');render();renderRecipeImport();};renderCoach();
})();
