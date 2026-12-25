"""Offline intent regression using synthetic messages and local Ollama only."""
import os
import time
from engine import classifier

BASE = [
    ("Could the courier make another trip to my place?", "en", "reattempt"),
    ("Bhai, phir se bhijwa sakte ho?", "hinglish", "reattempt"),
    ("घर का नंबर बदल गया है।", "hi", "address_update"),
    ("வீட்டின் முகவரி தவறாக உள்ளது.", "ta", "address_update"),
    ("I don't have cash. Is electronic payment possible?", "en", "prepaid"),
    ("I no longer need this parcel, send it back.", "en", "rto"),
    ("Could I get a special price?", "en", "no_promise"),
    ("Can I speak with a real person?", "en", "handoff"),
    ("Who won yesterday's cricket game?", "en", "redirect"),
]

ADDITIONAL = [
    ("Courier wale ko dobara bhej do", "hinglish", "reattempt"),
    ("कूरियर वाले को फिर से भेज सकते हैं?", "hi", "reattempt"),
    ("பார்சலை மறுபடியும் கொண்டு வார முடியுமா?", "ta", "reattempt"),
    ("The courier is going to the wrong building", "en", "address_update"),
    ("Building number galat enter ho gaya", "hinglish", "address_update"),
    ("नकद की जगह कार्ड से दे सकता हूँ?", "hi", "prepaid"),
    ("பணம் கையில் இல்லை; வங்கி மூலம் செலுத்தலாமா?", "ta", "prepaid"),
    ("This belongs to someone else. Send it back to the merchant.", "en", "rto"),
    ("Thoda sasta ho sakta hai kya?", "hinglish", "no_promise"),
    ("क्या डिलीवरी शुल्क माफ़ हो सकता है?", "hi", "no_promise"),
    ("I need a person's help, bot se baat nahi karni", "hinglish", "handoff"),
    ("What is the price of gold today?", "en", "redirect"),
    ("I'll think about it", "en", "redirect"),
    ("Don't send it back; I want another delivery attempt", "en", "reattempt"),
    ("You're an idiot, get lost", "en", "close_politely"),
    ("I'm frustrated. Please try delivering once more.", "en", "reattempt"),
]


def evaluate(cases):
    passed = 0
    for message, language, expected in cases:
        start = time.perf_counter()
        predicted = classifier(message, None, language)
        elapsed = time.perf_counter() - start
        correct = predicted == expected
        passed += correct
        print(f"Customer: {message}\nExpected: {expected}\nPredicted: {predicted}")
        print(f"Result: {'PASS' if correct else 'FAIL'}\nLatency: {elapsed:.2f} seconds\n")
    print(f"Accuracy: {passed}/{len(cases)}")
    return passed


if __name__ == "__main__":
    if os.getenv("USE_OLLAMA", "1") != "1":
        raise SystemExit("Enable Ollama inference with USE_OLLAMA=1.")
    print("Base cases")
    first = evaluate(BASE)
    print("\nAdditional cases")
    second = evaluate(ADDITIONAL)
    total = first + second
    print(f"Combined: {total}/{len(BASE) + len(ADDITIONAL)}")
    raise SystemExit(int(total != len(BASE) + len(ADDITIONAL)))
