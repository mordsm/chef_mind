'use strict';
(() => {
 const host=document.createElement('section');host.className='panel';host.id='book-library';
 const title=document.createElement('h3');title.textContent='ספרים שנקלטו למאגר המקורות';
 const status=document.createElement('p');status.setAttribute('role','status');
 const items=document.createElement('div');items.className='cards';
 host.append(title,status,items);document.getElementById('sources').before(host);
 let request=0;
 async function refresh(){
  const current=++request;items.replaceChildren();
  if(!identityUser){status.textContent='התחבר למטבח האישי כדי לראות את הספרים שהעלית.';return;}
  status.textContent='טוען ספרים…';
  try{
   const data=await api('/v1/ontology/library');if(current!==request)return;
   status.textContent='הספרים זמינים לעיון. הפעלת טיפים חדשים מחייבת סקירה ואישור נפרדים.';
   for(const book of data.books){
    const card=el('article','','card');card.append(el('h4',book.title));
    const invalid=book.file_classification==='PROMOTIONAL_DOCUMENT_NOT_BOOK';
    card.append(el('p',invalid?'הקובץ שסופק הוא פרסום, לא הספר. נדרש קובץ הספר המלא.':'טקסט המקור נקלט · ממתין לסקירת טיפים'),el('p',`${book.captured_sections} יחידות · ${book.characters.toLocaleString('he-IL')} תווים`),el('small','תמונות נשמרו בקובץ המקורי; טקסט בתמונות טרם נבדק.'));
    const select=el('select');select.setAttribute('aria-label','בחירת קטע מתוך '+book.title);
    for(const section of book.sections){const option=el('option',section.title+' · '+section.location);option.value=section.id;select.append(option);}
    const read=el('button','קרא קטע מהמקור','secondary');read.type='button';
    const text=el('pre');text.style.whiteSpace='pre-wrap';text.style.overflowWrap='anywhere';text.dir='auto';text.hidden=true;
    read.addEventListener('click',async()=>{read.disabled=true;try{const node=await api('/v1/ontology/private/nodes/'+encodeURIComponent(select.value));if(current!==request)return;text.textContent=node.body;text.hidden=false;}catch{if(current===request){text.textContent='לא ניתן לקרוא את הקטע. בדוק את החיבור למטבח.';text.hidden=false;}}finally{read.disabled=false;}});
    card.append(select,read,text,el('small',book.source_id));items.append(card);
   }
  }catch{if(current===request)status.textContent='לא ניתן לטעון את הספרייה בחיבור הנוכחי.';}
 }
 document.addEventListener('chef-auth-changed',refresh);
 document.getElementById('refresh-sources').addEventListener('click',refresh);
 refresh();
})();
