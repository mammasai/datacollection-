"""Shared vocabularies and number formatting for the DZ-I2S dataset.

All content is fictional. Place names are public Algerian wilaya names used only as
category labels; every numeric value is randomly generated and does NOT describe
real statistics.
"""

DATASET_NAME = "DZ-I2S"
ID_PREFIX = "DZI2S_"
COLLECTED_ON = "2026-12-02"

WILAYAS = [
    ("الوادي", "El Oued"), ("بسكرة", "Biskra"), ("ورقلة", "Ouargla"),
    ("غرداية", "Ghardaïa"), ("أدرار", "Adrar"), ("تمنراست", "Tamanrasset"),
    ("الجزائر", "Alger"), ("وهران", "Oran"), ("قسنطينة", "Constantine"),
    ("سطيف", "Sétif"), ("تلمسان", "Tlemcen"), ("بشار", "Béchar"),
    ("الأغواط", "Laghouat"), ("تقرت", "Touggourt"), ("المغير", "El M'Ghair"),
]

# Algerian (Maghreb) month names in Arabic, French month names
MONTHS = [
    ("جانفي", "janvier"), ("فيفري", "février"), ("مارس", "mars"), ("أفريل", "avril"),
    ("ماي", "mai"), ("جوان", "juin"), ("جويلية", "juillet"), ("أوت", "août"),
    ("سبتمبر", "septembre"), ("أكتوبر", "octobre"), ("نوفمبر", "novembre"), ("ديسمبر", "décembre"),
]

DATE_VARIETIES = [("دقلة نور", "Deglet Nour"), ("غرس", "Ghars"), ("دقلة بيضاء", "Degla Beida"),
                  ("مش دقلة", "Mech Degla"), ("تانتبوشت", "Tantbouchte")]

DEPARTMENTS = [("الإعلام الآلي", "Informatique"), ("الرياضيات", "Mathématiques"),
               ("الفيزياء", "Physique"), ("الكيمياء", "Chimie"), ("البيولوجيا", "Biologie"),
               ("الفلاحة", "Agronomie"), ("الري", "Hydraulique"), ("الهندسة المدنية", "Génie civil")]

SPECIALTIES = {
    "Informatique": [("الذكاء الاصطناعي", "Intelligence artificielle"), ("الأنظمة الموزعة", "Systèmes distribués"), ("الشبكات", "Réseaux")],
    "Mathématiques": [("التحليل", "Analyse"), ("الإحصاء", "Statistique"), ("الجبر", "Algèbre")],
    "Physique": [("فيزياء المواد", "Physique des matériaux"), ("الطاقات المتجددة", "Énergies renouvelables")],
    "Chimie": [("الكيمياء التحليلية", "Chimie analytique"), ("كيمياء المواد", "Chimie des matériaux")],
    "Biologie": [("علم البيئة", "Écologie"), ("علم الأحياء الدقيقة", "Microbiologie")],
    "Agronomie": [("إنتاج نباتي", "Production végétale"), ("زراعة النخيل", "Phoeniciculture")],
    "Hydraulique": [("الموارد المائية", "Ressources hydriques"), ("التطهير", "Assainissement")],
    "Génie civil": [("الهياكل", "Structures"), ("المنشآت القاعدية", "Infrastructures")],
}

PRODUCTS = [("سميد (كغ)", "Semoule (kg)"), ("حليب (ل)", "Lait (L)"), ("زيت (ل)", "Huile (L)"),
            ("سكر (كغ)", "Sucre (kg)"), ("قهوة (250غ)", "Café (250 g)"), ("عدس (كغ)", "Lentilles (kg)"),
            ("أرز (كغ)", "Riz (kg)"), ("طماطم (كغ)", "Tomates (kg)"), ("تمر (كغ)", "Dattes (kg)"),
            ("خبز", "Pain"), ("ماء معدني (1.5ل)", "Eau minérale (1,5 L)"), ("شاي (500غ)", "Thé (500 g)")]

MODULES = [("الخوارزميات", "Algorithmique"), ("قواعد البيانات", "Bases de données"),
           ("الرؤية الحاسوبية", "Vision par ordinateur"), ("التعلم الآلي", "Apprentissage automatique"),
           ("الشبكات", "Réseaux"), ("الإحصاء", "Statistique"), ("اللغة الإنجليزية", "Anglais")]

FIRST_NAMES = [("أمينة", "Amina"), ("سارة", "Sara"), ("ياسين", "Yacine"), ("نور الهدى", "Nour El Houda"),
               ("إسحاق", "Ishak"), ("مريم", "Meriem"), ("أيمن", "Aymen"), ("خديجة", "Khadidja"),
               ("رياض", "Riad"), ("هاجر", "Hadjer"), ("أنيس", "Anis"), ("إيمان", "Imane")]
LAST_NAMES = [("فيكتيف", "Fictif"), ("نموذجي", "Modèle"), ("تجريبي", "Essai"), ("مثالي", "Exemple"),
              ("افتراضي", "Virtuel"), ("وهمي", "Fantôme")]  # deliberately non-real surnames

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def fmt_number(value, decimals, locale, digit_style, thousands=True):
    """Render a number as text.

    locale 'fr': thin space thousands separator, comma decimal (e.g. 12 345,6)
    locale 'ar': western digits use '.' decimal and ',' thousands unless digit_style is
    'eastern', in which case Arabic-Indic digits with U+066B decimal and U+066C thousands.
    """
    neg = value < 0
    v = abs(value)
    s = f"{v:,.{decimals}f}" if thousands else f"{v:.{decimals}f}"
    if locale == "fr":
        s = s.replace(",", " ").replace(".", ",")
    elif digit_style == "eastern":
        s = s.replace(",", "٬").replace(".", "٫").translate(AR_DIGITS)
    if neg:
        s = "-" + s
    return s


def parse_number(text):
    """Inverse of fmt_number for every format produced above (used by validators)."""
    t = text.strip()
    t = t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    t = t.replace("٬", "").replace(" ", "").replace(" ", "")
    t = t.replace("٫", ".")
    if "," in t and "." not in t and t.count(",") == 1 and len(t.split(",")[1]) != 3:
        t = t.replace(",", ".")  # french decimal comma
    elif "," in t and "." not in t and t.count(",") == 1 and len(t.split(",")[1]) == 3 and len(t.split(",")[0]) <= 3:
        # ambiguous: '1,234' (western thousands). Validators always know the locale; prefer thousands
        t = t.replace(",", "")
    else:
        t = t.replace(",", "")
    t = t.rstrip("%")
    return float(t)


def pick_label(pair, lang):
    ar, fr = pair
    if lang == "ar":
        return ar
    if lang == "fr":
        return fr
    return f"{ar} / {fr}"
