"""Small, auditable rule packs. Patterns run on a matching copy."""

import re
from dataclasses import dataclass


def words(pattern: str, flags: int = re.IGNORECASE) -> re.Pattern[str]:
    return re.compile(rf'(?<!\w)(?:{pattern})(?!\w)', flags)


@dataclass(frozen=True)
class Rules:
    months: dict[str, int]
    date: re.Pattern[str]
    relative: re.Pattern[str]
    year: re.Pattern[str]
    person: re.Pattern[str]
    organization: re.Pattern[str]
    action: re.Pattern[str]
    qualifier: re.Pattern[str]
    boundary: re.Pattern[str]
    small_numbers: dict[str, str]


_CAP = r'[A-ZÀ-ÖØ-Þ][^\W\d_]*(?:[-’\'][A-ZÀ-ÖØ-Þ][^\W\d_]*)?'
_AR_WORD = r'[\u0621-\u063a\u0641-\u064a]+'
_DAY = r'(?P<day>\d{1,2})'
_YEAR = r'(?P<year>\d{4})'


def _rules(months, dates, relative, year_prefix, title, org, action, qualifier, boundary, small_numbers):
    month_map = {word.replace('_', ' '): i for i, aliases in enumerate(months.split(), 1)
                 for word in aliases.split('/')}
    month = '(?P<month>' + '|'.join(month_map) + ')'
    date = words(dates.format(day=_DAY, month=month, year=_YEAR))
    return Rules(month_map, date, words(relative), words(rf'(?:{year_prefix}) +{_YEAR}'),
                 words(title, 0), words(org, 0), words(action), words(qualifier), words(boundary),
                 {word: str(i) for i, aliases in enumerate(small_numbers.split(), 1)
                  for word in aliases.split('/')})


RULES = {
    'en': _rules(
        'january february march april may june july august september october november december',
        r'{month} +{day},? +{year}',
        r'yesterday|today|tomorrow|(?:last|next|this) (?:week|month|year|quarter)|\d+ (?:days?|weeks?|months?|years?) ago',
        r'in|since|during|by|from|until|before|after|between|year',
        rf'(?:Dr|Prof|Mr|Mrs|Ms)\.? +(?P<name>{_CAP}(?: +{_CAP})?)',
        rf'(?P<name>{_CAP}(?: +{_CAP}){{0,2}} +(?:Inc|Corp|Ltd|University))',
        r'developed|discovered|built|opened|closed|published|launched|acquired|sold|bought|recorded|weighs?|contains?|orbits?|can charge|increased|decreased|rose|fell|boils?|freezes?',
        r'at least|at most|up to|more than|less than|approximately|around|about|almost|only|not|can|could|may|must',
        r'in|at|on|since|during|by|from|for|with|to|after|before|because|although|and|or|but|that|which|who',
        'one two three four five six seven eight nine ten',
    ),
    'fr': _rules(
        'janvier février mars avril mai juin juillet août septembre octobre novembre décembre',
        r'{day} +{month} +{year}',
        r'hier|aujourd[’\']hui|demain|(?:la semaine|le mois|l[’\']année) (?:dernière|dernier|prochaine|prochain)|il y a \d+ (?:jours?|semaines?|mois|ans?)',
        r'en|depuis|pendant|avant|après|vers|entre',
        rf'(?:Dr|Dre|Pr|Mme|M)\.? +(?P<name>{_CAP}(?: +{_CAP})?)',
        rf'(?P<name>(?:Université|Institut|Société) +(?:(?:de|du|des) +)?{_CAP}(?: +{_CAP})?)',
        r'a (?:développé|découvert|ouvert|fermé|publié|lancé|acquis|vendu|acheté|enregistré)|ont (?:augmenté|baissé|développé|publié)|mesure|pèse|contient|produit|dure|bout|gèle',
        r'au moins|au plus|plus de|moins de|près de|environ|presque|seulement|jamais|ne|pas|peut',
        r'à|au|aux|en|dans|depuis|pendant|par|pour|avec|avant|après|et|ou|mais|que|qui|dont',
        'un/une deux trois quatre cinq six sept huit neuf dix',
    ),
    'ar': _rules(
        'يناير/كانون_الثاني فبراير/شباط مارس/اذار ابريل/نيسان مايو/ايار يونيو/حزيران يوليو/تموز اغسطس/اب سبتمبر/ايلول اكتوبر/تشرين_الاول نوفمبر/تشرين_الثاني ديسمبر/كانون_الاول',
        r'{day} +{month} +{year}',
        r'امس|اليوم|غدا|(?:الاسبوع|الشهر|العام|السنة) (?:الماضي|الماضية|القادم|القادمة)|منذ \d+ (?:ايام|اسابيع|اشهر|سنوات)',
        r'في|عام|سنة|منذ|خلال|قبل|بعد|بين',
        rf'(?:الدكتور|الدكتورة|الاستاذ|الاستاذة|د\.) +(?P<name>{_AR_WORD})',
        rf'(?P<name>(?:جامعة|شركة|موسسة|معهد) +{_AR_WORD})',
        r'طور|طورت|اكتشف|اكتشفت|بني|افتتح|افتتحت|نشر|نشرت|سجل|سجلت|باع|باعت|اطلق|اطلقت|بلغت|بلغ|ارتفع|ارتفعت|انخفض|انخفضت|يحتوي|تحتوي|يقع|تقع|يزن|تزن|يغلي|يتجمد',
        r'علي الاقل|علي الاكثر|اكثر من|اقل من|حوالي|نحو|تقريبا|فقط|لم|لن|ليس|ليست|يمكن',
        r'في|خلال|منذ|قبل|بعد|لمدة|مع|حول|علي|الي|و|او|لكن|الذي|التي',
        'واحد/واحدة اثنان/اثنتان ثلاثة/ثلاث اربعة/اربع خمسة/خمس ستة/ست سبعة/سبع ثمانية/ثمان تسعة/تسع عشرة/عشر',
    ),
}

