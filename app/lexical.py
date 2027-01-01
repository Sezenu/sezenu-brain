"""Local passage retrieval over caller-selected notes. No persistent search state."""

from collections import Counter, defaultdict
from functools import lru_cache
from heapq import heappush, heappushpop
from math import ceil, log
from pathlib import Path
import json
import os
import re
import stat
import unicodedata


# Conversational scaffolding for the default query language. Keep unfamiliar text.
_GENERIC = set("""
a an and are as at be by can could did do does for from had has have how i in is
it its me my of on or our should that the this to was we were what when where
which who why will with would you your again also back check choose continue
decide describe done earlier explain first get give go hello help hey hi just
last latest let look make memory more new next no now note notes ok okay please
previous project recall remember see show start still task tasks thank thanks
time today try update use work yes yesterday yep sure great got fine proceed ahead
""".split())
_WORD = re.compile(r"[^\W_]+(?:-[^\W_]+)*")
_ID = re.compile(r"(?:[a-z][a-z0-9]*(?:-[a-z0-9]+)*-[0-9][a-z0-9]*|[a-f0-9]{12})\Z")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DASH = str.maketrans("‐‑‒–—−", "------")
_MAX_DICT = 65536
# Scripts written without spaces. A run becomes overlapping pairs, so a word matches inside a sentence.
_DENSE = re.compile("([\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+)")
_KANA = re.compile("[\u3040-\u309f]+")
# Letters that Unicode does not split into a base letter and a mark. People type them without the mark.
UNACCENTED = str.maketrans("łøđı", "lodi")


def _fold(text):
    if text.isascii():
        return text.lower()
    folded = unicodedata.normalize("NFKD", text.casefold().translate(_DASH))
    marks = {ord(c): None for c in set(folded) if unicodedata.combining(c)}
    return unicodedata.normalize("NFC", folded.translate(marks)).translate(UNACCENTED)


def _split(run):
    """The words of one unbroken run of letters, digits and hyphens."""
    for word in (run,) if run.isascii() else _DENSE.split(run):
        if _DENSE.fullmatch(word):
            if len(word) <= 2 or _KANA.fullmatch(word):
                if len(word) <= 96:
                    yield word
            else:
                yield from (word[i:i + 2] for i in range(len(word) - 1))
        elif 0 < len(word) <= 96:
            word = word.strip("-")
            # A date is one word. Its year alone would match every dated title.
            if _ID.fullmatch(word) or _DATE.fullmatch(word):
                yield word
            else:
                yield from filter(None, word.split("-"))


def _tokens(text):
    for run in _WORD.findall(_fold(text)):
        yield from _split(run)


def _bag(text, table, known):
    """The distinct terms of a text. Notes share most of their words, so known keeps how each run was split."""
    if table:
        return set(_terms(text, table))
    found = set()
    for run in set(_WORD.findall(_fold(text))):
        words = known.get(run)
        if words is None:
            words = known[run] = tuple(filter(_useful, _split(run)))
        found.update(words)
    return found


# The first letters of each month's name, in about 25 languages.
_MONTHS = tuple("|".join(sorted({_fold(name) for name in row.split()}, key=lambda name: (-len(name), name))) for row in (
    "januar janvier enero janeiro gennaio stycz leden ledna tammiku ocak ianuarie янв січ ιανουαρ يناير ינואר जनवरी",
    "februar fevrier febrero fevereiro febbraio luty lutego unor helmiku subat februarie фев лют φεβρουαρ فبراير פברואר फरवरी",
    "march mars marzo marco marzec marca marz maart brezen brezna maaliskuu mart maret marcius марта март берез μαρτ مارس מרץ मार्च",
    "april avril abril aprile kwiet duben dubna huhtiku nisan aprilie апр квіт απριλ ابريل אפריל अप्रैल",
    "may mai mayo maio maggio maj maja kveten kvetna toukoku mayis mei majus мая маи трав μαι مايو מאי मई",
    "june juin junio junho giugno czerw cerven cervna kesaku haziran iunie juni junius июн черв ιουν يونيو יוני जून",
    "july juillet julio julho luglio lipiec lipca cervenec cervence heinaku temmuz iulie juli julius июл лип ιουλ يوليو יולי जुलाई",
    "august aout agosto sierp srpen srpna eloku agustos agustus авг серп αυγουστ اغسطس אוגוסט अगस्त",
    "september septembre septiembre setembro settembre wrzes zari syysku eylul septembrie szeptember сен верес σεπτεμβρ سبتمبر ספטמבר सितंबर",
    "october octobre octubre outubro ottobre oktober pazdz rijen rijna lokaku ekim octombrie окт жовт οκτωβρ اكتوبر אוקטובר अक्टूबर",
    "november novembre noviembre novembro listopad marrasku kasim noiembrie ноя листопад νοεμβρ نوفمبر נובמבר नवंबर",
    "december decembre diciembre dezembro dicembre dezember grudzien grudnia prosin jouluku aralik desember decembrie дек груд δεκεμβρ ديسمبر דצמבר दिसंबर"))
_SHORT = {name: at + 1 for at, row in enumerate(("jan ene janv", "feb fev", "mar", "apr abr avr", "", "jun", "jul", "aug ago", "sep sept", "oct okt",
                                                 "nov", "dec dez dic des")) for name in row.split()}
# "3 major bugs" is no date. A short name takes only the endings that a month has.
_WHOLE = {_fold(name) for name in "may mai mayo maio maj maja mei мая маи juni juli mars mart".split()}


def _named(name):
    if name in _WHOLE:
        return name + r"(?:[td][ae]n?|[td][ae]ki)?" if name in ("mart",) else name
    return name + (r"(?:nia|ien|iec|ca|en|is|le|iernik\w?|y|us|[td][ae]n?|[td][ae]ki|[iuae])?" if len(name) < 6 and name.isascii() else r"\w{0,6}")


_MONTH = "(?:" + "|".join(f"(?P<m{at}>" + "|".join(map(_named, row.split("|"))) + ")" for at, row in enumerate(_MONTHS, 1)) + r")|(?P<short>" + "|".join(_SHORT) + r")\.?"
_YEAR = r"(?:,? (?:de |del )?(?P<year>[12]\d{3})(?!\w))?"
_SPOKEN = (
    r"(?<![\w.:-])(?P<day>\d{1,2})(?:\.|st|nd|rd|th|er)? (?:of |de |η )?(?:" + _MONTH + r")(?!\w)" + _YEAR,
    r"(?<!\w)(?:" + _MONTH + r") (?:the )?(?P<day>\d{1,2})(?:st|nd|rd|th)?(?![\w:]|[.,]\d)" + _YEAR,
    r"(?<![\w.])(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>[12]\d{3})(?!\w)",
    r"(?<!\w)(?P<day>\d{1,2}) thang (?P<month>\d{1,2})(?!\w)(?: nam (?P<year>[12]\d{3}))?",
    r"(?:(?P<year>[12]\d{3}) ?[年년] ?)?(?<!\d)(?P<month>\d{1,2}) ?[月월] ?(?P<day>\d{1,2}) ?[日일]")


@lru_cache(maxsize=1)
def spoken_dates():
    """Compiled only for a prompt with a number, because it takes longer than most searches."""
    return tuple(map(re.compile, _SPOKEN))


def dated(query, pool, days=None):
    """Write a spoken date the way notes do, "3 December" as 2026-12-03, when a note here has that day.

    An index answers which years have a day. Without one the notes are read.
    """
    if len(query) > 1500 or not any(map(str.isdecimal, query)):
        return query
    text = _fold(query)
    for form in spoken_dates():
        found = form.search(text)
        if not found:
            continue
        parts = found.groupdict()
        month = parts.get("month") or _SHORT.get(parts.get("short")) or next(at for at in range(1, 13) if parts.get(f"m{at}"))
        month, day = int(month), int(parts["day"])
        if not (1 <= month <= 12 and 1 <= day <= 31):
            continue
        written = re.compile(rf"(?<!\d){parts['year'] or '[12][0-9]{3}'}-{month:02}-{day:02}(?!\d)")
        known = ({f"{year}-{month:02}-{day:02}" for year in days(month, day) if not parts["year"] or int(parts["year"]) == year} if days else
                 {m for note in pool for m in written.findall(note.title + " " + REPLACED.sub("", note.body[:65536]))})
        return text[:found.start()] + " " + max(known) + " " + text[found.end():] if known else query
    return query


# "Lab 4", "week 12", "4. hafta": too short to be a word of its own, but it says which one is meant.
_NUMBERED = re.compile(r"(?<![\w.:-])([^\W\d_]{2,24})[ #-]{1,2}(\d{1,2})(?![\w%:]|[.,-]\d)|"
                       r"(?<![\w.:-])(\d{1,2})(?:\.|st|nd|rd|th|er|e|a|o)? ([^\W\d_]{2,24})(?!\w)")


def _numbered(text):
    pairs = {}
    for a, number, other, b in _NUMBERED.findall(text):
        word = a or b
        if word not in _GENERIC and len(pairs) < 8:
            pairs.setdefault(word[:5], set()).add(int(number or other))
    return pairs


def _numbers(text):
    """{beginning of a word: the small numbers beside it}"""
    held = defaultdict(set)
    for a, number, other, b in _NUMBERED.findall(_fold(text)):
        held[(a or b)[:5]].add(int(number or other))
    return held


def _agreement(wanted, held):
    """More for the number that was asked for, less for another number beside the same word."""
    shared = [(numbers, held[word]) for word, numbers in wanted.items() if word in held]
    return 1. if not shared else 1.35 if any(a & b for a, b in shared) else .75


