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


def dated(query, pool):
    """Write a spoken date the way notes do, "3 December" as 2026-12-03, when a note here has that day."""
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
        known = {m for note in pool for m in written.findall(note.title + " " + note.body[:65536])}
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


def _agreement(wanted, text):
    """More for the number that was asked for, less for another number beside the same word."""
    if not wanted:
        return 1.
    held = defaultdict(set)
    for a, number, other, b in _NUMBERED.findall(_fold(text)):
        held[(a or b)[:5]].add(int(number or other))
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


def _chatter(query):
    """The everyday words of the language a prompt is in. One language's "die" or "son" is a topic in another."""
    words = [w for w in _tokens(query[:16000]) if w not in _GENERIC]
    counts = [sum(w in known for w in words) for known in _EVERYDAY]
    most = max(counts)
    if most < 2 or 5 * most < len(words):
        return frozenset()
    return frozenset().union(*(known for known, count in zip(_EVERYDAY, counts) if count == most))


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
        agrees = _agreement(wanted, note.title + " " + body)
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
formula sheets select schema middleware localhost pipeline compose""".split())
PASSAGE = 900    # characters that are scored together
CERTAIN = 2.1    # a score is counted in words that one note alone holds: below this nothing is shown
LENGTHY = .2     # more for every time a prompt is 2.7 times as long as one of 8 words
TECHNICAL = 1.   # more for a prompt with two words of software
LIGHT = .3       # what an everyday word or a word of software weighs
SHARED = .5      # two words are one when this share of the longer one is their common beginning
INFLECTED = .9
TYPO = .6
TITLE = 3        # a word of the title or an alias counts as this many occurrences
WEAKER = .7      # a note below this share of the best one stays out
LATER = 1.7      # unless it is newer and reaches this
BRIEF = 8        # different words of a short prompt
MOST = 3
COMPARED = 400_000  # pairs of words for one prompt


def _technical(word):
    return word in _SOFTWARE or any(len(word) > len(root) >= 3 and root in _SOFTWARE for root in (word[:-1], word[:-2], word[:-3]))


def _kin(word, vocabulary, starts, left):
    """The words of the notes that are this word with another ending: {word: factor}. A typing slip only when there is none.

    What is left of the comparisons bounds the time in a notebook with very many words. Exact words always count.
    """
    found = {word: 1.} if word in vocabulary else {}
    if not word.isalpha() or len(word) < 4:
        return found
    for other in _some(starts.get(word[:4], ()), left):
        if other != word:
            need = ceil(SHARED * max(len(word), len(other)))
            if other[:need] == word[:need]:
                found[other] = INFLECTED
    if not found and len(word) >= 5:
        found = {other: TYPO for size in (-1, 0, 1) for edge in (word[:3], "-" + word[-3:])
                 for other in _some(starts.get((edge, len(word) + size), ()), left) if _one_edit(word, other)}
    return found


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


def answer(pool, query, *, root=None, limit=None):
    """[(score, note, passage)] for a prompt nobody asked to search for: silent unless the match is unlikely to be chance."""
    limit = MOST if limit is None else limit
    table = _dictionary(root)
    query = dated(query, pool)
    chatter = _chatter(query)
    # In a short question "release" or "cache" is the topic. In a long one it describes the code on the screen.
    lengthy = len(set(_tokens(query[:16000]))) > BRIEF
    named = {_fold(m[0]) for m in re.finditer(r"[^\W_]{5,}", query[:1500]) if any(c.isupper() for c in m[0][1:]) and not m[0].isupper()}
    words = {}
    for term, row in _scan(query[:16000], table):
        term = " ".join(_tokens(row[0])) if row else term
        if row or len(term) >= 2 or _DENSE.fullmatch(term):  # Hindi vowel signs cut words into single letters
            words.setdefault(term, LIGHT if not row and (term in chatter or term in _GENERIC or lengthy and _technical(term)) else 1.)
    subject = {w for w, weight in words.items() if weight == 1 and (len(w) != 2 or not _KANA.fullmatch(w))}
    if not subject:
        return []
    wanted = _numbered(_fold(query)) if any(map(str.isdecimal, query)) else {}
    docs, vocabulary, known, remaining = [], set(), {}, 4_000_000

    def read(text):
        if table:
            return {" ".join(_tokens(row[0])) if row else term for term, row in _scan(text, table)}
        found = set()
        for run in set(_WORD.findall(_fold(text))):
            parts = known.get(run)
            if parts is None:
                parts = known[run] = tuple(_split(run))
            found.update(parts)
        return found

    def count(text):
        if table:
            return Counter(" ".join(_tokens(row[0])) if row else term for term, row in _scan(text, table))
        return Counter(part for run in _WORD.findall(_fold(text)) for part in known.get(run) or tuple(_split(run)))

    for note in pool:
        if remaining <= 0 or len(docs) >= 5000:
            break
        remaining -= min(len(note.body), 65536)
        title, heading, held = _held_words(note, read)
        docs.append((note, heading, held))
        vocabulary |= held
    starts = defaultdict(list)
    for word in vocabulary:
        if len(word) >= 4 and word.isalpha():
            starts[word[:4]].append(word)
            if len(word) >= 5:
                starts[word[:3], len(word)].append(word)
                starts["-" + word[-3:], len(word)].append(word)
    left = [COMPARED]
    total, asked, taken, sole = max(100, len(docs)), [], set(), set()
    for word, light in words.items():
        kin = {other: factor for other, factor in _kin(word, vocabulary, starts, left).items() if other not in taken}
        taken.update(kin)
        if kin:
            holders = sum(not held.isdisjoint(kin) for _, _, held in docs)
            rare = log(1 + (total - holders + .5) / (holders + .5)) / log(2 * total + 2)
            asked.append((light * rare, kin, word in subject))
            if word in named and kin.get(word) and holders == 1:
                sole.add(next(place for place, doc in enumerate(docs) if word in doc[2]))
    asked = sorted(asked, key=lambda item: -item[0])[:32]
    every = set().union(*(kin for _, kin, _ in asked)) if asked else set()
    line = CERTAIN + LENGTHY * log(len(words) / 8) + TECHNICAL * (lengthy and sum(map(_technical, words)) >= 2)
    rows = []
    for place, (note, heading, held) in enumerate(docs):
        here = held & every
        if not here or sum(weight for weight, kin, _ in asked if not here.isdisjoint(kin)) * 2.2 < min(line, LATER) and place not in sole:
            continue
        best = (0., 0, "")
        for text in _spans(_prose(note)):
            counts = count(text)
            length = 1.2 * (.25 + .0075 * sum(counts.values()))
            score = hits = 0
            for weight, kin, topic in asked:
                often = sum(counts[w] * f for w, f in kin.items() if w in counts) + TITLE * max((f for w, f in kin.items() if w in heading), default=0)
                if often:
                    score += weight * 2.2 * often / (often + length)
                    hits += topic
            if score > best[0]:
                best = score, hits, text
        score, hits, text = best
        if score:
            rows.append((score * _agreement(wanted, note.title + " " + note.body[:65536]), place, note, hits, text))
    rows.sort(key=lambda row: (-row[0], row[1]))
    if rows and rows[0][0] < line and rows[0][1] in sole:
        line = rows[0][0]  # The only note with a product's own spelling.
    if not rows or rows[0][0] < line:
        return []
    chosen = [row for row in rows if row[0] >= max(line, WEAKER * rows[0][0])][:limit]
    if len(chosen) < limit:
        chosen += [row for row in rows if row not in chosen and row[0] >= LATER and row[3] >= chosen[0][3] / 2
                   and row[2].created > chosen[0][2].created + 43200][:1]
    weights = {w: weight * f for weight, kin, _ in asked for w, f in kin.items()}

    def told(text):
        return sum(weights.get(w, 0) for w in set(count(text)))
    return [(score, note, max(_windows(" ".join(text.split())), key=told, default=note.title)) for score, _, note, _, text in chosen]


def _prose(note):
    body = note.body[:65536]
    if body.startswith("---\n"):
        header, sep, rest = body[4:].partition("\n---")
        body = rest if sep else body
    return re.sub(r"(?im)^aliases:.*$", "", body)  # They count with the title and are not shown.


def _held_words(note, read):
    title, body = _layout(note)
    heading = read(" ".join((title, *getattr(note, "search_aliases", ()))))
    return title, heading, heading | read(body)
