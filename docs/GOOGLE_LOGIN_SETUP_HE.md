# הפעלת כניסה עם Google

כפתור ״התחברות״ בראש המסך פותח את החשבון. אחרי התחברות באמצעות האסימון המקומי, החיבור נשמר בדפדפן ל־60 יום. ״ניתוק״ מבטל אותו בשרת. אסימון הגישה אינו נשמר באחסון הדפדפן; מזהה התחברות אקראי נשמר בעוגייה HttpOnly.

המשתמש אישר בשיחה במפורש שמירה ל־60 יום ואת השימוש בהתחברות לכל ממשקי המערכת במסגרת הרשאותיו הקיימות. כתובת Google שאישר קושרה בהגדרות המקומיות ל־owner, כך שהמלאי, המתכונים והבישולים נשארים באותו חשבון.

כניסה עם Google מוכנה בקוד, אך אינה פעילה עד לקבלת Client ID ו־Client Secret של האפליקציה. אין צורך בסיסמת Google, במפתח OpenAI או בהרשאות Drive.

## ההגדרה החד־פעמית ב־Google Cloud

1. פתח [Google Auth Platform — Clients](https://console.cloud.google.com/auth/clients) בפרויקט שלך. השלם את פרטי האפליקציה אם נדרש.
2. צור OAuth client מסוג **Web application**. אם האפליקציה במצב Testing, הוסף את חשבון Google שבחרת לרשימת Test users תחת Audience.
3. הוסף ל־Authorized redirect URIs בדיוק:

   `https://chef-mind-gateway.chef-mind.workers.dev/v1/auth/google/callback`

4. הורד את קובץ ה־JSON של הלקוח למחשב. אין להדביק את הסוד בשיחה או לשמור אותו באובסידיאן.
5. ייבא אותו מקומית, למשל מתוך `C:\workspace`:

   `python chef_mind/scripts/configure_google_login.py "C:\Users\lenovo\Downloads\client_secret_....json"`

6. הפעל מחדש את שירות Chef Mind. הכפתור ״התחברות עם Google״ יופעל כאשר כל ההגדרות קיימות.

הכניסה מבקשת זיהוי ודוא״ל בלבד. נבדקים חתימת Google, מזהה האפליקציה, המנפיק, התפוגה, nonce וחשבון מורשה. קוד הכניסה מוגן ב־state וב־PKCE. משתמש Google שלא הוגדר לא מקבל גישה למטבח.

התיעוד הרשמי: [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect).