# Words that carry no topic, one line per language: articles, pronouns, question words, small numbers and what people say
# around a request. Spanish, French, German, Portuguese, Italian, Dutch, Swedish, Danish, Norwegian, Finnish, Polish, Czech,
# Hungarian, Romanian, Turkish, Indonesian, Vietnamese, Swahili, Filipino, Russian, Ukrainian, Bulgarian, Greek, Arabic,
# Persian, Hebrew and Hindi.
_EVERYDAY = tuple(frozenset(_tokens(line)) for line in """
el la los las un una unos unas de del al a y o u e que qué cual cuál cuales quien quién como cómo cuando cuándo donde dónde por porque para con sin en entre sobre es son era fue ser está están estaba hay ha he hemos tiene tengo tenemos yo tú me te se nos mi mis tu tus su sus lo le les esto este esta estos estas eso ese esa no sí si ya muy más menos también solo pero otro otra mismo todo todos toda ahora hoy luego quiero quieres puedo puedes puede hacer haz hazme dame dime pon escribe añade muestra necesito debe favor uno dos tres cuatro cinco bien así algo nada cada hasta desde
le la les l un une des de du d et ou où que qui quoi quel quelle quels quelles comment quand pourquoi pour par avec sans dans en sur sous entre est sont était c ce cet cette ces ça il elle on nous vous je j tu me m te se s mon ma mes ton ta tes son sa ses notre nos votre vos leur ne n pas plus moins très aussi seulement mais donc si oui non y a ai as avons avez ont avait être avoir fait faire fais faut peux peut veux veut dis donne écris ajoute montre mets besoin merci deux trois quatre cinq même autre tout tous toute maintenant aujourd hui bien alors chaque jusqu depuis
der die das den dem des ein eine einen einem einer eines und oder aber dass ob wenn weil wie was wer wo wann warum welche welcher welches welchen für mit ohne von vom zu zum zur in im ins an am auf aus bei nach über unter zwischen ist sind war waren sein hat haben habe hatte hatten wird werden wurde ich du er sie es wir ihr mich mir dich dir uns mein meine unser unsere dein deine sich nicht kein keine nur auch noch schon sehr mehr weniger so da hier dann jetzt heute mal bitte kann kannst können soll sollen muss müssen will möchte mach mache machen gib sag schreib zeig füge brauche eins zwei drei vier fünf gleich andere alle alles jede doch denn ja nein bis seit
o a os as um uma uns umas de do da dos das no na nos nas em ao à aos e ou que qual quais quem como quando onde porque por pelo pela para pra com sem entre sobre é são era foi ser está estão estava há tem tenho temos eu tu você me te se meu minha meus minhas seu sua isso isto esse essa este esta não sim já muito mais menos também só mas outro outra mesmo todo todos tudo agora hoje depois quero posso pode fazer faz faça dá diga escreve escreva adiciona mostra preciso deve favor dois três quatro cinco bem assim algo nada cada até desde gente
il lo la i gli le un uno una di del dello della dei degli delle a al alla ai da dal dalla in nel nella su sul sulla con senza per tra fra e o ma che chi cosa quale quali come quando dove perché è sono era erano essere sta stanno c ci ha ho abbiamo avere io tu mi ti si vi mio mia miei tuo tua suo sua nostro questo questa questi queste quello quella non sì già molto più meno anche solo altro altra stesso tutto tutti ora adesso oggi poi voglio vuoi posso può puoi fare fai fammi dammi dimmi scrivi aggiungi mostra serve bisogno deve favore due tre quattro cinque bene così qualcosa niente ogni fino
de het een en of maar dat die dit deze wat wie waar wanneer waarom hoe welke voor met zonder van naar in op aan uit bij over onder tussen is zijn was waren wordt worden heeft heb hebben had ik je jij u hij ze zij we wij jullie me mij mijn jouw ons onze hun zich niet geen alleen ook nog al heel erg meer minder zo er daar hier dan nu vandaag even graag kan kun kunnen moet moeten wil wilt maak doe geef zeg schrijf voeg toe laat zien nodig twee drie vier vijf zelfde andere alle alles elke toch want ja nee tot sinds
en ett den det de och eller men att som vad vem var när varför hur vilken vilket vilka för med utan av från till i på om under mellan är vara har hade jag du han hon vi ni mig dig oss min mitt mina din ditt vår sig inte ingen bara också än redan mycket mer mindre så där här då nu idag kan kunde ska skulle måste vill gör göra ge säg skriv lägg visa behöver snälla två tre fyra fem samma annan alla allt varje ja nej
en et den det de og eller men at som hvad hvem hvor hvornår hvorfor hvordan hvilken hvilket hvilke for med uden af fra til i på om under mellem er var være har havde jeg du han hun vi mig dig os min mit mine din dit vores sig ikke ingen kun også endnu allerede meget mere mindre så der her da nu dag kan kunne skal skulle må vil gør lav giv skriv tilføj vis brug to tre fire fem samme anden alle alt hver ja nej
en ei et den det de og eller men at som hva hvem hvor når hvorfor hvordan hvilken hvilket hvilke for med uten av fra til i på om under mellom er var være har hadde jeg du han hun vi meg deg oss min mitt mine din ditt vår seg ikke ingen bare også enda allerede mye mer mindre så der her da nå dag kan kunne skal skulle må vil gjør lag gi si skriv legg vis trenger to tre fire fem samme annen alle alt hver ja nei
ja tai vai mutta että jos kun koska mikä mitä mitkä kuka ketä missä mistä mihin milloin miksi miten kuinka kumpi on oli ovat olla ollut en et ei emme eivät minä sinä hän me te he minun sinun meidän minulle meille se ne tämä tämän tuo nyt tänään sitten vain myös vielä jo hyvin enemmän vähemmän niin siellä täällä voi voit voiko voinko pitää täytyy haluan tee kerro anna kirjoita lisää näytä tarvitsen yksi kaksi kolme neljä viisi sama toinen kaikki joka kiitos
i a oraz lub albo ale że czy jak co kto gdzie kiedy dlaczego czemu który która które jaki jaka jakie dla z ze bez od do w we na po o pod nad między przez za jest są był była było być ma mam mamy miał ja ty on ona my wy mnie mi ci nam mój moja moje nasz się sobie to ten ta te tego tej nie tak już tylko też także jeszcze bardzo więcej mniej tam tu teraz dziś potem mogę możesz może trzeba musi chcę zrób zróbmy daj powiedz napisz dodaj pokaż potrzebuję proszę jeden dwa trzy cztery pięć sam inny wszystko wszystkie każdy żeby więc
a i nebo ale že jestli jak co kdo kde kdy proč který která které jaký jaká pro s se bez od do v ve na po o pod nad mezi přes za je jsou byl byla bylo být má mám máme já ty on ona my vy mě mi ti nám můj moje náš si to ten ta tento tato toho ne ano už jen také taky ještě velmi více méně tam tady teď dnes pak mohu můžu můžeš může musí chci udělej dej řekni napiš přidej ukaž potřebuji prosím jeden dva tři čtyři pět stejný jiný vše všechno každý aby tak
a az egy és vagy de hogy ha mi mit ki kit hol mikor miért hogyan melyik mennyi hány van volt vannak lenni én te ő ti ők nekem neked nekünk ez ezt azt nem igen már csak is még nagyon több kevesebb ott itt most ma aztán tudom tudsz lehet kell akarok szeretnék csináld csinálj adj mondd írj írd mutasd hozzá kérlek kettő két három négy öt ugyanaz másik minden meg el fel volna nálunk
un o și sau dar că dacă ce cine unde când cum care cât câte pentru cu fără de la din în pe sub între prin este sunt era fost fi are am avem eu tu el ea noi voi mie ție mă te se ne meu mea mei nostru acest această asta ăsta nu da deja doar mai foarte mult puțin acolo aici acum azi apoi pot poți poate trebuie vreau fă dă spune scrie adaugă arată rog unu doi două trei patru cinci același alt toate tot fiecare să
bir bu şu o bunu şunu onu buna ona bunun onun bunlar şunlar onlar ne neyi neden niye nasıl hangi hangisi kim kimin nerede nereye nereden nere zaman kaç kaçtı kadar nedir neydi neymiş mi mı mu mü miydi mıydı muydu misin mısın ve veya ya da de te ta ki ama fakat ancak çünkü için ile gibi göre diye olarak sonra önce şimdi bugün dün yarın hâlâ artık hep hiç her bazı tüm bütün hepsi çok az daha en sadece yalnız tek aynı başka diğer biri birkaç var yok vardı yoktu değil evet hayır tamam olur olsun olmasın olan oldu olmuş olabilir oluyor idi ben sen biz siz bana sana bize beni seni bizi benim senin bizim sizin istiyorum istemiyorum lazım gerek gerekiyor yani işte neyse şey falan filan hani kral abi hocam lütfen yap yapalım yapıyor et ekle yaz söyle göster bul al ver getir hatırlat hatırlatsana söylesene bakar bak üstüne içinde arasında iki üç dört beş altı yedi sekiz dokuz on nokta
yang dan atau tapi tetapi bahwa jika kalau apa siapa dimana mana kapan kenapa mengapa bagaimana gimana berapa untuk dengan tanpa dari ke di pada dalam antara tentang adalah ada itu ini saya aku kamu anda dia kita kami mereka nya tidak nggak bukan ya sudah udah hanya juga masih sangat lebih kurang sana sini sekarang hari lalu kemudian bisa boleh harus mau ingin buat buatkan beri kasih bilang tulis tambah tambahkan tunjukkan perlu tolong satu dua tiga empat lima sama lain semua setiap agar supaya sih dong deh
và hoặc nhưng rằng nếu gì ai đâu khi nào sao thế làm bao nhiêu cho với không của từ đến ở trong trên dưới giữa về là có được đã đang sẽ tôi mình bạn anh em chúng ta này đó kia chỉ cũng còn rất hơn ít bây giờ hôm nay rồi thì thể phải muốn hãy viết thêm một hai ba bốn năm khác tất cả mỗi để mà nhé
na au lakini kwamba kama nini nani wapi lini vipi gani ngapi kwa bila ya wa za katika ni ilikuwa mimi wewe yeye sisi yangu yetu hii hiyo hilo si hapana ndiyo tu pia bado sana zaidi hapa sasa leo kisha naweza unaweza lazima nataka fanya andika ongeza onyesha tafadhali moja mbili tatu nne tano sawa nyingine zote kila
ang ng mga sa si ni kay at o pero na kung ano sino saan kailan bakit paano alin ilan para may wala ay ako ikaw siya kami tayo ko mo namin natin ito iyan yan yun hindi oo lang din rin pa napaka mas dito doon ngayon tapos pwede kailangan gusto gawin gawa sabihin isulat idagdag ipakita isa dalawa tatlo apat lima lahat bawat po ba
и или но а что чтобы если как кто где когда почему зачем какой какая какое какие какую сколько который для с со без от до в во на по о об под над между через за это этот эта эти то тот так там тут здесь есть был была было были быть я ты он она мы вы они мне тебе нам меня нас мой моя мое мои наш наша не нет да уже только тоже также еще очень больше меньше сейчас сегодня потом могу можешь можно надо нужно должен хочу сделай дай скажи напиши добавь покажи пожалуйста один два три четыре пять же ли бы все всё каждый у к из
і й та або але а що щоб якщо як хто де коли чому який яка яке які скільки для з із без від до в у на по про під над між через за це цей ця ці то той так там тут є був була було були бути я ти він вона ми ви вони мені тобі нам мене нас мій моя моє мої наш наша не ні вже тільки також ще дуже більше менше зараз сьогодні потім можу можеш можна треба потрібно хочу зроби дай скажи напиши додай покажи будь ласка один два три чотири п'ять же чи б все всі кожен
и или но а че ако как какво кой коя кое кои къде кога защо колко за с със без от до в във на по под над между през е са беше бяха да съм аз ти той тя ние вие те ми му ни моя мой нашия това този тази тези не вече само също още много повече там тук сега днес после мога можеш може трябва искам направи дай кажи напиши добави покажи моля един два три четири пет ли все всички всеки
και ή αλλά ότι πως αν τι ποιος ποια ποιο πού που πότε γιατί πόσο πόσα για με χωρίς από σε στο στη στην στον στα μέχρι ο η το οι τα του της των τον την ένα μια ένας είναι ήταν έχει έχω έχουμε εγώ εσύ εμείς μου σου μας αυτό αυτή αυτός δεν δε μην όχι ναι ήδη μόνο επίσης ακόμα πολύ περισσότερο λιγότερο εκεί εδώ τώρα σήμερα μετά μπορώ μπορείς μπορεί πρέπει θέλω κάνε δώσε πες γράψε πρόσθεσε δείξε παρακαλώ δύο τρία τέσσερα πέντε ίδιο άλλο όλα κάθε να θα
و أو لكن أن إن إذا ما ماذا من أين متى لماذا كيف أي كم هل في على إلى عن مع بدون بين هذا هذه ذلك تلك هو هي هم أنا أنت نحن لي لنا كان كانت يكون لا نعم ليس فقط أيضا جدا أكثر أقل هناك هنا الآن اليوم ثم يمكن يمكنني يجب أريد اكتب أضف أظهر قل افعل فضلك واحد اثنان ثلاثة أربعة خمسة نفس آخر كل قد التي الذي
و یا اما که اگر چه چی کی کجا چرا چطور چگونه کدام چند برای با بدون از به در بر بین این آن است هست بود بودند من تو او ما شما را نه بله فقط هم هنوز خیلی بیشتر کمتر آنجا اینجا الان امروز بعد می توانم باید میخواهم بنویس اضافه نشان بده بگو کن لطفا یک دو سه چهار پنج همان دیگر همه هر
ו או אבל ש אם מה מי איפה מתי למה איך איזה איזו כמה של עם בלי מ ל ב על בין את זה זאת הזה הזאת הוא היא הם אני אתה אנחנו לי לך לנו היה הייתה יש אין לא כן כבר רק גם עוד מאוד יותר פחות שם כאן פה עכשיו היום אז אפשר יכול צריך רוצה תעשה תן תגיד תכתוב תוסיף תראה בבקשה אחד שתיים שניים שלוש ארבע חמש אותו אחר כל
और या लेकिन कि अगर क्या कौन कहाँ कब क्यों कैसे कौनसा कौनसी कितना कितने के का की को से में पर तक लिए साथ बिना यह ये वह वो है हैं था थी थे हो मैं तुम आप हम मुझे हमें मेरा मेरी हमारा हमारी नहीं हाँ सिर्फ भी अभी बहुत ज्यादा कम वहाँ यहाँ आज फिर सकता सकते चाहिए चाहता करो कर दो बताओ लिखो जोड़ो दिखाओ कृपया एक तीन चार पांच वही दूसरा सब हर ने तो ही
""".strip().split("\n"))


