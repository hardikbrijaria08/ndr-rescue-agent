"""Per-brand settings. Defaults preserve the full client-approved policy."""
import json
import os
from pathlib import Path

ACTIONS = {"reattempt","address_update","prepaid","rto"}
LANGUAGES = ("en","hinglish","hi","ta")
DEFAULT = {"tone":"friendly","allowed_actions":sorted(ACTIONS),"languages":list(LANGUAGES)}
PATH = Path(os.getenv("BRAND_CONFIG", Path(__file__).with_name("brands.json")))

def load():
    data=json.loads(PATH.read_text(encoding="utf-8"))
    if not isinstance(data,dict): raise ValueError("Invalid brand config")
    for name, override in data.items():
        if not isinstance(override,dict) or set(override)-set(DEFAULT):
            raise ValueError("Invalid brand setting")
        policy={**DEFAULT,**override}
        if (policy["tone"] not in ("friendly","formal") or
            not isinstance(policy["allowed_actions"],list) or
            any(a not in ACTIONS for a in policy["allowed_actions"]) or
            not isinstance(policy["languages"],list) or not policy["languages"] or
            any(l not in LANGUAGES for l in policy["languages"])):
            raise ValueError("Invalid brand policy")
    return data
CONFIG=load()

def policy(event):
    return {**DEFAULT,**CONFIG.get("default",{}),**CONFIG.get(event.get("brand"),{})}

def action_allowed(event,action):
    return action=="opt_out" or action in policy(event)["allowed_actions"]

def language_allowed(event,lang):
    return lang in policy(event)["languages"]
