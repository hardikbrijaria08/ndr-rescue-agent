"""Pure conversation transitions. Each turn returns a state and a message key."""
from datetime import datetime, date, timedelta, timezone
from uuid import uuid4
import re
from words import say, detect, LANG
IST=timezone(timedelta(hours=5, minutes=30))
YES = {"yes", "yes correct", "yes please", "correct", "confirm", "confirmed",
       "go ahead", "please proceed", "yes go ahead", "ok", "okay", "sure",
       "yep", "yep works for me", "sounds good", "sounds good go ahead",
       "haan", "han", "han done", "haan done", "han ji", "haan ji",
       "haan sahi hai", "han sahi hai", "theek hai", "thik hai",
       "हाँ", "हां", "हाँ सही है", "हां सही है", "ठीक है", "ஆம்", "ஆம் சரி", "சரி"}
NO = {"no", "nope", "nahi", "nahin", "नहीं", "வேண்டாம்", "reject", "don't", "no thanks"}
SLOT = {"morning":"morning|subah|subha|सुबह|காலை",
        "afternoon":"afternoon|after lunch|dopahar|dopaher|दोपहर|மதியம்",
        "evening":"evening|shaam|sham|शाम|மாலை"}
DAY = {2:"day after tomorrow|parso|parson|परसों|நாளை மறுநாள்",
       1:"tomorrow|kal|कल|நாளை", 0:"today|aaj|आज|இன்று"}
WRITES = {"reattempt","address_update","prepaid","rto"}


def normalize(s):
    return " ".join(re.sub(r"[,!.।，。]+", " ", s.casefold()).split())


def parse_time(text, today):
    """Consume longer phrases first so 'day after tomorrow' has one date."""
    days, slots = set(), set()
    def take(pattern):
        nonlocal text
        text, count = re.subn(r"(?<!\w)(?:" + pattern + r")(?!\w)", " ", text)
        return count

    for i in range(7):
        d = today + timedelta(days=i)
        if take("|".join(d.strftime(fmt).lower() for fmt in
                         ("%a %d %b", "%A", "%a", "%Y-%m-%d"))):
            days.add(d)
    for offset, pattern in DAY.items():
        if take(pattern):
            days.add(today + timedelta(days=offset))
    for slot, pattern in SLOT.items():
        if take(pattern):
            slots.add(slot)
    return days, slots, text.strip()


YES.update(["ஆம் சரி","yes confirm","y","haan ji","yes do it","haan kar do","confirm it"])
YES.update({
    "ha", "ha ji", "hanji", "haanji",
    "hanjee", "haanjee", "han jee",
    "haan jee", "ji haan", "हाँ जी",
    "हां जी", "हाँजी", "हांजी",
    "जी हाँ", "जी हां"
})
NO.add("இல்லை")
DAY[1]+="|kl|tmrw|tmr"
SLOT["afternoon"]+="|dopehar|दोपहर में"
SLOT["morning"]+="|savera"
LANGS={"english":"en","हिन्दी":"hi","हिंदी":"hi","hindi":"hi","hinglish":"hinglish","tamil":"ta","தமிழ்":"ta"}

def stop(text):
    t=normalize(text)
    t = re.sub(
        r"\b(?:do not|don['’]t|never)\s+(?:stop|unsubscribe|opt[ -]?out)\b",
        " ",
        t
    ).strip()

    if re.fullmatch(
        r"(?:please\s+)?(?:i\s+)?(?:don['’]t|do not|no longer)\s+want\s+"
        r"(?:any\s+more\s+|any\s+|more\s+)?"
        r"(?:(?:delivery|order|shipping)\s+)?"
        r"(?:updates?|notifications?|messages?|texts?)"
        r"(?:\s+(?:anymore|any more|again|from you))?(?:\s+please)?",
        t
    ):
        return True
    return bool(re.search(r"\b(?:stop(?! wasting)|unsubscribe|opt[ -]?out|remove me from|do not (?:contact|text|message)|don['’]?t (?:message|contact|text)|no more messages|messages? mat|msg mat|band karo|text mat|mat bhej|do not send me|don.t send me|no more texts)\b|संदेश मत|मैसेज बंद|मैसेज मत|संदेश बंद|संपर्क न करें|செய்தி அனுப்ப வேண்டாம்|செய்திகளை நிறுத்த|தொடர்பு கொள்ள வேண்டாம்",t))