# Words of any request: sizes, times, order, and what one asks for or says about an answer. They are real words, so they
# count, but two notes about different things share them. One line per language, in the order above, English last.
# A word also stands for its longer forms. No names of things that a project could be about.
_COMMON = """
poco corto largo grande pequeñ nuevo nueva viejo buen malo mala mejor peor correct fácil difícil rápid lent diferent mism important primer últim siguient anterior final principio empez empiez termin par ejempl tema cosa tipo forma manera parte lugar lado nombre palabra frase línea lista número cantidad minuto hora día semana mes año mañana tarde noche persona gente amig pregunt respuest respond problema error cambi busc encuentr encontr mir revis explic describ cuent cont suger recomiend prepar envi abr cierr cerr borr elimin quit arregl corrig corregir continu sigu seguir corr ven ir traer trae deja dejar pens piens sab entend entiend intent ayud parec pas qued leer lee escrib pregunta signific clar simple quizás rápido breve usa usar usando muestr mostrar agreg añad hacer hecho crea crear actualiz toca tocar esper propio juntos así tal ejemplo exactamente pon poner debajo encima dentro fuera detrás delante medio junto alrededor vez suficiente basta general diferencia atención cuidado listo contra durante mientras nunca siempre menudo veces ambos mitad compar calcul oír sentir siento gust habl idea algún alguien cualquier sino aunque todavía según
peu court long grand petit nouveau nouvel vieux bon bonne mauvais mieux pire correct facile difficile rapide lent différent important premier première dernier dernière suivant précédent fin début commenc termin finir exemple sujet chose type sorte façon manière partie endroit côté nom mot phrase ligne liste nombre numéro minute heure jour semaine mois année matin soir nuit personne gens ami question répon problème erreur chang cherch trouv regard vérifi expliqu décri racont suggér recommand propos prépar envoy ouvr ferm supprim enlev corrig répar continu arrêt vien aller apport laiss pens sai savoir compren essa aid sembl pass rest lire lis écri demand signifi clair simple peut-être bref utilis montr ajout faire fait crée créer mets mettre actualis mett touch attend propre ensemble ainsi tel exactement donn dessous dessus dedans dehors derrière devant milieu autour lieu plutôt assez suffi général différence attention prêt contre pendant toujours jamais souvent parfois deux moitié compar calcul entend sent aim parl idée quelqu chaque encore selon vers chez
bisschen kurz lang groß klein neu alt gut schlecht besser falsch richtig einfach leicht schwer schnell langsam verschieden wichtig erste letzte nächste vorherig ende anfang anfäng beginn fang fertig stopp beispiel thema ding sache typ art weise teil ort stelle seite name wort satz zeile liste nummer anzahl minute stunde tag woche monat jahr morgen abend nacht person leute freund frage antwort problem fehler änder geänder such find schau prüf erklär beschreib erzähl empfehl empfiehl vorschlag schlag bereit schick send öffn schließ lösch entfern reparier korrigier behoben weiter lauf komm geh hol bring nimm lass denk weiß wissen versteh verstanden versuch hilf helfen schein passier bleib lese lies schreib bedeut klar vielleicht kurze benutz verwend zeig hinzu füg mach erstell aktualisier setz rühr anfass warte warten eigen selbst zusammen solch genau beispielsweise gib geben unter über innen außen hinter vorne mitte neben herum statt anstatt genug reich allgemein unterschied achtung gegen während immer nie niemals oft manchmal beide hälfte vergleich berechn rechne hör fühl mag gefäll sprech sprich idee jemand jeder jede trotzdem heißt laut
pouco curto curta longo longa grande pequen novo nova velho bom boa mau ruim melhor pior corret certo errad fácil difícil rápid lent diferent importante primeir últim próxim anterior fim início começ termin acab exempl assunto tema coisa tipo forma maneira parte lugar lado nome palavra frase linha lista número quantidade minuto hora dia semana mês ano manhã tarde noite pessoa gente amig pergunt respost respond problema erro mud alter procur encontr olh verific revis explic descrev cont suger recomend prepar envi abr fech apag remov tir corrig arrum continu segu par corr vem ir traz deix pens sab entend tent ajud parec acontec fic ler lê escrev signific clar simples talvez breve usa usar usando mostr adicion fazer feito faz cria criar atualiz coloc mexe mexer toca esper próprio juntos assim tal exatamente embaixo cima dentro fora atrás frente meio redor vez suficiente basta geral diferença atenção pronto pronta contra durante enquanto nunca sempre vezes ambos metade compar calcul ouvi sent gost fal ideia alguém cada ainda segundo qualquer
poco corto lungo grande piccol nuov vecchi buon brutt miglior peggi corrett giust sbagliat facil difficil veloc lent divers important prim ultim prossim preceden fine inizi cominc termin finisc esempi argoment cosa cose tipo modo maniera parte posto lato nome parola frase riga lista numero quantità minut ora ore giorn settiman mese mesi anno anni mattin sera notte person gente amic domand rispost rispond problem error cambi modific cerc trov guard controll spieg descriv raccont sugger consigli prepar invi apr chiud cancell rimuov togl corregg sistem continu ferm corr vien andare port lasci pens sapere capi prov aiut sembr success rest legg scriv chied signific chiar semplic forse breve usa usare usando mostr aggiung fare fatto crea creare aggiorn mett tocc aspett proprio insieme così tale esattamente sotto sopra dentro fuori dietro davanti mezzo accanto intorno invece abbastanza basta generale differenza attenzione pronto pronta contro durante mentre sempre mai spesso volte entrambi metà confront calcol sent piac parl idea qualcuno ogni ancora secondo qualsiasi
beetje kort lang groot grote klein nieuw oud goed slecht beter fout juist makkelijk moeilijk snel langzaam verschillend anders belangrijk eerste laatste volgende vorige einde begin start klaar stop voorbeeld onderwerp ding soort type manier deel plek plaats kant naam woord zin regel lijst nummer aantal minuut minuten uur uren dag week weken maand jaar ochtend avond nacht persoon mensen vriend vraag antwoord probleem verander wijzig zoek vind kijk controleer leg uitleg beschrijf vertel stel aanrader voorstel bereid stuur open sluit verwijder repareer verbeter verder loop kom gaan haal breng neem laat denk weet begrijp probeer help lijkt gebeur blijf lees schrijf beteken duidelijk eenvoudig misschien gebruik toon voeg toevoeg maak maken gemaakt aanmak bijwerk werk zet raak wacht eigen zelf samen zulk precies bijvoorbeeld geef onder boven binnen buiten achter voor midden naast rond genoeg algemeen verschil aandacht tegen tijdens terwijl altijd nooit vaak soms beide helft vergelijk bereken hoor voel praat spreek idee iemand elke ieder nog volgens betekent
lite kort lång stor liten små ny nya gammal bra dålig bättre fel rätt enkel lätt svår snabb långsam olika viktig först sist nästa förra slut början börja klar stopp exempel ämne sak typ sätt del plats sida namn ord mening rad lista nummer antal minut timme timmar dag vecka veckor månad år morgon kväll natt person folk vän fråga svar problem ändra byt leta hitta titta kolla förklara beskriv berätta föreslå rekommendera förbered skicka öppna stäng ta bort laga rätta fortsätt kör kom gå hämta ta lägg lämna tänk vet förstå försök hjälp verkar händ stanna läs skriv betyd tydlig kanske använd visa gör göra gjort skapa uppdatera rör vänta egen själv tillsammans sådan exakt ge under över inne ute bakom framför mitten bredvid runt istället nog räcker allmän allmänt skillnad uppmärksam färdig mot medan alltid aldrig ofta ibland båda hälften jämför räkna beräkna hör känn gillar tala prata idé någon varje ännu enligt betyder
lidt kort lang stor lille små ny nye gammel god godt dårlig bedre forkert rigtig nem let svær hurtig langsom forskellig vigtig først sidst næste forrige slut begyndelse begynd start færdig stop eksempel emne ting type slags måde del sted side navn ord sætning linje liste nummer antal minut time dag uge måned år morgen aften nat person folk ven spørg svar problem ændre skift led find kig tjek forklar beskriv fortæl foreslå anbefal forbered send åbn luk slet fjern ret fortsæt kør kom gå hent tag læg efterlad tænk ved forstå prøv hjælp virker ske bliv læs skriv betyd tydelig måske brug vis tilføj gør gøre gjort lav opret opdater sæt rør vent egen selv sammen sådan præcis giv under over inde ude bag foran midten rundt stedet nok generel generelt forskel opmærksom klar mod mens altid aldrig ofte nogle begge halvdel sammenlign beregn hør føl kan tale snak idé nogen hver endnu ifølge betyder
litt kort lang stor liten små ny nye gammel god bra dårlig bedre feil riktig enkel lett vanskelig rask langsom forskjellig viktig først sist neste forrige slutt begynnelse begynn start ferdig stopp eksempel emne ting type slags måte del sted side navn ord setning linje liste nummer antall minutt time dag uke måned år morgen kveld natt person folk venn spør svar problem endre bytt let finn se sjekk forklar beskriv fortell foreslå anbefal forbered send åpne lukk slett fjern rett fortsett kjør kom gå hent ta legg tenk vet forstå prøv hjelp virker skje bli les skriv betyr tydelig kanskje bruk vis gjør gjøre gjort lag opprett oppdater sett rør vent egen selv sammen slik nøyaktig gi under over inne ute bak foran midten ved rundt stedet nok generell generelt forskjell oppmerksom klar mot mens alltid aldri ofte noen begge halvparten sammenlign beregn hør føl liker snakk idé hver ennå ifølge
vähän lyhyt lyhye pitkä iso suuri pieni pien uusi uude vanha hyvä huono parempi väärin oikein helppo helpo vaikea nope hidas eri tärkeä ensimmäi viimei seuraava edelli loppu alku aloit valmis lopet esimerk aihe asia tyyppi tapa osa paikka paika puoli nimi nime sana lause rivi lista numero määrä minuut tunti tunni päivä viikko viiko kuukau vuosi vuode aamu ilta yö ihmi henkilö ystäv kysy vasta ongelma virhe muut vaihda etsi löy katso tarkista selit kuvaile kerro ehdot suosit valmistele lähet avaa sulje poista korja jatka aja tule mene hae tuo ota laita jätä ajattel tiedä ymmär yrit auta näyttä tapahtu jää lue kirjoit tarkoit selkeä yksinkert ehkä käytä käyt näytä lisää tee teke tehdä luo päivitä aseta koske odota oma itse yhdessä sellai tarkalleen anna alla yllä sisällä ulkona takana edessä keskellä vieressä ympäri sijaan tarpeeksi riittä yleinen yleisesti ero huomio vastaan aikana aina koskaan usein joskus molemmat puolet vertaa laske kuule tunne pidän puhu idea joku jokainen vielä mukaan tarkoitta
troch krótk długi długa duży duża mały mała nowy nowa stary stara dobry dobra dobrze zły źle lepsz gorsz popraw łatw trudn szybk woln różn ważn pierwsz ostatni następn poprzedni koniec końc począt zacz skończ zatrzym przykład temat rzecz typ rodzaj sposób część miejsc stron nazw imię słow zdani lini list numer liczb ilość minut godzin dzień dni tydzień tygod miesiąc rok lat rano wieczór noc osob ludzi przyjaci pyta odpowied problem błąd błęd zmie zmian szuk znajd znale patrz spójrz sprawdź wyjaśni opisz opowiedz zapropon zasugeruj polec przygot wyśl otwórz zamknij usuń napraw kontynuuj uruchom chodź idź przynieś weź zostaw myśl wiem wiesz rozumie spróbuj pomóż pomoc wydaje zdarzy zosta czyta przeczytaj pisa znaczy jasn prost może krótko użyj używ pokaż dodaj zrób robi zrobi stwórz utwórz tworz zaktualizuj aktualiz ustaw dotyk ruszaj czekaj poczekaj własn sam razem taki dokładnie daj pod nad wewnątrz zewnątrz zza przed środku obok wokół zamiast dość wystarcz ogóln różnic uwag gotow przeciw podczas zawsze nigdy często czasem oba połow porówn oblicz policz słysz czuj lubi mówi pomysł ktoś każd jeszcze według oznacza
trochu krátk dlouh velk mal malý nov nový starý dobr dobře špatn lepší horší správn snadn jednoduch těžk rychl pomal různ důležit prvn posledn další předchoz konec konce začát začn skonč zastav příklad téma věc typ druh způsob část míst stran jméno název slov vět řád seznam čísl počet minut hodin den dny týden týdn měsíc rok let ráno večer noc osob lidé přítel otáz odpov problém chyb změn hled najdi najít podívej zkontroluj vysvětl popiš navrhni doporuč připrav pošli otevř zavř smaž odstraň oprav pokračuj spusť pojď jdi přines vezmi nech mysl vím víš rozum zkus pomoz pomoc zdá stalo zůst číst přečti psát znamen jasn možná krátce použij použív ukaž přidej udělej děla vytvoř aktualiz nastav dotýk sahej počkej čekej vlastní sám spolu takov přesně dej pod nad uvnitř venku za před uprostřed vedle kolem místo dost stačí obecn rozdíl pozor hotov proti během vždy nikdy často někdy oba polovin porovn spočít vypočít slyš cítí líbí mluv nápad někdo každ ještě podle znamená
kicsi rövid hosszú nagy kis új régi jó rossz jobb rosszabb helyes könnyű nehéz gyors lassú különböző más fontos első utolsó következő előző vége eleje kezd befejez állj megáll példa példá téma dolog dolgo típus fajta mód rész hely oldal név neve szó szav mondat sor lista szám mennyi perc óra órá nap hét hete hónap év reggel este éjszaka ember személy barát kérd válasz problém hiba hibá változ módosít keres talál néz ellenőriz magyaráz leír mesél javasol ajánl készít küld nyis zár töröl távolít javít folytat futtat gyere menj hoz vedd hagy gondol tud ért próbál segít tűnik történ marad olvas ír jelent világos egyszerű talán röviden használ mutat mutasd adj hozzáad csinál tegye tedd hozz létre frissít állít nyúlj érint várj saját maga együtt ilyen olyan pontosan alatt felett belül kívül mögött előtt közepén mellett körül helyett elég általán különbség figyel kész ellen közben mindig soha gyakran néha mindkett fele hasonlít számol hall érez tetszik beszél ötlet valaki minden még szerint
puțin scurt lung mare mic nou nouă vechi bun bună rău mai bine greșit corect ușor greu rapid încet diferit important prim ultim următor anterior sfârșit început încep termin oprește exempl subiect temă lucru tip fel mod parte loc nume cuvânt cuvint frază propoziți linie rând listă număr cantitate minut oră ore zi zile săptămân lun an ani dimineaț seară noapte persoan oameni prieten întreb răspun problem eroare greșeal schimb modific caut găs uit verific explic descri povest suger recomand pregăt trimit deschid închid șterg elimin repar corect continu rulează vino mergi adu ia las gând știu știi înțeleg încearc ajut pare întâmpl rămân cit scri înseamn clar simplu poate pe scurt folos arat arăt adaug fac face făcut creaz creează actualiz seteaz pune ating aștept propri singur împreună astfel exact dă sub deasupra înăuntru afară spate față mijloc lângă jurul destul ajunge general diferenț atenți gata contra timpul mereu niciodată adesea uneori ambele jumătat compar calcul aud simt plac vorb idee cineva fiecare încă conform înseamnă
biraz bi kısa uzun büyük küçük yeni eski iyi güzel kötü kolay zor hızlı yavaş farklı önemli ilk son sonraki önceki başla bitir bitti biti dur durdu duruyor örnek konu şey şekil tür kısım kısm yer taraf isim isme ismi kelime cümle satır liste sayı dakika saat gün hafta ay yıl sabah akşam gece kişi insan arkadaş soru sorun cevap hata değiş bul bak kontrol açıkla anlat öner hazırla gönder aç kapat sil kaldır düzelt devam çalış gel git götür getir al koy koyma çık gir bırak düşün bil iste anla dene yardım eden edip etti ediyor gör göre olarak kal oku sor anlam açık net basit belki hızlıca düzgün tekrar direkt doğru yanlış gerçek temiz fazla eksik tam kullan göster ekle yap yapıl yaptı yapma oluştur güncelle ayarla dokun bekle kendi kendim birlikte beraber böyle öyle şöyle hiçbir şimdilik mesela örneğin aynen söyle ver yaz yazar yazdı bırakma neyse valla altında üstünde üzerinde üzerinden içine içinden içeri dışında dışarı arkasında önünde ortasında yanında etrafında yerine yeter yeterli genel genelde fark dikkat hazır karşı sırasında sürekli asla sık bazen ikisi yarısı karşılaştır hesapla duy hisse sev konuş fikir fikri biri herkes her henüz hâlâ demek dedi diyor olursa istiyor kalsın çıkar kadar böylece üzere
sedikit pendek singkat panjang besar kecil baru lama bagus baik buruk jelek benar salah mudah gampang sulit susah cepat lambat beda berbeda penting pertama terakhir berikut sebelum akhir awal mulai selesai berhenti contoh topik hal jenis tipe cara bagian tempat sisi nama kata kalimat baris daftar nomor jumlah angka menit jam hari minggu bulan tahun pagi malam orang teman tanya jawab masalah ubah ganti cari temukan lihat cek periksa jelaskan ceritakan sarankan usul siapkan kirim buka tutup hapus hilangkan perbaiki lanjut jalankan datang pergi bawa ambil taruh biarkan pikir tahu paham mengerti coba bantu sepertinya terjadi tinggal baca arti jelas sederhana mungkin ringkas pakai gunakan menggunakan tampilkan tunjuk tambah buat bikin perbarui atur sentuh tunggu sendiri bersama begini begitu persis misalnya beri kasih bawah atas dalam luar belakang depan tengah samping sekitar cukup umum perbedaan perhatian siap lawan selama sementara selalu pernah sering kadang kedua setengah banding hitung dengar rasa suka bicara ide seseorang setiap masih menurut artinya
ngắn dài lớn nhỏ to mới cũ tốt xấu đẹp đúng sai dễ khó nhanh chậm khác quan trọng đầu cuối tiếp trước kết bắt dừng xong ví dụ chủ đề việc thứ loại kiểu cách phần chỗ nơi bên tên từ câu dòng danh sách số lượng phút giờ ngày tuần tháng năm sáng tối đêm người hỏi trả lời vấn lỗi đổi sửa tìm thấy xem nhìn kiểm tra giải thích mô tả kể gợi ý đề xuất chuẩn bị gửi mở đóng xóa tiếp tục chạy lấy đem đặt để nghĩ biết hiểu thử giúp hình như xảy đọc nghĩa rõ đơn giản có lẽ tóm tắt dùng sử dụng hiện thêm làm tạo cập nhật đụng chờ đợi riêng mình cùng nhau vậy thế chính xác chẳng hạn cho dưới trên trong ngoài sau giữa cạnh quanh thay đủ chung chú sẵn chống suốt luôn bao thường đôi cả nửa so tính nghe cảm nói ai mỗi vẫn theo
kidogo fupi refu kubwa dogo mpya zamani nzuri mbaya bora sahihi vibaya rahisi ngumu haraka polepole tofauti muhimu kwanza mwisho ijayo iliyopita mwanzo anza maliza simama mfano mada kitu vitu aina jinsi sehemu mahali upande jina neno maneno sentensi mstari orodha nambari idadi dakika saa siku wiki mwezi mwaka asubuhi jioni usiku mtu watu rafiki swali maswali jibu tatizo kosa badilisha tafuta pata angalia kagua eleza elezea simulia pendekeza andaa tuma fungua funga futa ondoa rekebisha sahihisha endelea endesha njoo nenda leta chukua weka acha fikiri jua elewa jaribu saidia inaonekana tokea baki soma maana wazi labda ufupi tumia onyesha ongeza fanya tengeneza unda sasisha gusa subiri mwenyewe pamoja hivyo kamili toa chini juu ndani nje nyuma mbele katikati kando badala kutosha jumla makini tayari dhidi wakati daima kamwe mara wote nusu linganisha hesabu sikia hisi penda ongea wazo kila bado kulingana
konti maikli mahaba malaki maliit bago luma maganda mabuti pangit masama tama mali madali mahirap mabilis mabagal iba mahalaga una huli susunod nakaraan dulo simula umpisa tapos tigil halimbawa paksa bagay uri paraan bahagi lugar gilid pangalan salita pangungusap linya listahan numero bilang minuto oras araw linggo buwan taon umaga gabi tao kaibigan tanong sagot problema baguhin palitan hanapin hanap tingnan tignan suriin ipaliwanag paliwanag ilarawan ikwento magmungkahi mungkahi rekomenda ihanda ipadala buksan isara tanggalin alisin ayusin itama ituloy magpatuloy patakbuhin punta dalhin kunin ilagay iwan isip alam intindi maintindihan subukan tulong tulungan mukhang nangyari basahin ibig malinaw simple siguro buod gamit gamitin ipakita idagdag dagdag gawin gumawa lumikha i-update galawin hintay hintayin sarili sabay ganito ganyan eksakto bigay ibigay ilalim ibabaw loob labas likod harap gitna tabi paligid sapat kabuuan pagkakaiba pansin handa laban habang lagi palagi hindi minsan pareho kalahati ihambing kuwenta rinig dama gusto usap ideya isang bawat pa ayon
немно корот длин больш мал маленьк нов стар хорош плох лучш хуж правильн неправильн легк сложн трудн быстр медленн разн важн перв последн следующ предыдущ конец конц начал начн начин законч останов пример тема теме тему вещ тип вид способ част мест сторон имя имен назван слов предложен строк список списк номер числ количеств минут час день дня дней недел месяц год лет утр вечер ноч человек люд друг вопрос ответ проблем ошибк измен помен поищи найд найти посмотр провер объясн опиш расскаж предлож посовет рекоменд подготов отправ откр закр удал убер исправ продолж запуст приди иди принес возьм оставь дума знаю знаешь поним пойм попроб помог кажется случил оста чита прочит писа значит значен ясн прост может кратк использ покаж добав сдела делать созда обнов постав трога трогай подожд жди свой свои своё сам сама вместе такой такая точно например дай под над внутри снаружи сзади перед середин рядом вокруг вместо хватит достаточно общ разниц отлич внимани готов против пока всегда никогда часто иногда оба половин сравн посчита слыш чувств нрав говор идея идею кто-то кажд ещё согласно означа
трохи корот довг велик мал нов стар добр поган кращ гірш правильн неправильн легк складн важк швидк повільн різн важлив перш останн наступн попередн кінец кінц почат почн закінч зупин приклад тема тему річ реч тип вид спосіб частин місц сторон ім'я назв слов реченн рядк рядок список списк номер числ кількіст хвилин годин день дня днів тижд тижн місяц рік рок ранок вечір ніч людин люд друг питан відповід проблем помилк змін пошукай знайд знайти подив перевір поясн опиш розкаж запропон порад рекоменд підгот надішл відкр закр видал прибер виправ продовж запуст прийди йди принес візьм залиш дума знаю знаєш розум спробуй допомож здається стал чита прочит писа означа ясн прост може коротк використ покаж додай додав зроб робити створ онов постав чіпай зачека почека свій свої сам сама разом такий така точно наприклад дай під над всередині зовні ззаду перед посередині поруч навколо замість досить достатньо загальн різниц уваг готов проти поки завжди ніколи часто іноді обидва половин порівн порахуй чую відчува подоба говор ідея ідею хтось кожн ще згідно означає
малко кратк къс дълг голям малк нов стар добр хубав лош по-добр правил греш лесн труд бърз бавн различ важн първ последн следващ предишн край начал започ свърш спри пример тема нещо тип вид начин част мяст страна име дума изречен ред списък номер числ брой минут час ден дни седмиц месец година сутрин вечер нощ човек хора приятел въпрос отговор проблем грешк промен смен търс намер погледн провер обясн опиш разкаж предлож препоръч подготв изпрат отвор затвор изтри махни поправ продълж пусни ела отиди донес вземи остави мисл знам знаеш разбир опитай помогн изглежда случи оста чета прочет пиша означава ясн прост може кратко използв покаж добав направ правя създа обнов слож пипай чакай изчака свой сам сама заедно такъв такава точно например дай под над вътре вън зад пред среда до около вместо стига достатъчно общ разлик внимани готов против докато винаги никога често понякога двете половин сравн сметни чува чувств харес говор идея някой всеки още според
λίγ σύντομ μικρ μεγάλ μακρ νέο νέα καινούρ παλι καλ κακ καλύτερ χειρότερ σωστ λάθος εύκολ δύσκολ γρήγορ αργ διαφορετικ σημαντικ πρώτ τελευταί επόμεν προηγούμεν τέλος αρχή αρχίζ ξεκίν τελείω σταμάτ παράδειγμ θέμα πράγμα τύπο είδος τρόπο μέρος πλευρά όνομα λέξ φράση πρόταση γραμμή λίστα αριθμό λεπτ ώρα ώρες μέρα ημέρα εβδομάδ μήνα χρόνο έτος πρωί βράδυ νύχτα άτομ άνθρωπ φίλο ερώτησ απάντησ απαντ πρόβλημα αλλαγ άλλαξ ψάξ βρες βρω κοίτ έλεγξ εξήγ περίγραψ πρότειν συστήν ετοίμασ στείλε άνοιξ κλείσ διάγραψ σβήσ αφαίρεσ διόρθωσ συνέχισ τρέξ έλα πήγαινε φέρε πάρε άφησ σκέφτ ξέρω ξέρεις καταλαβαίν δοκίμασ βοήθ φαίνεται συνέβη μένει διάβασ σημαίνει σαφ απλ ίσως σύντομα χρησιμοποι δείξε δείξ πρόσθε προσθ κάνε κάνω φτιάξ δημιουργ ενημέρωσ βάλε πειράξ αγγίξ περίμεν δικό ίδιος μαζί τέτοι ακριβώς δώσε κάτω πάνω μέσα έξω πίσω μπροστά μέση δίπλα γύρω αντί αρκετ φτάνει γενικ διαφορ προσοχ έτοιμ εναντίον κατά ενώ πάντα ποτέ συχνά μερικές δύο μισ σύγκριν υπολόγι ακού νιώθ αρέσ μιλ ιδέα κάποιος κάθε ακόμα σύμφωνα
قليل قليلا قصير قصيرة طويل طويلة كبير كبيرة صغير صغيرة جديد جديدة قديم قديمة جيد جيدة سيء أفضل أسوأ صحيح خطأ سهل صعب سريع بسرعة بطيء مختلف مهم مهمة أول الأول الأولى آخر الأخير الأخيرة التالي السابق نهاية بداية ابدأ انتهى توقف مثال موضوع شيء أشياء نوع طريقة جزء مكان جانب اسم كلمة جملة سطر قائمة رقم عدد دقيقة دقائق ساعة ساعات يوم أيام أسبوع شهر سنة صباح مساء ليل شخص ناس صديق سؤال جواب أجب مشكلة غير تغيير ابحث جد انظر تحقق اشرح شرح صف أخبرني اقترح أنصح جهز أرسل افتح أغلق احذف أزل أصلح صحح استمر تابع شغل تعال اذهب أحضر خذ ضع اترك فكر أعرف تعرف أفهم حاول ساعد ساعدني يبدو حدث اقرأ معنى يعني واضح بسيط ربما باختصار استخدم استعمل أظهر اعرض أضف اعمل اصنع أنشئ تلمس انتظر نفسي نفسه معا هكذا كذا بالضبط مثلا أعط تحت فوق داخل خارج خلف أمام وسط بجانب حول بدل بدلا كفاية يكفي عام عموما فرق انتباه جاهز ضد أثناء بينما دائما أبدا غالبا أحيانا كلا نصف قارن احسب اسمع أشعر أحب تكلم فكرة أحد كل ما زال حسب
کمی کوتاه بلند بزرگ کوچک جدید تازه قدیمی خوب بد بهتر بدتر درست غلط اشتباه آسان سخت سریع آهسته متفاوت مهم اول اولین آخر آخرین بعدی قبلی پایان شروع تمام مثال موضوع چیز نوع روش قسمت بخش جا طرف اسم نام کلمه جمله خط لیست فهرست شماره تعداد دقیقه ساعت روز هفته ماه سال صبح شب عصر نفر آدم مردم دوست سوال سؤال جواب پاسخ مشکل تغییر پیدا جستجو نگاه ببین بررسی چک توضیح شرح تعریف پیشنهاد آماده بفرست باز ببند حذف پاک اصلاح ادامه اجرا بیا برو بیار بگیر بذار فکر میدونم میدونی فهمیدن بفهم امتحان کمک انگار اتفاق بخوان معنی یعنی واضح ساده شاید خلاصه استفاده نشان اضافه بکن انجام بساز ایجاد بروز دست صبر خودم خودت خودش باهم همین اینطور دقیقا مثلا بده زیر بالا داخل بیرون پشت جلو وسط کنار دور بجای کافی بس کلی کلا فرق توجه ضد حین همیشه هرگز اغلب گاهی هردو نصف مقایسه حساب بشنو حس حرف ایده کسی هر هنوز طبق
קצת קצר קצרה ארוך ארוכה גדול גדולה קטן קטנה חדש חדשה ישן ישנה טוב טובה רע יותר נכון שגוי קל קלה קשה מהר מהיר לאט שונה חשוב ראשון ראשונה אחרון אחרונה הבא הבאה הקודם הקודמת סוף התחלה התחל סיים עצור דוגמה נושא דבר דברים סוג דרך חלק מקום צד שם מילה מילים משפט שורה רשימה מספר כמות דקה דקות שעה שעות יום ימים שבוע חודש שנה בוקר ערב לילה אדם אנשים חבר שאלה תשובה ענה בעיה טעות שנה שינוי חפש מצא הסתכל תסתכל בדוק תבדוק הסבר תסביר תאר ספר הצע תציע המלץ הכן שלח פתח סגור מחק הסר תקן המשך תמשיך הרץ בוא לך הבא קח שים השאר חושב יודע מבין נסה עזור תעזור נראה קרה נשאר קרא משמעות ברור פשוט אולי בקצרה השתמש להשתמש הצג תראה הוסף תוסיף עשה תעשה צור תיצור עדכן תעדכן תיגע חכה תחכה עצמי ביחד כזה כזאת בדיוק למשל תן מתחת מעל בתוך בחוץ מאחורי לפני אמצע ליד סביב במקום מספיק כללי הבדל לב מוכן נגד בזמן תמיד אף פעם לפעמים שניהם חצי השווה חשב שומע מרגיש אוהב מדבר רעיון מישהו כל עדיין לפי אומר
थोड़ा थोड़ी छोटा छोटी लंबा लंबी बड़ा बड़ी नया नई पुराना पुरानी अच्छा अच्छी बुरा बेहतर सही गलत आसान मुश्किल जल्दी तेज धीरे अलग जरूरी महत्वपूर्ण पहला पहली पहले आखिरी अगला अगली पिछला पिछली अंत शुरू शुरुआत खत्म रुको उदाहरण विषय चीज चीजें प्रकार तरह तरीका हिस्सा जगह तरफ नाम शब्द वाक्य लाइन सूची लिस्ट नंबर संख्या मिनट घंटा घंटे दिन हफ्ता हफ्ते महीना साल सुबह शाम रात आदमी लोग दोस्त सवाल जवाब समस्या गलती बदलो बदल ढूंढो खोजो देखो जांचो समझाओ बताना सुझाव तैयार भेजो खोलो बंद हटाओ मिटाओ ठीक सुधारो जारी चलाओ आओ जाओ लाओ लो रखो छोड़ो सोचो पता जानता समझ कोशिश मदद लगता हुआ पढ़ो मतलब साफ सरल शायद संक्षेप इस्तेमाल प्रयोग दिखाओ दिखा जोड़ो जोड़ बनाओ बना अपडेट डालो छुओ छेड़ना रुकना इंतजार अपना अपनी खुद साथ ऐसा ऐसे बिल्कुल मसलन दो नीचे ऊपर अंदर बाहर पीछे आगे बीच पास आसपास बजाय काफी सामान्य अंतर फर्क ध्यान खिलाफ दौरान हमेशा कभी अक्सर दोनों आधा तुलना गणना हिसाब सुन महसूस पसंद बोल विचार कोई हर अभी अनुसार
bit little short long big small large new old good nice great bad better worse best wrong right correct easy simple hard difficult quick fast slow different same important first second third previous end begin beginning stop finish example topic subject thing kind type sort way part place side name word sentence line list number count amount minute hour day week month year morning evening night person people friend question answer problem issue mistake change find look explain tell say suggest recommend prepare send open close delete remove fix run come go take bring put keep leave think know want need understand try help seem happen become stay read write ask mean clear real really maybe quickly properly briefly whole full within use using used show add make made create update set touch wait own myself yourself together such exactly instance give behavior behaviour under above over below inside outside behind front middle beside around instead enough general generally difference attention careful ready against during while never always often sometimes both half compare calculate hear feel like love talk speak idea someone anyone everyone every each yet already according about without
""".strip().split("\n")


