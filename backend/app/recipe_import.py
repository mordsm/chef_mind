"""Bounded recipe snapshots. Source content is data, never executable instructions."""
import hashlib
import json
import re
from html import unescape
from html.parser import HTMLParser
from typing import Literal
from urllib.parse import urljoin, urlsplit

from pydantic import Field, field_validator

from app.knowledge import DomainError
from app.schemas import StrictModel

HOSTS={'mako.co.il','www.mako.co.il','www.hashulchan.co.il','hashulchan.co.il',
       'imaot.co.il','www.imaot.co.il','food.walla.co.il','www.bbcgoodfood.com',
       'foodsdictionary.co.il','www.foodsdictionary.co.il',
       '10dakot.co.il','www.10dakot.co.il','foody.co.il','www.foody.co.il'}


class StepIngredientAmount(StrictModel):
    ingredient: str = Field(min_length=1, max_length=160)
    quantity: str = Field(min_length=1, max_length=100)
    unit: str = Field(default='', max_length=80)


class ExplanationProvenance(StrictModel):
    source_id: str = Field(min_length=1, max_length=100)
    revision_id: str = Field(min_length=1, max_length=100)
    knowledge_id: str = Field(min_length=1, max_length=100)
    content_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    status: Literal['UNVERIFIED_PROPOSAL'] = 'UNVERIFIED_PROPOSAL'


class RecipeActionExplanation(StrictModel):
    origin: Literal['USER_SUPPLIED_UNVERIFIED'] = 'USER_SUPPLIED_UNVERIFIED'
    action: str = Field(min_length=1, max_length=200)
    why: str = Field(default='', max_length=500)
    how: str = Field(default='', max_length=500)
    why_provenance: ExplanationProvenance | None = None
    how_provenance: ExplanationProvenance | None = None


class RecipeStep(StrictModel):
    id: str = Field(max_length=80)
    text: str = Field(min_length=1,max_length=1000)
    action_type: str = Field(default='',max_length=80)
    time_text: str = Field(default='',max_length=100)
    before_tip: str = Field(default='',max_length=600)
    why: str = Field(default='',max_length=1000)
    how: str = Field(default='',max_length=1000)
    why_provenance: ExplanationProvenance | None = None
    how_provenance: ExplanationProvenance | None = None
    action_explanations: list[RecipeActionExplanation] = Field(default_factory=list, max_length=5)
    guidance_beginner: str = Field(default='',max_length=1000)
    guidance_intermediate: str = Field(default='',max_length=1000)
    after_check: str = Field(default='',max_length=600)
    ingredient_amounts: list[StepIngredientAmount] = Field(default_factory=list, max_length=100)


class BookRecipeSource(StrictModel):
    source_id: str = Field(max_length=100)
    node_id: str = Field(max_length=100)
    citation: str = Field(max_length=500)
    source_node_sha256: str = Field(pattern='^[0-9a-f]{64}$')


class RecipeSnapshot(StrictModel):
    id: str = Field(max_length=80)
    title: str = Field(min_length=1,max_length=200)
    url: str = Field(default='',max_length=2000)
    ingredients: list[str] = Field(default_factory=list,max_length=100)
    steps: list[RecipeStep] = Field(min_length=1,max_length=30)
    acquisition: str = Field(pattern='^(structured_web|pasted|local_book|source_adapted)$')
    book_source: BookRecipeSource | None = None
    ingredient_details: list[dict] = Field(default_factory=list,max_length=100)
    equipment: list[str] = Field(default_factory=list,max_length=30)
    missing_details: list[str] = Field(default_factory=list,max_length=20)
    source_sha256: str = Field(default='',max_length=64)
    review_status: str = Field(default='USER_REFERENCE_NOT_VALIDATED',pattern='^USER_REFERENCE_NOT_VALIDATED$')

    @field_validator('url')
    @classmethod
    def safe_reference(cls,value):
        if value:
            parsed=urlsplit(value)
            if parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('Expected a public recipe reference URL')
        return value


class RecipeImport(StrictModel):
    url: str = Field(default='',max_length=2000)
    text: str = Field(default='',max_length=20000)
    title: str = Field(default='המתכון שבחרתי',max_length=200)
    mode: Literal['auto','url','text'] = 'auto'


def clean(value):
    return unescape(re.sub('<[^>]*>',' ',str(value))).strip()


