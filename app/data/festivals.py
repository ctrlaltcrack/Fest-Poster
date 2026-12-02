from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

RGB = Tuple[int, int, int]


@dataclass(frozen=True)
class FestivalPalette:
    bg_top: RGB
    bg_bottom: RGB
    accent_gold: RGB
    ribbon_bg: RGB
    dominant_mood: RGB
    # Unique per-style palettes so Campaign (1:1), Editorial (4:5), and Heritage (16:9) look genuinely distinct
    campaign_bg: RGB = (254, 245, 226)
    campaign_primary: RGB = (224, 92, 16)
    campaign_secondary: RGB = (28, 122, 62)
    editorial_jewel: RGB = (14, 77, 58)
    editorial_tint: RGB = (232, 244, 238)
    heritage_title: RGB = (168, 22, 34)
    heritage_sub: RGB = (18, 92, 54)


@dataclass(frozen=True)
class FestivalItem:
    id: str
    name: str
    short_title: str
    native_title_te: str
    native_title_hi: str
    category: str
    region: str
    lunar_date: str
    description: str
    palette: FestivalPalette
    hero_file: Optional[str] = None
    backdrop_file: Optional[str] = None
    campaign_quote: str = ""
    editorial_quote: str = ""
    editorial_motto: str = "Together In Joy"
    editorial_badges: Tuple[str, str, str] = ("TRADITION", "HARMONY", "PROSPERITY")
    editorial_pillars: Tuple[str, str, str, str] = ("CULTURE", "DEVOTION", "COMMUNITY", "BLESSINGS")
    heritage_top_wish: str = ""
    heritage_bottom_wish: str = ""
    heritage_motto: str = "CELEBRATING INDIAN HERITAGE"
    greetings: Dict[str, Dict[str, str]] = field(default_factory=dict)


DEFAULT_GREETINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "formal": "Wishing you and your family health, prosperity, and joy on this auspicious occasion!",
        "warm": "May this festive season fill your home with light, warmth, and cherished memories.",
        "joyful": "Celebrate with colors, laughter, and endless happiness! Warm Festive Greetings!",
    },
    "te": {
        "formal": "మీకు మరియు మీ కుటుంబ సభ్యులకు పండుగ శుభాకాంక్షలు!",
        "warm": "ఈ శుభ పండుగ మీ ఇంట సుఖశాంతులు మరియు ఆనందాలను నింపాలని కోరుకుంటున్నాను!",
        "joyful": "ఆనందాల వెలుగుల్లో సంతోషకరమైన పండుగ శుభాకాంక్షలు!",
    },
    "hi": {
        "formal": "आपको एवं आपके परिवार को इस पावन पर्व की हार्दिक शुभकामनाएँ!",
        "warm": "यह शुभ त्योहार आपके जीवन में सुख, शांति और समृद्धि लेकर आए।",
        "joyful": "खुशियों और उमंग से भरे त्योहार की ढेर सारी बधाई!",
    },
}