ENGLISH = len(_COMMON) - 1
_VOWELS = "aeiouyаеиоуыяюіηαιοε"
_ENGLISH_ENDINGS = frozenset(("s", "es", "d", "ed", "r", "er", "ing", "ly"))


@lru_cache(maxsize=None)
def _common(at):
    """(whole words, beginnings that also stand for longer forms) of one language."""
    words = {w for w in _tokens(_COMMON[at]) if len(w) > 1}
    # "Corto" stands for "corta" too.
    starts = {w[:-1] if at != ENGLISH and len(w) > 4 and w[-1] in _VOWELS else w for w in words}
    return frozenset(words), tuple(w for w in starts if len(w) > 2 and not _DENSE.fullmatch(w))


def _ordinary(word, languages):
    """Whether a word belongs to any request in these languages, whatever it is about."""
    for at in languages:
        words, starts = _common(at)
        if word in words:
            return True
        for start in starts:
            more = len(word) - len(start)
            if more > 0 and word.startswith(start) and (
                    word[-more:] in _ENGLISH_ENDINGS if at == ENGLISH else more <= {3: 2, 4: 4}.get(len(start), 8)):
                return True
    return False


def _spoken_in(query, guess=False):
    """Places in the lists above of the language a prompt is in. A guess needs only one everyday word in a few."""
    every = list(_tokens(query[:16000]))
    words = [w for w in every if w not in _GENERIC]
    counts = [sum(w in known for w in words) for known in _EVERYDAY]
    most = max(counts)
    # A long prompt has many words of its subject. Three everyday words tell its language if English has fewer.
    if most < 2 or 5 * most < len(words) and not most >= max(3, len(every) - len(words) + 1):
        if not guess or most != 1 or len(words) > 7 or len(every) - len(words) > 1:
            return ()
    return tuple(at for at, count in enumerate(counts) if count == most)


