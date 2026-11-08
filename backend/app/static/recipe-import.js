'use strict';
// A user reviews the source snapshot before adopting its instructions.
(() => {
 let lastPromptJourney=null;
 function recipeContext(){const state=mentor.state,recipe=state?.recipe_snapshot;const current=selectedStep();return {type:'chef-recipe-context',recipe:recipe||null,defaults:recipe?null:state?.intake_guidance?.defaults||null,step_id:current?.id||'',legacy_timer:state&&(state.timer_deadline||state.paused_remaining!==null)?{deadline:state.timer_deadline,paused:state.status==='paused',remaining:state.paused_remaining}:null};}
 function sendContext(){const frame=window.chefReportFrame;if(frame)frame.contentWindow.postMessage(recipeContext(),location.origin);}
 function renderRecipeImport(){
   const state=mentor.state,source=$('intake-source');if(!source||!state)return;
   source.querySelector('summary').textContent='צרף מתכון שבחרתי';
   const explanation=source.querySelector('p');if(explanation)explanation.textContent='הדבק מתכון לדוגמה עם מצרכים ואופן הכנה, או צרף קישור. אציג רכיבים, כמויות שנמצאו, ציוד ושלבים לבדיקה. מידע שלא מופיע במקור לא יושלם בניחוש. השמירה היא טיוטה אישית ואינה אישור בטיחות או הפעלה במאגר הידע.';
   const text=$('intake-recipe_text');if(text){text.maxLength=20000;text.placeholder='אפשר להשאיר ריק כשקולטים מקישור. להדבקה: רשימת מצרכים וכמויות, ואז אופן הכנה.';}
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
     const status=$('recipe-import-status');button.disabled=true;status.textContent='קורא את המתכון…';
     try{
       const response=await fetch('/v1/coach/recipe-import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:urlInput.value.trim(),text:text.value.trim(),title:titleInput.value.trim()||state.dish_title,mode:mode.value})});
       const recipe=await response.json();if(!response.ok)throw new Error(recipe.message||'לא ניתן לקלוט את המתכון. אפשר להדביק את הוראות ההכנה.');
       const preview=$('recipe-import-preview');preview.replaceChildren(el('h4',recipe.title),el('p',`${recipe.steps.length} שלבי הכנה נקלטו. בדוק שהם שייכים למתכון שבחרת.`));
       const heading=$('unknown-dish-title');if(heading)heading.textContent='המתכון נקלט — בדוק ואשר את ההוספה לפעולות';
       source.querySelectorAll('.recipe-discovery-link').forEach(link=>link.hidden=true);
       preview.append(el('h4','רכיבים וכמויות כפי שנמצאו במקור'));const ingredients=el('ul');for(const item of recipe.ingredient_details||[])ingredients.append(el('li',item.raw+(item.quantity==='UNKNOWN'?' — הכמות לא זוהתה':'')));preview.append(ingredients,el('p','ציוד שצוין: '+((recipe.equipment||[]).join(', ')||'לא זוהה')));
       for(const gap of recipe.missing_details||[])preview.append(el('p',gap));
       const steps=el('ol');for(const step of recipe.steps)steps.append(el('li',step.text+(step.time_text?' (זמן מהמקור: '+step.time_text+')':'')));preview.append(steps,el('p','בדוק את הפירוק. לתיקון, ערוך את הטקסט או הקישור וקלוט שוב.'));
       const adopt=actionButton('adopt-imported-recipe','אשר והוסף את השלבים לפעולות',async()=>{adopt.disabled=true;const result=await coachCommand('attach_recipe',{recipe_snapshot:recipe});if(result){
         let saved=identityUser?'הטיוטה נשמרה בחשבון שלך ובמנה.':'הטיוטה נשמרה במכשיר הזה ובמנה; היא לא סונכרנה לחשבון.';
         if(!identityUser){try{const recipes=JSON.parse(localStorage.getItem('chef-recipe-drafts-v1')||'[]');localStorage.setItem('chef-recipe-drafts-v1',JSON.stringify([recipe,...recipes.filter(item=>item.id!==recipe.id)].slice(0,30)));}catch{saved='המתכון צורף למנה, אך שמירת ספריית הטיוטות במכשיר נכשלה.';}}
         supportDrafts.delete(state.id);renderCoach();if(result.custom_steps.length)$('mode-live')?.click();const notice=el('p',saved);notice.setAttribute('role','status');($('cooking-live-stage')||$('cooking-intake')).prepend(notice);$('cooking-live-stage')?.scrollIntoView({block:'start',behavior:'instant'});
       }else adopt.disabled=false;});preview.append(adopt);status.textContent=(recipe.acquisition==='structured_web'?'המתכון נשאב מהקישור. ':'הטקסט נותח. ')+'להוספת השלבים לפעולות לחץ על ״אשר והוסף את השלבים לפעולות״.';preview.scrollIntoView({block:'nearest'});
     }catch(error){status.textContent=error.message;}finally{button.disabled=false;}
   });
   const status=el('p');status.id='recipe-import-status';status.setAttribute('role','status');const preview=el('section');preview.id='recipe-import-preview';source.append(button,status,preview);
   const library=el('details');library.id='recipe-draft-library';library.append(el('summary','הטיוטות ששמרתי — לשימוש חוזר'));source.append(library);
   library.addEventListener('toggle',async()=>{if(!library.open||library.dataset.loaded)return;try{const recipes=identityUser?(await api('/v1/coach/recipe-drafts')).items:JSON.parse(localStorage.getItem('chef-recipe-drafts-v1')||'[]');if(!library.isConnected)return;library.dataset.loaded='1';if(!recipes.length)library.append(el('p','עדיין לא נשמרו טיוטות.'));for(const recipe of recipes)library.append(actionButton('use-draft-'+recipe.id,recipe.title+' — טיוטה אישית',()=>coachCommand('attach_recipe',{recipe_snapshot:recipe})));}catch{library.append(el('p','לא ניתן לטעון את הטיוטות כרגע. אפשר לנסות שוב.'));}});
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
 window.addEventListener('message',event=>{const frame=window.chefReportFrame;if(event.origin!==location.origin||!frame||event.source!==frame.contentWindow)return;if(event.data?.type==='chef-report-ready')sendContext();if(event.data?.type==='chef-cancel-legacy-timer')void coachCommand('timer_cancel');});
 const render=renderCoach;renderCoach=function(){$('unknown-dish-onboarding')?.remove();document.body.classList.remove('needs-recipe');render();renderRecipeImport();};renderCoach();
})();
