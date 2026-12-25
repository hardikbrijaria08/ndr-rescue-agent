"""Constrained customer-facing copy. Keep policy and translation separate."""
import re
LANG = ('en','hinglish','hi','ta')
COPY = {}
def add(key,*values):
    assert len(values)==4
    COPY[key]=dict(zip(LANG,values))

def say(lang,key,**values):
    return COPY[key][lang].format(**values)

def detect(text, previous='en'):
    # Keep the conversation language for isolated slots, digits and neutral approvals.
    if re.search('[\u0b80-\u0bff]',text): return 'ta'
    if re.search('[\u0900-\u097f]',text): return 'hi'
    if re.search(r'\b(kal|kl|parso[n]?|aaj|baad|subah|subha|shaa?m|dopahar|dopehar|kr|kar|karo|kara|karwa|karna|bhej|chahiye|haan?|han|hai|nahi|nhi|kab|kya|kaun|galat|bhaiya|wapas|lunga|kyun|ji|theek|karunga|ghar|tha|kardo|karado|krdo|bhejna)\b',text,re.I): return 'hinglish'
    if re.search(r'\b(deliver|tomorrow|today|next week|please|can you|my|would|want|need|instead|could|incorrect|give|send|never|pay online|change|the|what|you|sorry i)\b',text,re.I): return 'en'
    return previous if previous in LANG else 'en'