def _chatter(query):
    """The everyday words of the language a prompt is in. One language's "die" or "son" is a topic in another."""
    return frozenset().union(*(_EVERYDAY[at] for at in _spoken_in(query)))


def query_terms(query):
    """The topic terms of a prompt, without the everyday words around them."""
    return topic_terms(query) - _chatter(query)


def identifiers(query):
    return {w for w in _tokens(query) if _ID.fullmatch(w)}


_STANDARDS = {"utf", "sha", "iso", "aes", "rsa", "tls", "ecma", "ipv", "ubuntu"}


def binding(ids, known):
    """IDs that must match: present here, a task ID, or a sibling of a key series in use.

    Without any OPS-n in these notes OPS-72 is unknown and stays quiet through the other rules,
    and a standard such as UTF-8 stays an ordinary word.
    """
    series = {key.rpartition("-")[0] for key in known} - _STANDARDS
    return {key for key in ids if "-" not in key or key.rpartition("-")[0] in series
            or key in known and key.rpartition("-")[0] not in _STANDARDS}


def _useful(word):
    if len(word) == 2 and _KANA.fullmatch(word):
        return False  # Particles and endings inside a longer Japanese run.
    return word not in _GENERIC and (not word.isascii() or
                                     len(word) >= (3 if word.isdecimal() else 2))