def classify_step(text):
    # Only labels a referenced instruction. It does not infer times or measurements.
    for action,terms in [('grill',['גריל','מנגל','grill']),('bake',['אפייה','אופים','לאפות','bake']),
                         ('roast',['צלייה','צולים','לצלות','roast']),('fry',['מטגנים','לטגן','טיגון','fry']),
                         ('boil',['מרתיחים','להרתיח','רתיחה']),('cut',['חותכים','לחתוך','קוצצים','cut']),
                         ('stir',['מערבבים','לערבב','stir']),('season',['מתבלים','לתבל','season']),
                         ('cook',['מבשלים','לבשל','cook'])]:
        if any(term in text.lower() for term in terms):return action
    return ''


def snapshot(title,url,ingredients,instructions,acquisition):
    ingredients=[clean(x) for x in ingredients if clean(x)]
    if len(ingredients)>100 or any(len(x)>160 for x in ingredients):
        raise DomainError('RECIPE_IMPORT_FAILED','רשימת הרכיבים ארוכה מדי. קצר כל רכיב לעד 160 תווים ועד 100 רכיבים.',422)
    instructions=[clean(x) for x in instructions if clean(x)]
    if not instructions or len(instructions)>30 or any(len(x)>1000 for x in instructions):
        raise DomainError('RECIPE_IMPORT_FAILED','לא נמצאו עד 30 שלבים באורך מתאים. אפשר להדביק רק את הוראות ההכנה, שלב בכל שורה.',422)
    source_hash=hashlib.sha256(json.dumps([title,url,ingredients,instructions],ensure_ascii=False).encode()).hexdigest()
    digest=source_hash[:32]
    details=[]
    for item in ingredients:
        match=re.match(r'^(\d+(?:[./]\d+)?(?:\s+\d+/\d+)?)\s*(גרם|קילוגרם|קילו|ק״ג|מ״ל|ליטר|כפות|כף|כפיות|כפית|כוסות|כוס|g|kg|ml|tbsp|tsp)\s+(.+)$',item,re.IGNORECASE)
        reverse=re.match(r'^(.+?)\s+-\s+(\d+(?:[./]\d+)?)\s+(גרם|קילו|כפות|כף|כפיות|כפית|כוסות|כוס)(?:\s|$)',item)
        details.append({'raw':item,'quantity':match[1] if match else reverse[2] if reverse else 'UNKNOWN',
                        'unit':match[2] if match else reverse[3] if reverse else 'UNKNOWN',
                        'name':match[3] if match else reverse[1] if reverse else item})
    text=' '.join(instructions)
    equipment=[tool for tool in ['סכין','קרש חיתוך','קערה','צלחת','סיר','מחבת','תנור','מדחום'] if tool in text]
    missing=[]
    if not ingredients:missing.append('לא נמצאה רשימת רכיבים. הוסף אותה לפני תחילת העבודה.')
    if any(item['quantity']=='UNKNOWN' for item in details):missing.append('לא זוהתה כמות מפורשת לכל רכיב; בדוק והשלם לפי המקור.')
    if not equipment:missing.append('לא זוהה ציוד במפורש; יש להשלים אותו.')
    if not re.search(r'דק|שני|שעות|minutes?|seconds?|hours?',text,re.IGNORECASE):missing.append('לא נמצא זמן מפורש; בדוק במקור זמן או סימן מעבר לכל שלב.')
    return RecipeSnapshot(id='recipe_'+digest,title=clean(title)[:200] or 'המתכון שבחרתי',url=url,
        ingredients=ingredients,ingredient_details=details,equipment=equipment,missing_details=missing,source_sha256=source_hash,
        steps=[RecipeStep(id=f'recipe_step_{digest}_{index}',text=text,action_type=classify_step(text),
                         time_text=(re.search(r'\d+(?:[–-]\d+)?\s*(?:דקות|שניות|שעות|minutes?|seconds?|hours?)',text,re.IGNORECASE) or [''])[0]) for index,text in enumerate(instructions)],acquisition=acquisition)