add('hello','We missed you on delivery. Choose a new slot, correct your address or ask about payment.','Delivery nahi ho paayi. Naya time, address change ya payment mein madad chahiye?', 'डिलीवरी नहीं हो सकी। नया समय चुनें, पता सुधारें या भुगतान के बारे में पूछें।','டெலிவரி செய்ய முடியவில்லை. நேரம், முகவரி அல்லது பணம் செலுத்தும் முறையை மாற்ற உதவலாமா?')
add('choose','Choose a language below · Bhasha chunein · भाषा चुनें · மொழியைத் தேர்ந்தெடுக்கவும்', *['English · Hinglish · हिन्दी · தமிழ்']*3)
add('morning','morning','subah','सुबह','காலை')
add('afternoon','afternoon','dopahar','दोपहर','மதியம்')
add('evening','evening','shaam','शाम','மாலை')
add('slot','For {d}, which slot works — morning, afternoon or evening?', '{d} ko kis time delivery chahiye — subah, dopahar ya shaam?', '{d} को डिलीवरी कब चाहिए — सुबह, दोपहर या शाम?', '{d} அன்று எந்த நேரம் வசதி — காலை, மதியம் அல்லது மாலை?')
add('day','Which date works for you? {days}', 'Kaunsi date theek rahegi? {days}', 'कौन सी तारीख ठीक रहेगी? {days}', 'எந்தத் தேதி வசதியாக இருக்கும்? {days}')
add('range','We deliver today through the next three days, except Sundays. Please choose from {days}.','Aaj se agle 3 din tak delivery ho sakti hai, Sunday ko nahi. Date chunein — {days}.','आज से अगले तीन दिन तक डिलीवरी हो सकती है, रविवार को नहीं। तारीख चुनें — {days}।','இன்று முதல் அடுத்த மூன்று நாட்களுக்குள் ஞாயிறு தவிர ஒரு தேதியைத் தேர்வு செய்யவும் — {days}.')
add('reattempt','Confirm delivery on {d} in the {s}?','{d} ko {s} delivery confirm kar doon?', '{d} को {s} की डिलीवरी पक्की करूँ?', '{d} அன்று {s} டெலிவரியை உறுதி செய்யலாமா?')
add('address_update','Use this address? {addr}', 'Is address par bhejein? {addr}', 'इस पते पर भेजें? {addr}', 'இந்த முகவரிக்கு அனுப்பலாமா? {addr}')
add('address','Please include the house or flat number, street, nearby landmark and six-digit PIN.', 'House ya flat number, gali, paas ka landmark aur 6 digit ka PIN bhejein.', 'मकान या फ्लैट नंबर, गली, पास की पहचान और छह अंकों का पिन भेजें।','வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்.')
add('pin','Please send a valid six-digit PIN.', 'Sahi 6 digit ka PIN bhejein.', 'छह अंकों का सही पिन भेजें।', 'சரியான ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்.')
add('unserved','We cannot deliver to that PIN. Please send another serviceable PIN.', 'Is PIN par delivery nahi hoti. Dusra PIN bhejein.', 'इस पिन पर डिलीवरी नहीं होती। दूसरा पिन भेजें।', 'இந்தப் பகுதிக்கு டெலிவரி இல்லை. வேறு அஞ்சல் குறியீட்டை அனுப்பவும்.')
add('prepaid','Switch from cash to online payment and request a payment link?', 'Cash ki jagah online payment ka link mangva doon?', 'नकद की जगह ऑनलाइन भुगतान का लिंक मँगवाएँ?', 'ரொக்கத்திற்குப் பதிலாக ஆன்லைன் கட்டண இணைப்பைக் கோரலாமா?')
add('rto','Return this order to the sender? This will stop delivery.', 'Order wapas bhej dein? Phir delivery nahi hogi.', 'ऑर्डर वापस भेजें? फिर डिलीवरी नहीं होगी।', 'பார்சலை அனுப்பியவருக்குத் திருப்பி அனுப்பலாமா? டெலிவரி நிறுத்தப்படும்.')
add('done_reattempt','Delivery rescheduled for {d}, {s}.','Delivery {d} ko {s} ke liye reschedule ho gayi hai.', 'डिलीवरी {d} को {s} के लिए तय हो गई है।', '{d} அன்று {s} டெலிவரி செய்யப் பதிவு செய்யப்பட்டது.')
add('done_address_update','Your delivery address has been updated.', 'Aapka delivery address update ho gaya hai.', 'आपका पता बदल दिया गया है।','உங்கள் முகவரி மாற்றப்பட்டது.')
add('done_prepaid','Online payment requested. Use only the official payment link.','Online payment request ho gayi hai. Sirf official link se pay karein.', 'ऑनलाइन भुगतान का अनुरोध दर्ज हुआ। केवल आधिकारिक लिंक से भुगतान करें।','ஆன்லைன் கட்டணம் கோரப்பட்டது. அதிகாரப்பூர்வ இணைப்பை மட்டும் பயன்படுத்தவும்.')
add('done_rto','Your return request has been recorded.', 'Aapki return request darj ho gayi hai.', 'वापसी का अनुरोध दर्ज हो गया है।','திருப்பி அனுப்பும் கோரிக்கை பதிவாகியது.')
add('redirect','I can help with delivery. Would you like to change the time, address or payment method?', 'Main delivery mein madad kar sakta hoon. Time, address ya payment badalna hai?', 'मैं डिलीवरी में मदद कर सकता हूँ। समय, पता या भुगतान का तरीका बदलना है?', 'டெலிவரி தொடர்பாக உதவ முடியும். நேரம், முகவரி அல்லது கட்டண முறையை மாற்ற வேண்டுமா?')
add('no_promise','I cannot promise a refund, discount or free delivery. Would you prefer redelivery or a return?', 'Refund, discount ya free delivery ka vaada nahi kar sakte. Dobara delivery ya return?', 'रिफंड, छूट या मुफ्त डिलीवरी का वादा नहीं कर सकते। दोबारा डिलीवरी या वापसी?', 'பணம் திரும்புதல், தள்ளுபடி அல்லது இலவச டெலிவரிக்கு உறுதி அளிக்க முடியாது. மீண்டும் டெலிவரி வேண்டுமா அல்லது திருப்பி அனுப்பவா?')
add('close_politely','Sorry for the trouble. I’ll close this chat. Select Help to reach our team.', 'Pareshani ke liye maaf karein. Chat band kar rahe hain. Team ke liye Help chunein.', 'असुविधा के लिए माफ़ करें। चैट बंद कर रहे हैं। टीम से बात करने के लिए मदद चुनें।','சிரமத்திற்கு மன்னிக்கவும். உரையாடலை முடிக்கிறேன். குழுவைத் தொடர்புகொள்ள உதவியைத் தேர்வு செய்யவும்.')
add('handoff','Our delivery team will review this chat.', 'Hamari delivery team is chat ko dekhegi.', 'हमारी टीम इस चैट की जाँच करेगी।','எங்கள் குழு இந்த உரையாடலைப் பார்க்கும்.')
add('reminder','Still need your parcel? Reply here for help.', 'Parcel abhi bhi chahiye? Yahan reply karein.', 'क्या अभी भी पार्सल चाहिए? यहाँ जवाब दें।','பார்சல் இன்னும் வேண்டுமா? இங்கே பதிலளிக்கவும்.')
add('withdraw','No changes made. What would you prefer?', 'Koi change nahi kiya. Aap kya chahenge?', 'कोई बदलाव नहीं हुआ। आप क्या चाहेंगे?', 'மாற்றம் செய்யவில்லை. என்ன செய்ய வேண்டும்?')
add('help','Help','Help','मदद','உதவி')
add('yes','Confirm','Haan','हाँ','ஆம்')
add('no','No','Nahi','नहीं','இல்லை')
add('send','Send','Bhejein','भेजें','அனுப்பு')
add('busy','Checking your request…','Request check ho rahi hai…','अनुरोध की जाँच हो रही है…','கோரிக்கை சரிபார்க்கப்படுகிறது…')
add('blocked','Messages stopped','Messages band hain','संदेश बंद हैं','செய்திகள் நிறுத்தப்பட்டன')
add('type','Write a message','Message likhein','संदेश लिखें','செய்தியை எழுதவும்')
add('prepaid_info','The courier system can send an official payment link for eligible cash orders. Never share a PIN or OTP.', 'COD order ke liye official payment link mil sakta hai. PIN ya OTP share na karein.', 'नकद वाले ऑर्डर के लिए आधिकारिक भुगतान लिंक मिल सकता है। पिन या ओटीपी साझा न करें।','தகுதியுள்ள ஆர்டர்களுக்கு அதிகாரப்பூர்வ கட்டண இணைப்பு கிடைக்கும். PIN அல்லது OTP பகிர வேண்டாம்.')
add('return_info','Returning the parcel stops delivery. We cannot guarantee a refund.', 'Parcel wapas bhejne se delivery ruk jaayegi. Refund ki guarantee nahi de sakte.', 'पार्सल वापस भेजने से डिलीवरी रुक जाएगी। रिफंड की गारंटी नहीं दे सकते।','பார்சலைத் திருப்பினால் டெலிவரி நிறுத்தப்படும். பணம் திரும்பக் கிடைக்கும் என உறுதி தர முடியாது.')