def topic_terms(query):
    return {w for w in _tokens(query) if _useful(w)}


def topicless(query):
    return not query_terms(query)


def _groups(root):
    if root is None:
        return []
    path = Path(root).absolute() / "glossary.json"
    try:
        for part in reversed([path, *path.parents]):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                return []
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > _MAX_DICT:
            return []
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                return []
            data = stream.read(_MAX_DICT + 1)
        if len(data) > _MAX_DICT:
            return []
        config = json.loads(data.decode("utf-8-sig"))
        rows = config.get("groups") if isinstance(config, dict) else None
        if not isinstance(rows, list):
            return []
        return [row for row in rows[:256] if isinstance(row, list) and 2 <= len(row) <= 24
                and all(isinstance(s, str) and 0 < len(s) <= 80 and s.isprintable()
                        and 1 <= len(list(_tokens(s))) <= 24 and not identifiers(s) for s in row)]
    except (OSError, ValueError, RecursionError):
        return []


def _dictionary(root):
    table = {}
    for row in _groups(root):
        for item in row:
            table.setdefault(tuple(_tokens(item)), row)
    return table


def _scan(text, table):
    words = list(_tokens(text))
    i = 0
    while i < len(words):
        if table:
            for size in range(min(24, len(words) - i), 0, -1):
                key = tuple(words[i:i + size])
                if key in table:
                    yield " ".join(key), table[key]
                    i += size
                    break
            else:
                yield words[i], None
                i += 1
        else:
            yield words[i], None
            i += 1


def aliases(text, *, root=None, limit=12):
    """Return user-defined alternatives, never generated translations."""
    table = _dictionary(root)
    if not table or limit <= 0:
        return []
    found = list(_scan(text[:16000], table))
    seen = {term for term, _ in found}
    result = []
    for _, row in found:
        for alt in row or ():
            key = " ".join(_tokens(alt))
            if key not in seen:
                result.append(alt)
                seen.add(key)
                if len(result) >= limit:
                    return result
    return result


def _terms(text, table):
    for term, row in _scan(text, table):
        if row:
            yield " ".join(_tokens(row[0]))
        elif _useful(term):
            yield term


def _layout(note):
    """The title with the search aliases, and the note's own prose on one line."""
    body = note.body[:65536]
    title = note.title[:512] + " " + (getattr(note, "task_id", None) or "")
    if body.startswith("---\n"):
        header, sep, rest = body[4:].partition("\n---")
        if sep:
            body = rest
            header = re.sub(r"\n[ \t]*-[ \t]+", " | ", header)
            title += " " + " ".join(re.findall(r"(?im)^aliases:[ \t]*(.*)$", header))
    lines = []
    for line in body.splitlines():
        if line.lower().startswith("aliases:"):
            if len(title) < 4096:
                title += " " + line[8:1100]  # twelve of 80 characters
        else:
            lines.append(line)
    body = " ".join(" ".join(lines).split())
    return title[:4096], body


