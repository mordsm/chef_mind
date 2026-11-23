'use strict';
// Account access remains visible while dish setup is collapsed or hidden.
(() => {
 const dialog=el('dialog','','account-dialog');dialog.id='account-dialog';
 dialog.setAttribute('aria-labelledby','account-dialog-title');
 const title=el('h2','המטבח האישי');title.id='account-dialog-title';
 const close=el('button','סגור','secondary');close.type='button';close.id='close-account';
 const status=el('p');status.setAttribute('role','status');
 const google=el('button','התחברות עם Google');google.type='button';google.id='google-login';google.disabled=true;
 const help=el('p','טוען אפשרויות התחברות…');
 dialog.append(close,title,google,help,connection,status);document.body.append(dialog);
 google.addEventListener('click',()=>{location.assign('/v1/auth/google/start');});
 const account=el('button','התחברות','secondary');account.type='button';account.id='account-access';
 account.setAttribute('aria-haspopup','dialog');account.setAttribute('aria-controls',dialog.id);
 document.querySelector('header .tools').prepend(account);
 function paint(){account.textContent=identityUser?'החשבון שלי · מחובר':'התחברות';account.setAttribute('aria-label',identityUser?'החשבון שלי — מחובר למטבח האישי':'התחברות למטבח האישי');}
 account.addEventListener('click',()=>{connectionDetails.open=true;dialog.showModal();if(!identityUser)$('token').focus();else close.focus();});
 close.addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>account.focus());
 document.addEventListener('chef-auth-changed',paint);
 document.addEventListener('chef-login-complete',()=>{paint();if(dialog.open)dialog.close();});
 document.addEventListener('chef-inventory-loaded',()=>{paint();if(identityUser&&dialog.open)dialog.close();});
 new MutationObserver(()=>{if(dialog.open)status.textContent=$('notice').textContent;}).observe($('notice'),{childList:true,subtree:true,characterData:true});
 fetch('/v1/auth/options',{credentials:'same-origin'}).then(response=>response.json()).then(options=>{google.disabled=!options.google_configured;help.textContent=options.google_configured?'החיבור יישמר בדפדפן הזה למשך '+options.remember_days+' יום, עד שתבחר להתנתק.':'כניסה עם Google דורשת השלמת הגדרה חד־פעמית בשרת. בינתיים התחברות באמצעות האסימון תישמר בדפדפן ל־'+options.remember_days+' יום.';}).catch(()=>{help.textContent='לא ניתן לטעון אפשרויות חיבור כרגע.';});
 const epoch=authEpoch;
 fetch('/v1/session',{credentials:'same-origin',cache:'no-store'}).then(async response=>{if(!response.ok||epoch!==authEpoch)return;const session=await response.json();if(epoch!==authEpoch||identityUser)return;token='browser-session';role=session.role;identityUser=session.user_id;document.dispatchEvent(new Event('chef-auth-changed'));await restoreInventory();if(epoch!==authEpoch)return;$('identity').textContent=t('connected')+' · '+session.user_id;document.querySelectorAll('.reviewer').forEach(n=>n.hidden=role!=='reviewer');paint();}).catch(()=>{});
 paint();
})();
