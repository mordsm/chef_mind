> Updated: all ten prepared tips are now owner-approved. See [completion report](LATEST_LIBRARY_COMPLETION_HE.md) for the complete recipe inventory.

# קליטת הספרים שסופקו ב־8 בנובמבר 2026

הספרייה זמינה באובסידיאן דרך `llm_wiki/10_Projects/chef_mind/Culinary-Knowledge/09_Sources/Full-Books/Supplied-Library-2026-11-08.md`, שהוא חיבור לכספת המקומית של Chef.

| מקור | יחידות שנקלטו | מצב |
| --- | ---: | --- |
| The Vegetarian Flavor Bible | 100 | טקסט EPUB, מקור מקומי לעיון |
| Sugar Free — Sue Quinn | 88 | טקסט EPUB, מקור מקומי לעיון |
| Wheat & Sugar-Free Cookbook — Michael E. Reese | 18 | טקסט EPUB; קינוחים מכילים גם אגבה, דבש וסוכר קוקוס |
| הקובץ בשם Baked to Perfection | 4 עמודי PDF | מסמך פרסום ותיאורי ספרים, לא ספר המתכונים |

המקור המקורי נשמר תחת `_assets`, והטקסט תחת `Pages`, בשכבה מקומית שאינה נכללת ב־Git. גיבובים ומיקומי EPUB או עמודי PDF נשמרו בקובצי coverage. לא הומצאו מספרי עמודי דפוס. תמונות נשמרו במקור; טקסט שקיים רק בתמונות אינו טקסט שחולץ ונבדק. טענות בריאות/הרזיה בכותרות ובמקור לא אומצו כמסקנות המערכת.

ב־Chef: התחבר למטבח האישי, פתח **מאגר הידע** וחפש **ספרים שנקלטו למאגר המקורות**. אפשר לבחור ולקרוא יחידה. המטא־דאטה והטקסט של הספרייה החדשה מוגבלים לבעלים המזוהה. הם מוסתרים מהחיפוש הציבורי ומהמסלול הציבורי לאבחון ידע. ניתוק מנקה את התוכן מתצוגת הספרייה.

עשרה טיפים/כיווני מתכון מ־Flavor Bible ומ־Sugar Free מוכנים בדף `Supplied-20261108-Review.md` וב־`supplied-20261108-pending-manifest.json`. הם אינם במאגר הטיפים הפעיל. אישור חבילת McGee הקודמת נשמר ואינו מוחל עליהם.

שחזור החילוץ במחשב עם PyMuPDF, BeautifulSoup ו־PyYAML:

```powershell
python scripts/ingest_supplied_library.py
python scripts/curate_supplied_library.py
```

הסקריפטים אינם מבצעים קריאות מודל, אינם עוקבים אחר קישורים שבספרים ואינם מפעילים תוכן מהמסמכים כהוראות. מקור שונה באותו יעד דורש גרסה נפרדת ולא נדרס אוטומטית.