def pasted_sections(text):
    """Headings define boundaries; unlabelled lines retain legacy instruction semantics."""
    ingredients,instructions=[],[]
    section='steps'
    for raw in text.splitlines():
        line=re.sub(r'^\s*[-*•]\s*','',raw).strip()
        if not line:continue
        heading=' '.join(line.strip('# :：').casefold().split())
        if heading in {'מצרכים','המצרכים','מרכיבים','המרכיבים','רכיבים','הרכיבים','חומרים','החומרים','ingredients'}:
            section='ingredients';continue
        if heading in {'הכנה','אופן הכנה','אופן ההכנה','הוראות הכנה','הוראות ההכנה','הוראות','שלבים','instructions','method','directions'}:
            section='steps';continue
        if section == 'steps':
            line = re.sub(r'^\d+[.)]\s+', '', line)
        (ingredients if section=='ingredients' else instructions).append(line)
    return ingredients,instructions


class RecipeHTML(HTMLParser):
    def __init__(self):super().__init__();self.inside=False;self.parts=[];self.scripts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='script' and dict(attrs).get('type','').split(';')[0].strip()=='application/ld+json':self.inside=True;self.parts=[]
    def handle_data(self,data):
        if self.inside:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='script' and self.inside:self.scripts.append(''.join(self.parts));self.inside=False


def recipe_nodes(value):
    if isinstance(value,list):
        for item in value:yield from recipe_nodes(item)
    elif isinstance(value,dict):
        types=value.get('@type',[]);types=[types] if isinstance(types,str) else types
        if 'Recipe' in types:yield value
        for item in value.values():
            if isinstance(item,(dict,list)):yield from recipe_nodes(item)


def instruction_text(value):
    if isinstance(value,str):
        lines=re.sub(r'</?br\s*/?>','\n',value,flags=re.IGNORECASE)
        return [re.sub(r'^\d+[.)]\s*','',part).strip() for part in re.split(r'\n+|(?<=\s)(?=\d+[.)]\s)',lines) if clean(part)]
    if isinstance(value,list):return [text for item in value for text in instruction_text(item)]
    if isinstance(value,dict):
        types=value.get('@type',[]);types=[types] if isinstance(types,str) else types
        return instruction_text(value.get('itemListElement') or value.get('text') or (value.get('name',[]) if 'HowToStep' in types else []))
    return []


def ingredient_lines(value):
    """Some publishers place the entire ingredient list in one HTML string."""
    if isinstance(value, list):
        return [line for item in value for line in ingredient_lines(item)]
    if not isinstance(value, str):
        return []
    text = re.sub(r'<br\s*/?>|</(?:li|p)>', '\n', unescape(value), flags=re.IGNORECASE)
    return [clean(line) for line in text.splitlines() if clean(line)]


class MakoInstructions(HTMLParser):
    """Numbered visible instructions supplement Mako's truncated Recipe JSON-LD."""
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.number = False
        self.parts = []
        self.items = []

    def handle_starttag(self, tag, attrs):
        if not self.depth:
            if tag == 'div' and 'numberingTypeElement' in dict(attrs).get('class', '').split():
                self.depth = 1
                self.parts = []
            return
        if tag not in {'br', 'img', 'hr', 'input', 'meta', 'link', 'wbr'}:
            self.depth += 1
        if tag == 'small':
            self.number = True
        if tag == 'br':
            self.parts.append(' ')

    def handle_data(self, data):
        if self.depth and not self.number:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if not self.depth or tag in {'br', 'img', 'hr', 'input', 'meta', 'link', 'wbr'}:
            return
        if tag == 'small':
            self.number = False
        self.depth -= 1
        if not self.depth:
            text = ' '.join(''.join(self.parts).split())
            if text:
                self.items.append(text)


def from_html(html,url):
    parser=RecipeHTML();parser.feed(html)
    for script in parser.scripts:
        try:data=json.loads(script)
        except ValueError:continue
        for recipe in recipe_nodes(data):
            instructions=instruction_text(recipe.get('recipeInstructions',[]))
            if instructions:
                ingredients=ingredient_lines(recipe.get('recipeIngredient',[]))
                if urlsplit(url).hostname in {'mako.co.il','www.mako.co.il'}:
                    visible = MakoInstructions();visible.feed(html)
                    if len(visible.items) > len(instructions):
                        instructions = visible.items
                if urlsplit(url).hostname in {'foodsdictionary.co.il','www.foodsdictionary.co.il'}:
                    products=FoodDictionaryIngredients();products.feed(html)
                    ingredients=products.items or ingredients
                return snapshot(recipe.get('name','המתכון שבחרתי'),url,ingredients,instructions,'structured_web')
    raise DomainError('RECIPE_IMPORT_FAILED','האתר לא סיפק הוראות בפורמט שניתן לקלוט. הדבק את הוראות ההכנה, שלב בכל שורה.',422)