# Reason-specific openings. Do not imply a choice or approval was already made.
add('hello_address','We could not locate your delivery address. Please share the correct house or flat number, landmark and PIN, or tell us how else we can help.',
    'Delivery ka address nahi mil paya. Sahi house ya flat number, landmark aur PIN bhejein, ya batayein aur kya madad chahiye.',
    'डिलीवरी का पता नहीं मिल पाया। सही मकान या फ्लैट नंबर, पास की पहचान और पिन बताएं, या बताएं कि और क्या मदद चाहिए।',
    'டெலிவரி முகவரியைக் கண்டுபிடிக்க முடியவில்லை. சரியான வீட்டு எண், அருகிலுள்ள அடையாளம், அஞ்சல் குறியீட்டை அனுப்பவும் அல்லது வேறு உதவி கேட்கவும்.')
add('hello_future','You requested delivery at another time. Which date and slot would work for you?',
    'Aapne doosre time par delivery maangi thi. Kaunsi date aur time theek rahega?',
    'आपने दूसरे समय पर डिलीवरी मांगी थी। कौन सी तारीख और समय ठीक रहेगा?',
    'வேறு நேரத்தில் டெலிவரி கேட்டிருந்தீர்கள். எந்த தேதி மற்றும் நேரம் வசதியாக இருக்கும்?')
add('hello_cod','Cash payment was not available at delivery. Would you prefer an official online payment link or a new delivery slot?',
    'Delivery ke waqt cash payment nahi ho paayi. Official online payment link chahiye ya naya delivery slot?',
    'डिलीवरी के समय नकद भुगतान नहीं हो पाया। आधिकारिक ऑनलाइन भुगतान लिंक चाहिए या नया डिलीवरी समय?',
    'டெலிவரியின் போது ரொக்கப் பணம் செலுத்த முடியவில்லை. அதிகாரப்பூர்வ ஆன்லைன் கட்டண இணைப்பு வேண்டுமா அல்லது புதிய டெலிவரி நேரமா?')
add('hello_refused','The last delivery was declined. Tell us whether you would prefer another delivery attempt or to return the parcel.',
    'Pichhli delivery lene se mana kiya gaya tha. Batayein dobara delivery chahiye ya parcel wapas bhejna hai.',
    'पिछली डिलीवरी लेने से मना किया गया था। बताएं कि दोबारा डिलीवरी चाहिए या पार्सल वापस भेजना है।',
    'கடந்த டெலிவரி ஏற்கப்படவில்லை. மீண்டும் டெலிவரி வேண்டுமா அல்லது பார்சலைத் திருப்பி அனுப்ப வேண்டுமா என்று தெரிவிக்கவும்.')
add('formal_prefix','Hello. ','Namaste. ','नमस्कार। ','வணக்கம். ')

OPENING_KEYS = {'ADDRESS_ISSUE':'hello_address','FUTURE_DELIVERY_REQUESTED':'hello_future',
                'COD_NOT_READY':'hello_cod','CUSTOMER_REFUSED':'hello_refused',
                'NOT_ORDERED':'hello_refused','CUSTOMER_NOT_ORDERED':'hello_refused'}

def opening(event,lang):
    from brand_policy import policy
    key=OPENING_KEYS.get(event.get('reason_code'),'hello')
    return (say(lang,'formal_prefix') if policy(event)['tone']=='formal' else '')+say(lang,key)
