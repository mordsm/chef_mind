# ממשק קול — תוצאת האצווה הראשונה

9 בנובמבר 2026. המשתמש אישר את תוכנית VOICE-02 עד VOICE-04. התשתית שולבה ב־Chef Mind הקיים; לא בוצעה מיגרציה או שינוי של מאגר מתכונים קיים.

## שימוש

בחר מתכון ופתח ״בישול צעד אחר צעד״. תחת ״בישול בפקודות קוליות״ לחץ ״הפעל מצב פקודות״ ואשר הרשאת מיקרופון בדפדפן. במצב הזה תמלול סופי נשלח מיד כפקודה; ההכתבה הרגילה לשאלה נשארת אפשרות נפרדת. נדרש דפדפן התומך ב־SpeechRecognition או webkitSpeechRecognition, וחיבור HTTPS או localhost. שירותי הקול של הדפדפן עשויים לעבד קול בענן.

- ״רכיבים״ — מקריא את רשימת המתכון.
- ״כמה מלח״ — מציג ומקריא את הכמות מהמקור; ללא כמות מספרית הוא אומר מה חסר.
- ״כמה מלח עכשיו״ — משתמש רק בכמויות מובנות לשלב, אם הוגדרו. לא מחלק את הכמות הכוללת בניחוש.
- ״הבא״ — שואל אם סיימת. ״כן, סיימתי״ מפעיל את מנגנון ההשלמה הקיים, כולל בדיקותיו. ״לא״ משאיר את השלב.
- ״השלב הקודם״ ו״שוב״ — משמיעים בלבד, בלי לשנות ביצוע.
- ״דלגי״ — רושם דילוג בנפרד מהשלמה במתכון אישי. במסלולים עם בדיקות מאומתות, בשלבי טמפרטורה ובחסימת בטיחות הדילוג נחסם.
- שאלה חופשית — עוברת למודל שנבחר בהגדרות, עם הקשר המנה הקיים. פקודות מקומיות אינן מפעילות LLM.

אפשר לתקן את תמלול הפקודה ולבצע אותו ידנית. ״עצור״ עוצר הקראה כאשר מתקבל תמלול שלו; הכפתור ״עצור הקראה״ זמין תמיד במסך. הוא אינו מבטל את הבישול.

## שינויי קוד ו־API

- backend/app/voice_context.py: מבט נגזר על המתכון והשלבים, התאמת רכיב, תשובות כמות מצוטטות מהמקור והבהרות.
- backend/app/voice_intents.py: נרמול עברית, מילון פקודות וכמויות דינמיות, ניתוב אי־ודאות ושאלות חופשיות.
- backend/app/voice_commands.py: ניווט השמעה נפרד, אישור מעבר, דילוגים, יומן ומדדים מוגבלים.
- coach.py: action חדש בשם voice בנתיבי האירועים וה־preview הקיימים; voice_confidence אופציונלי. נשמרת בקרת revision והפרדת משתמשים.
- JourneyState: נוספו voice_navigation, voice_reply, voice_events, voice_metrics ו־skipped_step_ids, עם ברירות מחדל למצב קודם.
- recipe_import.py: נוסף ingredient_amounts אופציונלי לשלב; כמות, יחידה ושם רכיב. אין חילוץ מנחש או שינוי כמויות אוטומטי.
- consultant.py ו־chef_assistant.py: השלמה מתחשבת בדילוגים, החלפת מתכון מנקה אישור ממתין; רק fallback קולי מפעיל את המודל.
- static/voice.js, voice-controller.js, cooking-mode.js, coach.js, console.js ו־index.html: חיבור תמלול, הקראה, פקודות ותיקון ידני; זמן המתנה למודל מתאים גם לפקודת voice.

מדדי הניתוב נשמרים מקומית לסשן: ספירת local/llm, זמן נתב אחרון, עד מאה אירועים ללא אודיו. אלה אינם מדדי דיוק STT, זמן TTS או הצלחת ביצוע במטבח. לא נמדד או הובטח יעד 95%.

## בדיקות וגבולות

test_voice_commands.py מכסה וריאציות עברית, כמויות חסרות, כמויות לשלב, אישור מעבר, דחיית זיהוי חלש, אישור שהתיישן, הפרדת דילוג מהשלמה, fallback יחיד למודל, שמירת מצב והתנגשות revision. check_voice_commands_browser.py מחבר UI ו־API אמיתיים עם STT/TTS מדומים: רכיבים, כמויות, אישור, השמעת קודם, דילוג ושחזור אחרי רענון. נוספו בדיקות רגרסיה קיימות של המאמן והמתכונים.

עצירה קולית אמיתית בזמן TTS אינה ממומשת באצווה זו: ההאזנה נעצרת בזמן הקראה למניעת הד, ומתחדשת בסיומה. עצירה מיידית מתבצעת בכפתור. שגיאת הרשאה/רשת דורשת הפעלה מחודשת; האזנה מופסקת בהסתרת העמוד. לא בוצעו שלושת הבישולים האמיתיים או בדיקת רעש במטבח. אלה שייכים ל־VOICE-05 עד VOICE-07, יחד עם בחינת מנגנון interrupt, טיימרים ויוזמת טיפים.


## Voice navigation update - 2026-11-15
NEXT now reports completion through canonical checks and advances immediately, without a confirmation round trip. Automatic guidance uses a separate guidance_read signal to arm a recipe/version/step/revision-bound YES reply without changing execution. The direct NEXT reply does not append another confirmation question. Required execution checks and safety holds still apply. Controller cache version: 20261115-3. Focused voice/timing tests, targeted required-check regression, simulated mobile STT/TTS browser and isolated running-server preview passed; actual phone microphone remains unverified. The installed backend was restarted through its existing launcher and the permanent URL serves this version.