def dates(today):
    return [(today+timedelta(days=i)).isoformat() for i in range(4) if (today.weekday()+i)%7!=6]

def validate(action,p,event,today):
    if action=="reattempt":
        return p.get("date") in dates(today) and p.get("slot") in SLOT
    if action=="address_update":
        return bool(re.fullmatch("[1-9][0-9]{5}",p.get("pincode","")) and
                    re.search("[0-9]",p.get("line1","")) and len(p["line1"])>3 and
                    len(p.get("landmark","").strip())>=2 and p.get("city") and p["city"]==event.get("address",{}).get("city"))
    return action in ("opt_out","rto") or (action=="prepaid" and event.get("payment_mode")=="COD")

def address(message,p,city):
    p=dict(p,city=city)
    pin=re.findall(r"(?<![0-9])[0-9]{5,7}(?![0-9])",message)
    if pin: p["pincode"]=pin[-1] if len(pin)==1 else ""
    t=re.split(r"(?i)\bpin(?:code)?\b|पिनकोड|பின்கோடு|(?<!\d)\d{5,7}(?!\d)",message)[0].strip(" ,.")
    t=re.sub(r"(?i)^.*?(?:wrong\.|missing tha\.|galat hai\.|गलत है।|தவறு\.|address is(?! wrong)|address:|address -)\s*(?:it is )?","",t)
    m=re.search(r"(?i)(?:^|[, ]+)\b(?:near|landmark|opposite)\s*:?\s+(.+)$",t)
    if m:
        p["landmark"]=m[1].strip(" ,.")
        t=t[:m.start()].strip(" ,.")
    else:
        m=re.search(r"(?i)(?:^|,)\s*([^,]+?)\s+(?:ke paas|के पास|அருகில்)$",t)
        if m:
            p["landmark"]=m[1].strip()
            t=t[:m.start()].strip(" ,.")
    if re.search(r"\d",t) and len(t)>3: p["line1"]=t
    return p

def render(lang,key,p=None,options=None):
    p=p or {}
    return say(lang,key,d=p.get("date",""),s=say(lang,p["slot"]) if p.get("slot") in SLOT else "",
               days=", ".join(options or []),addr=", ".join(p.get(k,"") for k in ("line1","landmark","city","pincode")))