NAMES = {
    'organization': ('MIT', 'NASA', 'UNESCO', 'CNRS', 'L’Oréal', 'Airbus', 'Microsoft', 'Google',
                     'OpenAI', 'World Health Organization', 'Organisation mondiale de la santé',
                     'جامعة القاهرة', 'شركة ارامكو', 'ارامكو', 'منظمة الصحة العالمية', 'ناسا', 'اليونسكو'),
    'location': ('Paris', 'Cairo', 'London', 'Londres', 'Montréal', 'Montreal', 'Berlin', 'New York',
                 'Dubai', 'Dubaï', 'القاهرة', 'باريس', 'لندن', 'دبي', 'الرياض', 'ابو ظبي'),
    'country': ('France', 'Canada', 'Egypt', 'Égypte', 'Germany', 'Allemagne', 'United States',
                'États-Unis', 'مصر', 'فرنسا', 'المانيا', 'كندا', 'السعودية', 'الولايات المتحدة'),
    'person': ('Marie Curie', 'Albert Einstein', 'ماري كوري', 'احمد زويل'),
    'named_entity': ('Mars', 'Jordan', 'Apple', 'Amazon', 'Orange'),
}

# Separate shared unit symbols from language-specific words.
SYMBOLS = {unit: unit for unit in 'km cm mm kg mg g m L mL °C °F kWh MW km/h m/s m² s h'.split()}
UNIT_WORDS = {
    'en': {'s': 'second seconds', 'min': 'minute minutes', 'h': 'hour hours', 'day': 'day days',
           'week': 'week weeks', 'month': 'month months', 'year': 'year years'},
    'fr': {'s': 'seconde secondes', 'min': 'minute minutes', 'h': 'heure heures', 'day': 'jour jours',
           'week': 'semaine semaines', 'month': 'mois', 'year': 'an ans'},
    'ar': {'km': 'كم كيلومتر', 'kg': 'كغ كيلوغرام', 's': 'ثانية ثوان', 'min': 'دقيقة دقائق',
           'h': 'ساعة ساعات', 'day': 'يوم ايام', 'week': 'اسبوع اسابيع', 'month': 'شهر اشهر',
           'year': 'سنة سنوات عام اعوام'},
}
DURATION_UNITS = frozenset({'s', 'min', 'h', 'day', 'week', 'month', 'year'})
CURRENCIES = {code: code for code in 'USD CAD EUR GBP EGP AED SAR JPY'.split()} | {
    '€': 'EUR', '£': None, '$': None, '¥': None,
}