class FoodDictionaryIngredients(HTMLParser):
    """Visible recipe ingredient rows, including amounts absent from JSON-LD."""
    def __init__(self):super().__init__();self.inside=False;self.parts=[];self.items=[]
    def handle_starttag(self,tag,attrs):
        classes=dict(attrs).get('class','').split()
        if tag=='li' and 'list-group-item' in classes:
            self.inside='sub-title' not in classes;self.parts=[]
    def handle_data(self,data):
        if self.inside:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='li' and self.inside:
            value=' '.join(re.sub(r'[\ue000-\uf8ff]','',' '.join(self.parts)).split())
            if value:self.items.append(value)
            self.inside=False


def allowed_url(url):
    url = url.strip().strip('\u200e\u200f\ufeff').strip()
    if '://' not in url:
        url = 'https://' + url
    try:
        parsed=urlsplit(url)
        valid=parsed.scheme in ('https','http') and parsed.hostname in HOSTS and not parsed.username and not parsed.password and parsed.port in (None,443)
    except ValueError:valid=False
    if not valid:
        raise DomainError('RECIPE_IMPORT_FAILED','קליטת קישור נתמכת כרגע באתרי המתכונים שבחיפוש. לאתר אחר: הדבק את הוראות ההכנה.',422)
    # Known legacy HTTP links are upgraded before any request is sent.
    return parsed._replace(scheme='https').geturl()


def import_recipe(body):
    if body.mode=='auto' and body.url.strip() and body.text.strip():
        raise DomainError('RECIPE_SOURCE_AMBIGUOUS','בחר קליטה מהקישור או ניתוח הטקסט המודבק.',422)
    if body.mode=='text' or (body.mode=='auto' and body.text.strip()):
        if body.url:
            parsed=urlsplit(body.url)
            if parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username or parsed.password:
                raise DomainError('RECIPE_IMPORT_FAILED','הקישור אינו תקין.',422)
        ingredients,instructions=pasted_sections(body.text)
        if ingredients and not instructions:
            raise DomainError('RECIPE_IMPORT_FAILED','נקלטה רשימת רכיבים בלבד. הוסף מתחתיה את הכותרת ״אופן הכנה״ ואת הוראות ההכנה לפני קליטת המתכון.',422)
        return snapshot(body.title,body.url,ingredients,instructions,'pasted')
    import httpx

    from app.model import tls_context
    url=allowed_url(body.url)
    try:
        with httpx.Client(verify=tls_context(),trust_env=False,timeout=12,follow_redirects=False) as client:
            for _ in range(4):
                with client.stream('GET',url,headers={'Accept':'text/html'}) as response:
                    if response.is_redirect:
                        target = urljoin(url,response.headers.get('Location',''))
                        try:
                            url = allowed_url(target)
                        except DomainError:
                            raise DomainError('RECIPE_ACCESS_BLOCKED','אתר המתכון מוכר, אך הפנה לדף בדיקת גישה או לכתובת שלא ניתן לקרוא. אפשר לפתוח את המתכון בדפדפן ולהעתיק לכאן את המצרכים וההכנה.',422) from None
                        continue
                    if response.status_code in (401,403,429):
                        raise DomainError('RECIPE_ACCESS_BLOCKED','אתר המתכון מוכר, אך חוסם כרגע קריאה אוטומטית. פתח את המתכון בדפדפן והעתק לכאן את המצרכים והוראות ההכנה.',422)
                    response.raise_for_status();parts=[];size=0
                    for part in response.iter_bytes():
                        size+=len(part)
                        if size>2_000_000:raise ValueError('Recipe page too large')
                        parts.append(part)
                    return from_html(b''.join(parts).decode(response.encoding or 'utf-8',errors='replace'),url)
    except DomainError:raise
    except (httpx.HTTPError,ValueError,OSError):pass
    raise DomainError('RECIPE_IMPORT_FAILED','לא ניתן לקרוא את האתר כרגע. אפשר להדביק את הוראות ההכנה כאן במקום הקישור.',422)
