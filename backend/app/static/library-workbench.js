'use strict';
(() => {
 const host=el('section','','panel');host.id='library-workbench';
 host.append(el('h3','מהספרים אל המטבח'),el('p','בחר מתכון לעיון ולצירוף למנה, חפש טיפ לפי שלב או בנה צירוף טעמים לפי חומר גלם.'));
 const controls=el('div','','row'),mode=el('select'),book=el('select'),query=el('input');
 mode.setAttribute('aria-label','סוג ידע מהספרים');book.setAttribute('aria-label','ספר');query.setAttribute('aria-label','חומר גלם או חיפוש');query.placeholder='למשל: פטריות, תמרים, רוטב';
 for(const [value,label] of [['recipes','מתכונים לבחירה'],['before','טיפים לפני פעולה'],['after','בדיקות אחרי פעולה'],['reference','הסברים נוספים'],['affinities','צירופי טעמים']]){const option=el('option',label);option.value=value;mode.append(option);}
 const status=el('p');status.setAttribute('role','status');const results=el('div','','cards');results.id='library-workbench-results';
 controls.append(mode,book,query);host.append(controls,status,results);$('book-library').before(host);
 let data=null,request=0;
 const labels={HUMAN_APPROVED:'אושר על ידך',PENDING:'ממתין לאישור',SOURCE_CHECKED_LEGACY:'נבדק מול המקור · ללא תיעוד אישור אנושי',REFERENCE_ONLY:'הסבר לעיון',SOURCE_PAIRING_NOT_A_RECIPE:'צירוף מהמקור · אינו מתכון מלא'};
 function sourceDetails(nodeId){const details=el('details');details.append(el('summary','עיון במקור'));const text=el('pre');text.style.whiteSpace='pre-wrap';text.style.overflowWrap='anywhere';text.dir='auto';details.append(text);details.addEventListener('toggle',async()=>{if(!details.open||details.dataset.loaded)return;text.textContent='טוען מקור…';try{const source=await api('/v1/ontology/private/nodes/'+encodeURIComponent(nodeId));if(!details.isConnected)return;text.textContent=source.body;details.dataset.loaded='1';}catch{text.textContent='לא ניתן לטעון את המקור בחיבור הנוכחי.';}});return details;}
 async function useRecipe(item,card){
  const preview=el('section');card.querySelector('.library-recipe-preview')?.remove();preview.className='library-recipe-preview';
  preview.append(el('h4',item.snapshot.title));const ingredients=el('ul');for(const text of item.snapshot.ingredients)ingredients.append(el('li',text));preview.append(ingredients);
  const steps=el('ol');for(const step of item.snapshot.steps){const li=el('li',step.text);if(step.after_check)li.append(el('small',' בדיקה: '+step.after_check));steps.append(li);}preview.append(steps,el('p',item.snapshot.book_source.citation),el('p','בדוק התאמה למרכיבים ולהעדפות שלך. בחירה כאן מצרפת מתכון אישי ואינה מאשרת את הספר כולו.'));
  preview.append(sourceDetails(item.snapshot.book_source.node_id));const message=el('p');message.setAttribute('role','status');
  const adopt=el('button','בחר במתכון והצג פעולות');adopt.type='button';
  adopt.addEventListener('click',async()=>{
   if(mentor.busy){message.textContent='ממתין לסיום הבקשה הקודמת. המתכון נשאר כאן.';return;}
   adopt.disabled=true;message.textContent='בודק את גרסת המקור…';
   try{
    const recipe=await api('/v1/ontology/library/recipes/'+encodeURIComponent(item.snapshot.id));
    if(!mentor.state||mentor.state.workflow!=='user'||mentor.state.status!=='active'){
      const started=await coachCommand('start_custom',{dish_title:recipe.title,ingredients:recipe.ingredients,assistant_provider:'rules'});if(!started)throw new Error(coachNotice.textContent);
    }
    const attached=await coachCommand('attach_recipe',{recipe_snapshot:recipe});
    if(!attached)throw new Error(coachNotice.textContent||'לא ניתן לצרף את המתכון כרגע.');
    show('cook');$('mode-live')?.click();$('cooking-live-stage')?.scrollIntoView({block:'start'});
   }catch(error){message.textContent=error.message==='SOURCE_CONFLICT'?'מקור המתכון השתנה. נדרשת בדיקת גרסה.':error.message||'לא ניתן לצרף את המתכון.';adopt.disabled=false;}
  });preview.append(adopt,message);card.append(preview);
 }
 function draw(){
  results.replaceChildren();if(!data)return;
  const needle=query.value.trim().toLocaleLowerCase(),selected=book.value;
  let rows=mode.value==='recipes'?data.recipes:mode.value==='affinities'?data.affinities:data.tips.filter(t=>t.phase===mode.value);
  rows=rows.filter(row=>(!selected||(row.snapshot?.book_source.source_id||row.source_id||'')===selected||row.source_ids?.includes(selected))&&(!needle||JSON.stringify(row).toLocaleLowerCase().includes(needle)));
  status.textContent=`${rows.length} תוצאות. `+(data.books.find(b=>b.source_id===selected)?.availability_note||'')+' '+(mode.value==='affinities'?'הצירופים אינם מגדירים כמויות או שיטת הכנה.':'סטטוס הסקירה מוצג בכל רשומה.');
  for(const row of rows.slice(0,60)){
   const card=el('article','','card');card.style.minWidth='0';
   if(mode.value==='recipes'){card.append(el('h4',row.snapshot.title),el('p',row.tags.join(' · ')));const open=el('button','הצג מתכון לפני בחירה','secondary');open.type='button';open.addEventListener('click',()=>useRecipe(row,card));card.append(open);}
   else{card.append(el('h4',row.title||row.text),el('p',labels[row.review_status]||row.review_status));if(row.title)card.append(el('p',row.text));if(row.original)card.append(el('small',row.original));card.append(el('small','מקור: '+row.node_id),sourceDetails(row.node_id));}
   results.append(card);
  }
  if(rows.length>60)results.append(el('p','מוצגות 60 התוצאות הראשונות. צמצם לפי ספר או חומר גלם.'));
 }
 async function refresh(){
  const current=++request;data=null;results.replaceChildren();book.replaceChildren();
  if(!identityUser){status.textContent='התחבר למטבח האישי כדי להשתמש בחומר מהספרים.';return;}
  status.textContent='טוען מתכונים וידע מהספרים…';
  try{const loaded=await api('/v1/ontology/library/workbench');if(current!==request)return;data=loaded;const all=el('option','כל הספרים, כולל הקודמים');all.value='';book.append(all);for(const entry of data.books){const option=el('option',entry.title);option.value=entry.source_id;book.append(option);}draw();}catch{if(current===request)status.textContent='לא ניתן לטעון את סביבת העבודה מהספרים.';}
 }
 mode.addEventListener('change',draw);book.addEventListener('change',draw);query.addEventListener('input',draw);
 document.addEventListener('chef-auth-changed',refresh);$('refresh-sources').addEventListener('click',refresh);refresh();
})();