def _windows(body):
    """Overlapping passages of the prose."""
    start = 0
    while start < len(body):
        end = start + 205
        if end < len(body):
            space = body.rfind(" ", start + 145, end)
            if space >= 0:
                end = space
        yield body[start:end]
        if end >= len(body):
            break
        start = end - 55
        space = body.find(" ", start, start + 25)
        if space >= 0:
            start = space + 1


def _one_edit(a, b):
    """One substitution, insertion, deletion or adjacent transposition."""
    if len(a) > len(b):
        a, b = b, a
    if len(b) - len(a) > 1:
        return False
    i = next((i for i, c in enumerate(a) if c != b[i]), len(a))
    if len(a) != len(b):
        return a[i:] == b[i + 1:]
    return a[i + 1:] == b[i + 1:] or (
        a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])


def _matches(query, frequency):
    """Map each surface form to at most one query term, preferring exact evidence."""
    mapping = {w: (w, 1.) for w in query if w in frequency}
    buckets = defaultdict(list)
    for word in sorted(query):
        if word.isalpha() and len(word) >= 4 and len(buckets[word[:3]]) < 24:
            buckets[word[:3]].append(word)
            if len(word) >= 5 and word not in frequency and len(buckets["-" + word[-3:]]) < 24:
                buckets["-" + word[-3:]].append(word)
    for word in frequency:
        if word in mapping:
            continue
        if "-" in word and _ID.fullmatch(word):
            prefix = word.split("-")[0]
            if prefix in query and prefix != word:
                mapping[word] = (prefix, .85)
            continue
        if not word.isalpha() or len(word) < 4 or (len(word) == 12 and _ID.fullmatch(word)):
            continue
        best = 0
        for q in buckets.get(word[:3], []) + buckets.get("-" + word[-3:], []):
            short, long = sorted((word, q), key=len)
            if long.startswith(short) and len(long) <= min(len(short) + 8, len(short) * 2):
                weight = .8
            elif ((len(short) >= 6 or (len(short) == 5 and len(query & frequency.keys()) >= 1)) and long.startswith(short[:-1])
                  and len(long) <= len(short) + 4 and q not in frequency):
                weight = .72
            elif q not in frequency and len(short) >= 5 and _one_edit(word, q):
                weight = .7
            else:
                continue
            if weight > best:
                mapping[word] = (q, weight)
                best = weight
    return mapping


def _document(note, table, splits):
    """The terms of the title and aliases, the prose, and the terms of the whole note."""
    title, body = _layout(note)
    heading = _bag(title, table, splits)
    for alias in getattr(note, "search_aliases", ()):
        heading |= _bag(alias, table, splits)
    return heading, body, heading | _bag(body, table, splits)