FESTIVALS: List[FestivalItem] = [
    FestivalItem(
        id="bathukamma",
        name="Happy Bathukamma",
        short_title="Bathukamma",
        native_title_te="బతుకమ్మ పండుగ శుభాకాంక్షలు",
        native_title_hi="बथुकम्मा पर्व की शुभकामनाएँ",
        category="Telangana State Floral Festival",
        region="Telangana",
        lunar_date="Ashvina Masam",
        description="Telangana's vibrant 9-day floral festival celebrating nature, womanhood, and Goddess Gauri.",
        palette=FestivalPalette(
            bg_top=(42, 14, 72),
            bg_bottom=(128, 22, 66),
            accent_gold=(255, 212, 92),
            ribbon_bg=(140, 18, 44),
            dominant_mood=(245, 190, 95),
            campaign_bg=(255, 243, 232),
            campaign_primary=(196, 30, 86),
            campaign_secondary=(236, 152, 18),
            editorial_jewel=(88, 20, 74),
            editorial_tint=(248, 236, 245),
            heritage_title=(176, 18, 68),
            heritage_sub=(184, 114, 12),
        ),
        hero_file="bathukamma.jpg",
        backdrop_file="bathukamma_royal.jpg",
        campaign_quote="Celebrate the blooming spirit of Telangana...\nColors of nature, songs of unity & devotion.",
        editorial_quote="“May Goddess Gauri bless every home with blooming health, grace, and endless floral joy.”",
        editorial_motto="Blooming With Grace",
        editorial_badges=("FLORAL GRACE", "UNITY", "PROSPERITY"),
        editorial_pillars=("THANGEDU BLOOM", "GAURAMMA PUJA", "FOLK HARMONY", "TELANGANA PRIDE"),
        heritage_top_wish="May the vibrant hues of Bathukamma\nfill your life with vitality,\nserenity and auspicious beginnings.",
        heritage_bottom_wish="May this Saddula Bathukamma bring\nhealth, abundance and boundless joy\nto you and your family.",
        heritage_motto="THE FLORAL PRIDE OF TELANGANA",
        greetings={
            "en": {
                "formal": "Wishing you a vibrant and prosperous Bathukamma!",
                "warm": "May Goddess Gauri bless your home with health, wealth, and joy.",
                "joyful": "Happy Bathukamma celebrations with songs, flowers, and colors!",
            },
            "te": {
                "formal": "మీకు మరియు మీ కుటుంబ సభ్యులకు సద్దుల బతుకమ్మ శుభాకాంక్షలు!",
                "warm": "తీరొక్క పూల సంబరం.. అందరికీ బతుకమ్మ పండుగ శుభాకాంక్షలు!",
                "joyful": "బతుకమ్మ బతుకమ్మ ఉయ్యాలో.. సంతోషాల వెలుగులు నింపాలమ్మ ఉయ్యాలో!",
            },
            "hi": {
                "formal": "बथुकम्मा के पावन पर्व पर हार्दिक शुभकामनाएँ!",
                "warm": "फूलों का यह उत्सव आपके जीवन में सुख और समृद्धि लाए।",
                "joyful": "रंग-बिरंगे फूलों के पर्व बथुकम्मा की बहुत-बहुत बधाई!",
            },
        },
    ),
    FestivalItem(
        id="sankranti",
        name="Happy Makara Sankranti",
        short_title="Sankranti",
        native_title_te="సంక్రాంతి పండుగ శుభాకాంక్షలు",
        native_title_hi="मकर संक्रांति की शुभकामनाएँ",
        category="Harvest & Kite Festival",
        region="Andhra Pradesh & Telangana",
        lunar_date="14th January",
        description="4-day Telugu harvest festival of Bhogi, Sankranti, Kanuma, vibrant Muggulu, and soaring kites.",
        palette=FestivalPalette(
            bg_top=(18, 62, 104),
            bg_bottom=(188, 86, 22),
            accent_gold=(255, 224, 102),
            ribbon_bg=(146, 36, 20),
            dominant_mood=(250, 188, 84),
            campaign_bg=(255, 248, 228),
            campaign_primary=(226, 98, 16),
            campaign_secondary=(18, 122, 114),
            editorial_jewel=(15, 76, 92),
            editorial_tint=(230, 243, 246),
            heritage_title=(196, 68, 14),
            heritage_sub=(18, 96, 86),
        ),
        hero_file="sankranti.jpg",
        campaign_quote="Soar high with new hopes and harvest joy...\nWarmth of Bhogi & sweetness of Pongali.",
        editorial_quote="“May the golden harvest sun bring abundant prosperity, warmth, and soaring dreams to your family.”",
        editorial_motto="Rising With The Sun",
        editorial_badges=("ABUNDANCE", "GRATITUDE", "NEW HORIZONS"),
        editorial_pillars=("BHOGI WARMTH", "MUGGU ARTISTRY", "HARVEST BOUNTY", "SOARING KITES"),
        heritage_top_wish="May the auspicious Uttarayana sun\nilluminate your path with success,\nwarmth and joyful beginnings.",
        heritage_bottom_wish="Wishing you a bountiful Bhogi,\nMakara Sankranti and Kanuma filled\nwith sweetness and harmony.",
        heritage_motto="THE JOY OF GOLDEN HARVEST",
        greetings={
            "en": {
                "formal": "Wishing you a very Happy Makar Sankranti and Pongal!",
                "warm": "May the harvest festival bring abundance and joy to your hearth.",
                "joyful": "Fly high with joy this festive season! Happy Sankranti!",
            },
            "te": {
                "formal": "మీకు మరియు మీ కుటుంబ సభ్యులకు సంక్రాంతి పండుగ శుభాకాంక్షలు!",
                "warm": "భోగి మంటల వెలుగులు.. సంక్రాంతి ముగ్గుల రంగులు.. శుభ సంక్రాంతి!",
                "joyful": "ఆనందాల హరివిల్లు సంక్రాంతి శుభాకాంక్షలు!",
            },
            "hi": {
                "formal": "मकर संक्रांति के पावन पर्व की हार्दिक शुभकामनाएँ!",
                "warm": "यह फसल उत्सव आपके जीवन में नई उमंग और खुशहाली लाए।",
                "joyful": "शुभ संक्रांति! पतंगों की तरह आपकी खुशियाँ भी आसमान छूएँ।",
            },
        },
    ),
    FestivalItem(
        id="ugadi",
        name="Happy Ugadi",
        short_title="Ugadi",
        native_title_te="ఉగాది శుభాకాంక్షలు",
        native_title_hi="उगादि की हार्दिक शुभकामनाएँ",
        category="Telugu New Year",
        region="Andhra Pradesh & Telangana",
        lunar_date="Chaitra Shukla 1",
        description="Telugu & Kannada New Year embracing the six tastes of Ugadi Pachadi and fresh new beginnings.",
        palette=FestivalPalette(
            bg_top=(20, 70, 44),
            bg_bottom=(138, 78, 18),
            accent_gold=(255, 224, 96),
            ribbon_bg=(126, 28, 30),
            dominant_mood=(238, 198, 86),
            campaign_bg=(248, 250, 232),
            campaign_primary=(32, 124, 58),
            campaign_secondary=(214, 132, 14),
            editorial_jewel=(16, 78, 52),
            editorial_tint=(233, 245, 236),
            heritage_title=(182, 86, 12),
            heritage_sub=(18, 98, 52),
        ),
        hero_file="ugadi.jpg",
        campaign_quote="Embrace every flavor of life with courage...\nSix tastes of wisdom, joy & a bright New Year.",
        editorial_quote="“May this auspicious Telugu New Year bring balanced wisdom, sweet milestones, and vibrant health.”",
        editorial_motto="New Year, Fresh Horizons",
        editorial_badges=("NEW BEGINNINGS", "WISDOM", "PROSPERITY"),
        editorial_pillars=("SHADRUCHULU", "MANGO TORAN", "PANCHANGAM", "GOLDEN FUTURE"),
        heritage_top_wish="May the six flavors of Ugadi Pachadi\nbless your journey with resilience,\njoy and timeless prosperity.",
        heritage_bottom_wish="Wishing you and your loved ones\na peaceful, healthy and successful\nTelugu New Year ahead.",
        heritage_motto="WELCOMING AN AUSPICIOUS NEW YEAR",
        greetings={
            "en": {
                "formal": "Wishing you a prosperous and auspicious Ugadi New Year!",
                "warm": "May this Ugadi bring sweet moments, good health, and abundant success.",
                "joyful": "New year, new hopes, new beginnings! Happy Ugadi!",
            },
            "te": {
                "formal": "మీకు మరియు మీ కుటుంబ సభ్యులకు శ్రీ ఉగాది శుభాకాంక్షలు!",
                "warm": "షడ్రుచుల సమ్మేళనంతో మీ జీవితం ఆనందమయం కావాలి.. శుభ ఉగాది!",
                "joyful": "కొత్త ఆశలతో, కొత్త వెలుగులతో హ్యాపీ ఉగాది!",
            },
            "hi": {
                "formal": "नववर्ष उगादि के पावन अवसर पर हार्दिक शुभकामनाएँ!",
                "warm": "यह नया वर्ष आपके जीवन में नई खुशियाँ और सफलता लेकर आए।",
                "joyful": "उगादि की ढेर सारी बधाइयाँ!",
            },
        },
    ),
    FestivalItem(
        id="diwali",
        name="Happy Diwali",
        short_title="Diwali",
        native_title_te="దీపావళి శుభాకాంక్షలు",
        native_title_hi="शुभ दीपावली",
        category="Festival of Lights",
        region="Pan-India",
        lunar_date="Kartika Amavasya",
        description="The grand festival of lights celebrating triumph of radiance, hope, and wealth over darkness.",
        palette=FestivalPalette(
            bg_top=(24, 15, 62),
            bg_bottom=(74, 22, 68),
            accent_gold=(255, 215, 88),
            ribbon_bg=(148, 22, 34),
            dominant_mood=(255, 195, 85),
            campaign_bg=(255, 245, 224),
            campaign_primary=(198, 42, 24),
            campaign_secondary=(226, 154, 16),
            editorial_jewel=(34, 24, 86),
            editorial_tint=(238, 236, 250),
            heritage_title=(176, 22, 34),
            heritage_sub=(188, 122, 16),
        ),
        hero_file="diwali.jpg",
        backdrop_file="festive_oval_frame.jpg",
        campaign_quote="Light a lamp of hope, peace & togetherness...\nLet every home sparkle with prosperity.",
        editorial_quote="“May the radiance of a thousand diyas illuminate your life with peace, success, and lasting joy.”",
        editorial_motto="Where Light Leads The Way",
        editorial_badges=("RADIANCE", "PROSPERITY", "PEACE"),
        editorial_pillars=("GLOWING DIYAS", "LAKSHMI BLESSINGS", "SWEET HARMONY", "BRIGHT FUTURE"),
        heritage_top_wish="May the divine glow of Deepavali\ndispel every shadow and fill your\nlife with courage and brilliance.",
        heritage_bottom_wish="May this Festival of Lights bring\nendless wealth, good health and\nhappiness to your entire family.",
        heritage_motto="THE VICTORY OF LIGHT OVER DARKNESS",
        greetings={
            "en": {
                "formal": "Wishing you and your family a blessed and prosperous Diwali!",
                "warm": "May the light of diyas illuminate your life with peace and happiness.",
                "joyful": "Happy Diwali! May your year shine with sparkle and sweet memories!",
            },
            "te": {
                "formal": "మీకు మరియు మీ కుటుంబ సభ్యులకు దీపావళి శుభాకాంక్షలు!",
                "warm": "దివ్య దీపాల కాంతులు మీ ఇంట సుఖశాంతులు నింపాలి.. శుభ దీపావళి!",
                "joyful": "దీపాల వెలుగుల్లో ఆనందాల దీపావళి శుభాకాంక్షలు!",
            },
            "hi": {
                "formal": "दीपावली के पावन अवसर पर आपको एवं आपके परिवार को हार्दिक शुभकामनाएँ!",
                "warm": "दीपों का यह पावन पर्व आपके जीवन में सुख, शांति और समृद्धि लाए।",
                "joyful": "शुभ दीपावली! आपके घर में खुशियों की बहार आए।",
            },
        },
    ),
    FestivalItem(
        id="bonalu",
        name="Happy Bonalu",
        short_title="Bonalu",
        native_title_te="బోనాలు పండుగ శుభాకాంక్షలు",
        native_title_hi="बोनालु पर्व की शुभकामनाएँ",
        category="Telangana Heritage Festival",
        region="Telangana (Hyderabad & Secunderabad)",
        lunar_date="Ashada Masam",
        description="Sacred Mahankali thanksgiving festival celebrated across Golconda, Secunderabad, and Old City.",
        palette=FestivalPalette(
            bg_top=(76, 14, 24),
            bg_bottom=(168, 72, 16),
            accent_gold=(255, 214, 72),
            ribbon_bg=(136, 16, 28),
            dominant_mood=(250, 184, 74),
            campaign_bg=(255, 246, 222),
            campaign_primary=(192, 24, 38),
            campaign_secondary=(218, 146, 12),
            editorial_jewel=(114, 18, 34),
            editorial_tint=(250, 236, 238),
            heritage_title=(172, 18, 32),
            heritage_sub=(180, 108, 12),
        ),
        hero_file="bonalu.jpg",
        campaign_quote="Sacred gratitude to Goddess Mahankali...\nTurmeric, neem & devotion protecting every home.",
        editorial_quote="“May Goddess Mahankali shower divine protection, vitality, and abundance upon your family.”",
        editorial_motto="Blessed & Protected",
        editorial_badges=("DEVOTION", "PROTECTION", "WELLBEING"),
        editorial_pillars=("SACRED BONAM", "NEEM PURITY", "TEMPLE BELLS", "DIVINE GRACE"),
        heritage_top_wish="May the divine blessings of\nGoddess Mahankali protect your home\nwith strength and serenity.",
        heritage_bottom_wish="Wishing you and your loved ones\na joyous, healthy and auspicious\nAshada Masam Bonalu festival.",
        heritage_motto="DEVOTION & HERITAGE OF TELANGANA",
        greetings={
            "en": {
                "formal": "Wishing you and your family divine blessings on Ashada Bonalu!",
                "warm": "May Goddess Mahankali protect your home with health, strength, and peace.",
                "joyful": "Celebrate the spirit of Telangana! Warm Bonalu Greetings!",
            },
            "te": {
                "formal": "లష్కర్ బోనాల మహోత్సవ శుభాకాంక్షలు! అమ్మవారి ఆశీస్సులు మీపై ఉండాలి.",
                "warm": "ఆషాఢ మాస బోనాల పండుగ మీ కుటుంబానికి ఆరోగ్యం, ఐశ్వర్యం ప్రసాదించాలి!",
                "joyful": "తెలంగాణ సంస్కృతికి ప్రతీకైన బోనాల పండుగ శుభాకాంక్షలు!",
            },
            "hi": {
                "formal": "बोनालु महापर्व के पावन अवसर पर हार्दिक शुभकामनाएँ!",
                "warm": "माँ महाकाली की कृपा से आपका परिवार सदा स्वस्थ और खुशहाल रहे।",
                "joyful": "तेलंगाना के पावन पर्व बोनालु की ढेर सारी बधाई!",
            },
        },
    ),
    FestivalItem(
        id="vinayaka_chavithi",
        name="Happy Vinayaka Chavithi",
        short_title="Vinayaka Chavithi",
        native_title_te="వినాయక చవితి శుభాకాంక్షలు",
        native_title_hi="गणेश चतुर्थी की शुभकामनाएँ",
        category="Devotional",
        region="Pan-India & AP/Telangana",
        lunar_date="Bhadrapada Shukla 4",
        description="Celebrating Lord Ganesha, the remover of obstacles and harbinger of wisdom and fresh starts.",
        palette=FestivalPalette(
            bg_top=(86, 22, 18),
            bg_bottom=(184, 78, 16),
            accent_gold=(255, 218, 92),
            ribbon_bg=(128, 20, 26),
            dominant_mood=(250, 188, 78),
            campaign_bg=(255, 246, 228),
            campaign_primary=(208, 74, 18),
            campaign_secondary=(18, 104, 62),
            editorial_jewel=(14, 77, 58),
            editorial_tint=(232, 244, 238),
            heritage_title=(172, 24, 34),
            heritage_sub=(18, 96, 56),
        ),
        campaign_quote="May Vighnaharta clear every obstacle...\nWisdom, harmony and auspicious new journeys.",
        editorial_quote="“May Lord Ganesha remove all obstacles and bring good health, happiness, and success to every home.”",
        editorial_motto="Wisdom & New Beginnings",
        editorial_badges=("WISDOM", "HARMONY", "SUCCESS"),
        editorial_pillars=("AUSPICIOUS START", "DEVOTION", "PROSPERITY", "TOGETHERNESS"),
        heritage_top_wish="May Lord Ganesha bless your\nendeavors with clarity, wisdom\nand obstacle-free success.",
        heritage_bottom_wish="Wishing you and your family\na joyful and blessed\nVinayaka Chavithi.",
        heritage_motto="REMOVER OF OBSTACLES",
        greetings=DEFAULT_GREETINGS,
    ),
    FestivalItem(
        id="vijayadashami",
        name="Happy Vijayadashami",
        short_title="Vijayadashami",
        native_title_te="విజయదశమి శుభాకాంక్షలు",
        native_title_hi="विजयादशमी की शुभकामनाएँ",
        category="Victory & Heritage",
        region="AP, Telangana & Pan-India",
        lunar_date="Ashvina Shukla 10",
        description="Celebrating dharma, courage, Jammi leaf exchange, and the eternal triumph of good over evil.",
        palette=FestivalPalette(
            bg_top=(68, 16, 26),
            bg_bottom=(154, 48, 22),
            accent_gold=(255, 214, 84),
            ribbon_bg=(110, 16, 28),
            dominant_mood=(248, 178, 82),
            campaign_bg=(255, 246, 224),
            campaign_primary=(184, 32, 28),
            campaign_secondary=(22, 108, 56),
            editorial_jewel=(102, 22, 34),
            editorial_tint=(248, 238, 234),
            heritage_title=(168, 20, 32),
            heritage_sub=(16, 92, 54),
        ),
        campaign_quote="Celebrate courage, truth & righteous victory...\nSharing golden Jammi leaves & warm blessings.",
        editorial_quote="“May the triumph of truth inspire bold milestones, strength, and enduring prosperity.”",
        editorial_motto="Victory Of Good Over Evil",
        editorial_badges=("COURAGE", "TRUTH", "VICTORY"),
        editorial_pillars=("DHARMA TRIUMPH", "AYUDHA PUJA", "JAMMI BLESSING", "NEW SUCCESS"),
        heritage_top_wish="May the victory of truth over evil\nfill your life with courage,\npositivity and new beginnings.",
        heritage_bottom_wish="May this Vijayadashami bring\nsuccess, happiness and prosperity\nto you and your family.",
        heritage_motto="THE VICTORY OF GOOD OVER EVIL",
        greetings={
            "en": {
                "formal": "Wishing you victory, wisdom, and prosperity this Vijayadashami!",
                "warm": "May good always triumph in your life. Warm Dussehra greetings!",
                "joyful": "Celebrate the spirit of victory and joy! Happy Dussehra!",
            },
            "te": {
                "formal": "మీకు మరియు మీ కుటుంబ సభ్యులకు విజయదశమి శుభాకాంక్షలు!",
                "warm": "అమ్మవారి కరుణాకటాక్షాలు మీపై ఎల్లప్పుడూ ఉండాలి.. శుభ దసరా!",
                "joyful": "విజయాలు, సంతోషాలతో కూడిన దసరా శుభాకాంక్షలు!",
            },
            "hi": {
                "formal": "विजयादशमी एवं दशहरा के पावन पर्व की हार्दिक शुभकामनाएँ!",
                "warm": "सत्य की विजय का यह पर्व आपके जीवन में सुख और यश लाए।",
                "joyful": "शुभ दशहरा! आपका हर दिन विजयी और आनंदमय हो।",
            },
        },
    ),
    FestivalItem(
        id="sri_rama_navami",
        name="Happy Sri Rama Navami",
        short_title="Sri Rama Navami",
        native_title_te="శ్రీరామ నవమి శుభాకాంక్షలు",
        native_title_hi="श्री राम नवमी की शुभकामनाएँ",
        category="Devotional",
        region="Bhadrachalam, Vontimitta & Pan-India",
        lunar_date="Chaitra Shukla 9",
        description="Celestial Sita Rama Kalyana Mahotsavam celebrated with Muthyala Talambralu, Panakam & Vadapappu.",
        palette=FestivalPalette(
            bg_top=(92, 34, 14),
            bg_bottom=(186, 92, 20),
            accent_gold=(255, 220, 96),
            ribbon_bg=(136, 28, 22),
            dominant_mood=(252, 192, 82),
            campaign_bg=(255, 247, 228),
            campaign_primary=(214, 92, 16),
            campaign_secondary=(146, 28, 32),
            editorial_jewel=(122, 42, 18),
            editorial_tint=(250, 240, 230),
            heritage_title=(182, 42, 20),
            heritage_sub=(188, 126, 16),
        ),
        greetings=DEFAULT_GREETINGS,
    ),
    FestivalItem(
        id="holi",
        name="Happy Holi",
        short_title="Holi",
        native_title_te="హోలీ పండుగ శుభాకాంక్షలు",
        native_title_hi="होली की हार्दिक शुभकामनाएँ",
        category="Festival of Colors",
        region="Pan-India",
        lunar_date="Phalguna Purnima",
        description="Joyous spring celebration of vibrant colors, friendship, music, and togetherness.",
        palette=FestivalPalette(
            bg_top=(94, 20, 96),
            bg_bottom=(208, 66, 94),
            accent_gold=(255, 232, 108),
            ribbon_bg=(132, 22, 86),
            dominant_mood=(245, 175, 195),
            campaign_bg=(255, 242, 248),
            campaign_primary=(206, 36, 118),
            campaign_secondary=(26, 148, 172),
            editorial_jewel=(122, 20, 96),
            editorial_tint=(250, 236, 246),
            heritage_title=(196, 24, 104),
            heritage_sub=(22, 122, 148),
        ),
        greetings=DEFAULT_GREETINGS,
    ),
    FestivalItem(
        id="telangana_formation_day",
        name="Telangana Formation Day",
        short_title="Telangana Day",
        native_title_te="తెలంగాణ అవతరణ దినోత్సవ శుభాకాంక్షలు",
        native_title_hi="तेलंगाना स्थापना दिवस की शुभकामनाएँ",
        category="State Celebration",
        region="Telangana",
        lunar_date="2nd June",
        description="Commemorating Telangana statehood, Kakatiya Kala Thoranam heritage, and people's pride.",
        palette=FestivalPalette(
            bg_top=(86, 16, 62),
            bg_bottom=(174, 34, 96),
            accent_gold=(255, 218, 96),
            ribbon_bg=(138, 18, 72),
            dominant_mood=(242, 180, 145),
            campaign_bg=(255, 243, 248),
            campaign_primary=(196, 24, 96),
            campaign_secondary=(28, 122, 64),
            editorial_jewel=(114, 18, 74),
            editorial_tint=(250, 236, 244),
            heritage_title=(182, 20, 88),
            heritage_sub=(18, 102, 58),
        ),
        greetings=DEFAULT_GREETINGS,
    ),
    FestivalItem(
        id="international_yoga_day",
        name="International Yoga Day",
        short_title="Yoga Day",
        native_title_te="అంతర్జాతీయ యోగా దినోత్సవం",
        native_title_hi="अंतर्राष्ट्रीय योग दिवस",
        category="Wellness & National",
        region="Global & Pan-India",
        lunar_date="21st June",
        description="Celebrating mind-body harmony, pranayama, and lifelong wellness through Yoga.",
        palette=FestivalPalette(
            bg_top=(18, 72, 68),
            bg_bottom=(198, 98, 22),
            accent_gold=(255, 218, 92),
            ribbon_bg=(214, 88, 16),
            dominant_mood=(248, 186, 98),
            campaign_bg=(254, 246, 224),
            campaign_primary=(226, 92, 14),
            campaign_secondary=(22, 126, 56),
            editorial_jewel=(16, 86, 74),
            editorial_tint=(232, 246, 242),
            heritage_title=(202, 82, 14),
            heritage_sub=(20, 104, 62),
        ),
        campaign_quote="Live Long And Live Healthy...\nEach Aasan A Day, Keeps The Illness Away.",
        greetings=DEFAULT_GREETINGS,
    ),
    FestivalItem(
        id="eid",
        name="Eid Mubarak",
        short_title="Eid Mubarak",
        native_title_te="ఈద్ ముబారక్",
        native_title_hi="ईद मुबारक",
        category="Harmony & Peace",
        region="Pan-India & Global",
        lunar_date="Shawwal / Dhu al-Hijjah",
        description="Celebration of gratitude, peace, generosity, and family togetherness.",
        palette=FestivalPalette(
            bg_top=(12, 46, 48),
            bg_bottom=(18, 92, 76),
            accent_gold=(248, 216, 112),
            ribbon_bg=(14, 68, 56),
            dominant_mood=(220, 205, 145),
            campaign_bg=(242, 250, 246),
            campaign_primary=(16, 108, 78),
            campaign_secondary=(198, 152, 34),
            editorial_jewel=(12, 68, 56),
            editorial_tint=(232, 246, 241),
            heritage_title=(14, 92, 68),
            heritage_sub=(188, 140, 28),
        ),
        greetings=DEFAULT_GREETINGS,
    ),
    FestivalItem(
        id="christmas",
        name="Merry Christmas",
        short_title="Christmas",
        native_title_te="క్రిస్మస్ శుభాకాంక్షలు",
        native_title_hi="क्रिसमस की शुभकामनाएँ",
        category="Winter Celebration",
        region="Pan-India & Global",
        lunar_date="25th December",
        description="Warm winter celebration of love, giving, starlight, and joyful cheer.",
        palette=FestivalPalette(
            bg_top=(16, 44, 34),
            bg_bottom=(116, 20, 30),
            accent_gold=(255, 222, 120),
            ribbon_bg=(138, 18, 28),
            dominant_mood=(240, 185, 130),
            campaign_bg=(252, 246, 240),
            campaign_primary=(176, 22, 34),
            campaign_secondary=(18, 96, 52),
            editorial_jewel=(16, 74, 46),
            editorial_tint=(236, 246, 240),
            heritage_title=(168, 20, 32),
            heritage_sub=(18, 94, 50),
        ),
        greetings=DEFAULT_GREETINGS,
    ),
]

FESTIVALS_BY_ID: Dict[str, FestivalItem] = {f.id: f for f in FESTIVALS}


def get_festival(festival_id: str) -> FestivalItem:
    return FESTIVALS_BY_ID.get(festival_id.lower(), FESTIVALS_BY_ID["bathukamma"])


def get_greeting_text(festival_id: str, language: str = "en", tone: str = "warm") -> str:
    festival = get_festival(festival_id)
    lang = language.lower() if language.lower() in ("en", "te", "hi") else "en"
    t = tone.lower() if tone.lower() in ("formal", "warm", "joyful") else "warm"
    lang_map = festival.greetings.get(lang) or DEFAULT_GREETINGS[lang]
    return lang_map.get(t) or DEFAULT_GREETINGS[lang]["warm"]