def turn(event,state,message,today,model=None):
    lang=state["lang"]
    t=normalize(message)
    if t in LANGS:
        lang=LANGS[t]
        if state.get("phase")=="open": return dict(state,lang=lang),say(lang,"hello")
        return dict(state,lang=lang),render(lang,state.get("prompt","hello"),state.get("p"),state.get("options"))
    lang=detect(message,lang)
    old=state.get("action")
    p=dict(state.get("p",{}))
    available=dates(today)
    def reply(key,phase="active",action=None,params=None,options=None):
        s=dict(lang=lang,phase=phase,action=action,p=params or {},prompt=key,options=options)
        if phase in ("active","collect","confirm"):
            same=state.get("prompt")==key and state.get("p",{})==s["p"]
            s["tries"]=state.get("tries",0)+1 if same else 1
            if s["tries"]>=3: return reply("handoff","human")
        if phase=="confirm": s["id"]=str(uuid4())
        return s,render(lang,key,params,options)
    if stop(message):
        return dict(lang=lang,phase="sending",id=str(uuid4()),action="opt_out",p={}),None
    if t in ("help","human","agent","operator","मदद","உதவி","talk to a human"):
        return reply("handoff","human")
    if t in YES:
        if state["phase"]=="confirm" and state.get("id") and validate(old,p,event,today):
            return dict(state,phase="sending",lang=lang),None
        if state["phase"]=="collect":
            return reply(state["prompt"],"collect",old,p,state.get("options"))
        if old=="reattempt" and state["phase"]=="confirm":
            p.pop("date",None)
            return reply("range","collect",old,p,available)
        return reply("redirect")
    if t in NO or re.search(r"not sure|maybe|pata nahi|unsure|let me think|शायद|தெரியவில்லை",t):
        return reply("withdraw")
    if re.search(r"discount|refund|free delivery|छूट|रिफंड|தள்ளுபடி",t): return reply("no_promise")
    if re.search(r"idiot|go to hell|useless|bekaar|pagal|बेकार|பயனற்ற",t): return reply("close_politely","closed")
    if re.search(r"cricket|match|score|मैच|மேட்ச்",t): return reply("redirect")
    if re.search(r"\b(?:next|this) (?:week|month|year)\b",t) and "week" not in t:
        return reply("range","collect","reattempt",{},available)
    if re.search(r"don't cancel|do not cancel|don't return|cancel mat|not tomorrow|except |avoid |not (?:the )?(?:morning|afternoon|evening)",t):
        return reply("withdraw")
    action=None
    days, slots, remainder = parse_time(t, today)
    if (
        old == "reattempt"
        and state.get("phase") == "collect"
        and state.get("prompt") in ("day", "range")
        and not days
    ):
        short = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?", remainder)

        if short:
            offered = [
                d for d in state.get("options") or []
                if d in available
            ]

            matches = [
                date.fromisoformat(d) for d in offered
                if date.fromisoformat(d).day == int(short[1])
            ]

            if len(matches) != 1:
                p.pop("date", None)
                return reply("range", "collect", old, p, offered or available)

            days.add(matches[0])
    week="next week" in t or "अगले हफ्ते" in t or "அடுத்த வாரம்" in t
    if re.search(r"\bcancel\b|return it|return order|never ordered|didn.t order|wapas|nahi chahiye|वापस|रद्द|திருப்பி|ரத்து",t):
        action="rto"
    elif re.search(r"\bupi\b|online pay|pay online|prepaid|payment link|ऑनलाइन|ஆன்லை",t):
        action="prepaid"
    elif re.search(r"address|landmark|pincode|पता|पिनकोड|முகவரி|பின்கோடு|\bflat \d|\bhouse \d",t) or (old=="address_update" and not days and not slots):
        action="address_update"
    elif days or slots or week or re.search(r"reschedul|redeliver|try again|delivery again|\d{4}-\d\d-\d\d",t):
        action="reattempt"
    elif model:
        action=model(message,old,lang)
        if action=="handoff": return reply("handoff","human")
        if action=="no_promise": return reply("no_promise")
        if action=="close_politely": return reply("close_politely","closed")
    if action and action!=old: p={}
    if action=="reattempt" and re.search(r"(?:\b(?:nahi|nhi|nahin|mat|no|not)\b|नहीं|வேண்டாம்)",t):
        correction=bool(re.match(r"^(?:no|nahi|nhi|nahin|नहीं|வேண்டாம்)\s",t) and old=="reattempt" and (slots or days))
        if not correction and not re.search(r"nahi tha|was not home|not at home|not available yesterday",t):
            return reply("withdraw")
    if action=="reattempt" and not (days or slots or week):
        # An unrecognized date correction must not preserve an old booking.
        p.pop("date",None)
    if action=="reattempt":
        if re.search(r"\b(?:next month|next year|in (?:[4-9]|[1-9][0-9]+|four|five|six|seven) days?)\b",t):
            p.pop("date",None)
            return reply("range","collect",action,p,available)
        if len(slots)==1: p["slot"]=next(iter(slots))
        if len(slots)>1: p.pop("slot",None)
        if days or week or re.search(r"\d{4}-\d\d-\d\d",t): p.pop("date",None)
        options=[x for x in available if date.fromisoformat(x) in days]
        if week:
            options=[x for x in available if date.fromisoformat(x)>=today+timedelta(days=7-today.weekday())]
            return reply("day" if options else "range","collect",action,p,options or available)
        if len(days)>1:
            return reply("day" if options else "range","collect",action,p,options or available)
        if options: p["date"]=options[0]
        if p.get("date") not in available:
            p.pop("date",None)
            return reply("range" if days or re.search(r"\d{4}-",t) else "day","collect",action,p,available)
        if "slot" not in p: return reply("slot","collect",action,p)
    elif action=="address_update":
        p=address(message,p,event["address"]["city"])
        if not validate(action,p,event,today):
            key="pin" if p.get("line1") and p.get("landmark") else "address"
            return reply(key,"collect",action,p)
    elif action=="prepaid" and event.get("payment_mode")!="COD":
        return reply("handoff","human")
    elif action not in ("rto","prepaid"):
        return reply("redirect")
    return reply(action,"confirm",action,p)