def rank(pool, query, *, strict=False, root=None, limit=12):
    """Return (relative score, original note, best contiguous passage) in stable order."""
    if limit <= 0 or not query:
        return []
    typed, query = query, dated(query, pool)
    table = _dictionary(root)
    wanted = _numbered(_fold(query)) if len(query) <= 1500 and any(map(str.isdecimal, query)) else {}
    chatter = _chatter(query)
    terms = [w for w in dict.fromkeys(_terms(query[:16000], table)) if w not in chatter]
    if not terms:
        return []
    ids = {w for w in terms if _ID.fullmatch(w)}
    docs, frequency, splits = [], Counter(), {}
    remaining = 4_000_000
    for note in pool:
        if remaining <= 0 or len(docs) >= 5000:
            break
        remaining -= min(len(note.body), 65536)
        title, body, words = _document(note, table, splits)
        frequency.update(words)
        docs.append((note, title, body, words))
    if not docs:
        return []
    ids = binding(ids, {w for w in frequency if _ID.fullmatch(w)})
    candidates = set(terms[:80]) | set(terms[-80:]) | ids | (frequency.keys() & set(terms))
    mapping = _matches(candidates, frequency)
    counts = Counter()
    for _, _, _, words in docs:
        counts.update({mapping[w][0] for w in words if w in mapping})
    # Count a concept once per note. Repeated boilerplate cannot dominate a paste. A long question
    # brings many rare words that say nothing, so too short a list loses the ones that do.
    selected = sorted((w for w in terms if counts[w]),
                      key=lambda w: (w not in ids, counts[w], -len(w)))[:24]
    pasted = len(query) > 1500 or len(terms) > 120
    if strict and pasted and len(docs) >= 5:
        selected = [w for w in selected if w in ids or counts[w] * 4 <= len(docs)]
    # Keep a distinctive product spelling even if all surrounding words use another language.
    named = {_fold(m[0]) for m in re.finditer(r"[^\W_]+", typed[:1500])
             if len(m[0]) >= 5 and (any(c.isupper() for c in m[0][1:])
                                    or typed[m.end():m.end()+1] in ("'", "’"))}
    weights = {w: 1 + log((1 + len(docs)) / (1 + counts[w])) for w in selected}
    # What a match must weigh to be shown unasked, counted in words that a single note holds.
    # A longer prompt shares more words by chance.
    needed = min(3.75, 1.8 + .1 * len(terms)) * (1 + log((1 + len(docs)) / 2))
    usual = sum(len(note.body) for note, *_ in docs) / len(docs) or 1

    def evidence(words):
        hits = {}
        for word in words:
            if word in mapping:
                q, factor = mapping[word]
                if q in weights:
                    hits[q] = max(hits.get(q, 0), factor)
        return hits

    def total(hits):
        return sum(weights[w] * f for w, f in hits.items())

    queue = []
    for place, (note, title, body, words) in enumerate(docs):
        if ids and ids.isdisjoint(words):
            continue
        spread = evidence(words)
        if not spread:
            continue
        headings = evidence(title)
        # Words spread over the note count half, and less in a long note, which holds some of anything.
        whole = .5 * total(spread) / (.6 + .4 * min(4, len(note.body) / usual))
        # No passage can score more than one that holds every matching word of the note.
        most = whole + 1.2 * total(spread) + 1.35 * total(headings) + (20 if ids else 0)
        agrees = _agreement(wanted, _numbers(note.title + " " + body)) if wanted else 1.
        queue.append((-most * agrees, place, note, headings, body, whole, agrees))
    queue.sort(key=lambda item: item[:2])
    results, kept = [], []
    for most, place, note, headings, body, whole, agrees in queue:
        if len(kept) == limit and -most < kept[0] - 1e-9:
            break  # The rest cannot enter the list, so their passages are never split.
        best, passage = 0., ""
        for text in _windows(body) if body else (note.title,):
            local = evidence(_bag(text, table, splits)) if body else {}
            hits = headings.copy()
            for key, value in local.items():
                hits[key] = max(value, hits.get(key, 0))
            if not hits:
                continue
            explicit = not ids.isdisjoint(hits)
            score = whole + sum(weights[w] * f for w, f in hits.items())
            score += .35 * sum(weights[w] * f for w, f in headings.items())
            score += .2 * sum(weights[w] * f for w, f in local.items())
            if strict and not explicit:
                if pasted and len(hits) < (4 if len(docs) >= 5 else 2):
                    continue
                if len(hits) == 1:
                    word = next(iter(hits))
                    known = word in named and counts[word] == 1 and hits[word] == 1
                    if not known and (
                            len(terms) > 3 or counts[word] > max(1, len(docs) // 5)
                            or (word.isascii() and len(word) < 6 and hits[word] != .85
                                and not (word.isdecimal() and (len(word) > 3 or word in headings)))
                            or (len(terms) > 1 and word not in headings and len(word) < 9
                                and not (word.isdecimal() and len(word) > 3))):
                        continue
                elif not pasted and score < needed and len(hits) < len(terms):
                    continue
            archive = getattr(note, "source", "").startswith("Library/")
            if archive and not explicit and len(terms) >= 5 and not headings and not named.intersection(hits):
                if not any(len(w) >= 6 and counts[w] * 2 <= len(docs) for w in hits):
                    continue
            if archive and len(headings) >= 2:
                score += sum(weights[w] * f for w, f in headings.items())
            if explicit:
                score += 20
            score *= agrees
            if score > best:
                best, passage = score, text
        if best:
            results.append((best, place, note, passage))
            (heappush if len(kept) < limit else heappushpop)(kept, best)
    results.sort(key=lambda item: (-item[0], item[1]))
    return [(score, note, passage) for score, _, note, passage in results[:limit]]


# --- The notes of one prompt, or none ---
# Words of software that every language borrows. A prompt with two of them is usually about the code on the screen.
_SOFTWARE = frozenset("""
api app array async await backend bash bug build branch cache class cli code commit component config container cron css csv database debug
deploy docker endpoint error export fetch filter form framework frontend function git github grid hook html http https import index input
install interface java javascript js json key kotlin kubernetes lib library link linux log loop makefile merge module node npm null object
output package pandas parse patch php pointer pr props push python query react redis refactor regex release repo repository request response
route script server sql state string swift table terminal test token type typescript url user value variable version web webhook yaml excel
formula sheets select schema middleware localhost pipeline compose public private static void const method field record enum struct entity dto
constructor getter setter override abstract extends implements controller mapping builder bean boolean integer float""".split())
PASSAGE = 900    # characters that are scored together
CERTAIN = 2.1    # a score is counted in words that one note alone holds: below this nothing is shown
LENGTHY = .2     # more for every time a prompt is 2.7 times as long as one of 8 words
TECHNICAL = 1.   # more for a prompt with two words of software
LIGHT = .3       # what an everyday word or a word of software weighs
SHARED = .5      # two words are one when this share of the longer one is their common beginning
INFLECTED = .9
TYPO = .6
MOSTLY = .5    # one topic is enough when this share of a prompt's words is there
ALIKE = .7     # a match is a topic when this share of the shorter word is their common beginning
TITLE = 3        # a word of the title or an alias counts as this many occurrences
WEAKER = .7      # a note below this share of the best one stays out
LATER = 1.7      # unless it is newer and reaches this
BRIEF = 8        # different words of a short prompt
MOST = 3
COMPARED = 400_000  # pairs of words for one prompt


_NUMBER = re.compile(r"[^\W\d]-?\d{3}")
# Not "l'équipe" or "dell'app", where the topic comes second.
_ENDING = re.compile(r"[^\W\d_]{2}\w(?<!ll)['\u2019]([^\W\d_]{1,4})(?!\w)")


def _technical(word):
    return word in _SOFTWARE or any(len(word) > len(root) >= 3 and root in _SOFTWARE for root in (word[:-1], word[:-2], word[:-3]))


def _kin(word, shelf, left):
    """The words of the notes that are this word with another ending: {word: factor}. A typing slip only when there is none.

    What is left of the comparisons bounds the time in a notebook with very many words. Exact words always count.
    """
    found = {word: 1.} if shelf.holds(word) else {}
    if not word.isalpha() or len(word) < 4:
        return found
    for other in _some(shelf.starting(word[:4], left[0]), left):
        if other != word:
            need = ceil(SHARED * max(len(word), len(other)))
            if other[:need] == word[:need]:
                found[other] = INFLECTED
    if not found and len(word) >= 5:
        found = {other: TYPO for other in _some(shelf.edged(word, left[0]), left) if _one_edit(word, other)}
    return found


def _alike(word, other):
    """Whether two words are likely one word with two endings. "Status" and "stated" begin alike and are not."""
    return word == other or len(os.path.commonprefix((word, other))) >= max(4, ALIKE * min(len(word), len(other)))


def _some(words, left):
    words = words[:left[0]]
    left[0] -= len(words)
    return words


def _spans(body):
    start = 0
    while len(body) - start > PASSAGE:
        half, full = start + PASSAGE // 2, start + PASSAGE
        end = (body.rfind("\n", half, full) + 1 or body.rfind(" ", half, full) + 1) or full
        yield body[start:end]
        start = end
    yield body[start:]


HEADING = -1


class Reader:
    """Counts the words of texts. Notes share most of their words, so it keeps how each run of letters was split."""

    def __init__(self, table):
        self.table, self.known = table, {}

    def count(self, text):
        if self.table:
            return Counter(" ".join(_tokens(row[0])) if row else term for term, row in _scan(text, self.table))
        found = Counter()
        for run, often in Counter(_WORD.findall(_fold(text))).items():
            parts = self.known.get(run)
            if parts is None:
                parts = self.known[run] = tuple(_split(run))
            for part in parts:
                found[part] += often
        return found

    def digest(self, note):
        """[(word, span, how often)] with the title and aliases as span HEADING, and the number of words in each span."""
        rows = [(word, HEADING, 1) for word in self.count(" ".join((_layout(note)[0], *getattr(note, "search_aliases", ()))))]
        sizes = []
        for span, text in enumerate(_spans(_prose(note))):
            counts = self.count(text)
            sizes.append(sum(counts.values()))
            rows.extend((word, span, often) for word, often in counts.items())
        return rows, sizes


class Shelf:
    """The words of the notes that a prompt is compared with. A note goes by its place in the list."""

    def __init__(self, pool, table):
        self.notes, self.sizes, self.rows, self.starts = [], [], defaultdict(list), None
        reader, remaining = Reader(table), 4_000_000
        for note in pool:
            if remaining <= 0 or len(self.notes) >= 5000:
                break
            remaining -= min(len(note.body), 65536)
            rows, sizes = reader.digest(note)
            self.add(note, rows, sizes)

    def add(self, note, rows, sizes):
        for word, span, often in rows:
            self.rows[word].append((len(self.notes), span, often))
        self.notes.append(note)
        self.sizes.append(sizes)

    def _sorted(self):
        if self.starts is None:
            self.starts = defaultdict(list)
            for word in self.rows:
                if len(word) >= 4 and word.isalpha():
                    self.starts[word[:4]].append(word)
                    if len(word) >= 5:
                        self.starts[word[:3], len(word)].append(word)
                        self.starts["-" + word[-3:], len(word)].append(word)
        return self.starts

    def holds(self, word):
        return word in self.rows

    def starting(self, start, limit):
        return self._sorted().get(start, [])

    def edged(self, word, limit):
        """Words of about this length with the same first or last three letters."""
        starts = self._sorted()
        return [other for size in (-1, 0, 1) for edge in (word[:3], "-" + word[-3:]) for other in starts.get((edge, len(word) + size), ())]

    def places(self, words):
        """{word: [(place, span, how often)]}"""
        return {word: self.rows[word] for word in words if word in self.rows}

    def spans(self, place):
        """How many words each span of a note has."""
        return self.sizes[place]

    def numbers(self, place, wanted):
        note = self.notes[place]
        return _numbers(note.title + " " + REPLACED.sub("", note.body[:65536]))

    def load(self, place):
        """The note as it is now, or None if it may not be shown."""
        return self.notes[place]


def answer(pool, query, *, root=None, limit=None, shelf=None):
    """[(score, note, passage)] for a prompt nobody asked to search for: silent unless the match is unlikely to be chance."""
    limit = MOST if limit is None else limit
    table = _dictionary(root)
    query = dated(query, pool, shelf.years if shelf else None)
    spoken = _spoken_in(query, guess=True)
    chatter = frozenset().union(*(_EVERYDAY[at] for at in spoken))
    typed = list(_tokens(query[:16000]))
    if not spoken and sum(w in _GENERIC for w in typed) >= 2:
        spoken = (ENGLISH,)
    # In a short question "release" or "cache" is the topic. In a long one it describes the code on the screen.
    lengthy = len(set(typed)) > BRIEF
    named = {_fold(m[0]) for m in re.finditer(r"[^\W_]{5,}", query[:1500]) if any(c.isupper() for c in m[0][1:]) and not m[0].isupper()}
    # "Atlas'taki": what follows the name is its ending.
    endings = {m[1] for m in _ENDING.finditer(_fold(query[:16000]))}
    words, subject, topics = {}, set(), set()
    for term, row in _scan(query[:16000], table):
        term = " ".join(_tokens(row[0])) if row else term
        if row or len(term) >= 2 or _DENSE.fullmatch(term):  # Hindi vowel signs cut words into single letters
            light = not row and (term in chatter or term in _GENERIC or lengthy and _technical(term))
            words.setdefault(term, LIGHT if light else 1.)
            if not light and (len(term) != 2 or not _KANA.fullmatch(term)):
                subject.add(term)
                if row or term not in endings and not _ordinary(term, spoken):
                    topics.add(term)
    if not subject:
        return []
    shelf = shelf or Shelf(pool, table)
    left = [COMPARED]
    total, asked, taken, sole = max(100, len(shelf.notes)), [], set(), set()
    for word, light in words.items():
        kin = {other: factor for other, factor in _kin(word, shelf, left).items() if other not in taken}
        taken.update(kin)
        held = shelf.places(kin)
        if held:
            holders = {place for rows in held.values() for place, _, _ in rows}
            rare = log(1 + (total - len(holders) + .5) / (len(holders) + .5)) / log(2 * total + 2)
            asked.append((light * rare, kin, word, held))
            if word in named and word in held and len(holders) == 1:
                sole.update(holders)
    asked = sorted(asked, key=lambda item: -item[0])[:32]
    line = CERTAIN + LENGTHY * log(len(words) / 8) + TECHNICAL * (lengthy and sum(map(_technical, words)) >= 2)
    found = defaultdict(lambda: defaultdict(dict))  # {place: {span: {number of the word in asked: how often}}}
    most, here = Counter(), defaultdict(set)
    close = [{other for other in kin if _alike(word, other)} for _, kin, word, _ in asked]
    for at, (weight, kin, _, held) in enumerate(asked):
        for word, rows in held.items():
            for place, span, often in rows:
                here[place].add(word)
                counts = found[place][span]
                # The title counts once for each word of the prompt, the text as often as it holds the word.
                counts[at] = max(counts.get(at, 0), kin[word]) if span == HEADING else counts.get(at, 0) + often * kin[word]
        for place in {place for rows in held.values() for place, _, _ in rows}:
            most[place] += weight * 2.2
    rows = []
    wanted = _numbered(_fold(query)) if any(map(str.isdecimal, query)) else {}
    for place, spans in found.items():
        if most[place] < min(line, LATER) and place not in sole:
            continue
        heading, best = spans.get(HEADING, {}), (0., 0, 0)
        for span, size in enumerate(shelf.spans(place)):
            length, counts = 1.2 * (.25 + .0075 * size), spans.get(span, {})
            score, hits = 0, set()
            for at in heading.keys() | counts.keys():
                often = counts.get(at, 0) + TITLE * heading.get(at, 0)
                score += asked[at][0] * 2.2 * often / (often + length)
                hits.add(at)
            if score > best[0]:
                best = score, hits, span
        score, hits, span = best
        on = {asked[at][2] for at in hits if any(word in here.get(place, ()) for word in close[at])}
        # "build-1228" names one thing as surely as two words do.
        if score and (len(on & topics) + any(_NUMBER.search(word) for word in on & topics) >= 2 or place in sole or subject <= {asked[at][2] for at in hits} or
                      on & topics and len(on & subject) >= max(2, MOSTLY * len(subject))):
            if wanted:
                score *= _agreement(wanted, shelf.numbers(place, wanted))
            rows.append((score, place, len(on & topics), span))
    rows.sort(key=lambda row: (-row[0], row[1]))
    weights = {w: weight * f for weight, kin, _, _ in asked for w, f in kin.items()}
    reader, loaded = Reader(table), {}

    def told(text):
        return sum(weights.get(w, 0) for w in reader.count(text))

    while rows:
        if rows[0][0] < line and rows[0][1] not in sole:
            return []
        least = min(line, rows[0][0])  # Lower for the only note with a product's own spelling.
        chosen = [row for row in rows if row[0] >= max(least, WEAKER * rows[0][0])][:limit]
        if len(chosen) < limit:
            first = shelf.notes[chosen[0][1]].created
            chosen += [row for row in rows if row not in chosen and row[0] >= LATER and row[2] >= chosen[0][2] / 2
                       and shelf.notes[row[1]].created > first + 43200][:1]
        for _, place, _, _ in chosen:
            if place not in loaded:
                loaded[place] = shelf.load(place)
        if all(loaded[row[1]] for row in chosen):
            break
        rows = [row for row in rows if loaded.get(row[1], True)]  # One of them may no longer be shown.
    else:
        return []
    shown = []
    for score, place, _, span in chosen:
        note = loaded[place]
        text = list(_spans(_prose(note)))
        text = " ".join(text[min(span, len(text) - 1)].split())
        shown.append((score, note, max(_windows(text), key=told, default=note.title)))
    return shown


# This line names another note, for its own project only. It is no part of the text.
REPLACED = re.compile(r"\ASupersedes: \[\[[^\]\n]*\]\]\s*")


def _prose(note):
    body = REPLACED.sub("", note.body[:65536])
    if body.startswith("---\n"):
        header, sep, rest = body[4:].partition("\n---")
        body = rest if sep else body
    return re.sub(r"(?im)^aliases:.*$", "", body)  # They count with the title and are not shown.

