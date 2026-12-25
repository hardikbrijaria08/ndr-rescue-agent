"""Minimize free-text PII before local intent classification."""
import re

EMAIL = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+")
URL = re.compile(r"https?://\S+|www\.\S+", re.I)
# Address/name details can be free text. Keep only the intent cue when
# a message appears to contain them, rather than trying to recognize every name.
ADDRESS_DETAIL = re.compile(r"\b(?:my (?:new )?address (?:is|:)|i live at|(?:deliver|ship) to\s+(?:flat|house|apartment|\d)|flat\s*\d|house\s*\d|apartment\s*\d|landmark\s*:|street\s*\d|near\s+the\s+|address\s*:)\b|पता\s*[:ः]|मकान\s*\d|முகவரி\s*[:：]|வீட்டு எண்\s*\d", re.I)
NAME_DETAIL = re.compile(r"\b(?:my name is|name\s*:|i am called|mera naam|mera name)\s+[^,;.!?\n]+|मेरा नाम\s+[^,;।\n]+|என் பெயர்\s+[^,;.\n]+",re.I)

def mask_text(message, event=None):
    text = str(message)
    if ADDRESS_DETAIL.search(text):
        return "Customer supplied address or delivery location details [ADDRESS REDACTED]"
    if event:
        customer=event.get("customer") or {}
        address=event.get("address") or {}
        values=[customer.get("name"),customer.get("phone"),customer.get("email"),
                event.get("awb"),event.get("ndr_id")]
        values += [address.get(k) for k in ("line1","line2","landmark","city","pincode")]
        for value in sorted({str(v) for v in values if v and len(str(v))>=3},key=len,reverse=True):
            text=re.sub(re.escape(value),"[REDACTED]",text,flags=re.I)
    text=EMAIL.sub("[EMAIL]",text)
    text=URL.sub("[URL]",text)
    text=NAME_DETAIL.sub("[NAME]",text)
    return re.sub(r"\d+(?:[\s+()./-]*\d+)*","#",text)
