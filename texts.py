"""Every sentence the bot can send. Fixed templates, so it can never promise something new.

Languages: en, hi (Hindi script), hinglish (Hindi in English letters), ta (Tamil).
"""

import os

OPS_CONTACT = os.environ.get("OPS_CONTACT", "ndr-desk@dellivery.example")

DAY_NAMES = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hinglish": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "ta": ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"],
}
MONTHS = {
    "en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "hinglish": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
    "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    "ta": "ஜனவரி பிப்ரவரி மார்ச் ஏப்ரல் மே ஜூன் ஜூலை ஆகஸ்ட் செப்டம்பர் அக்டோபர் நவம்பர் டிசம்பர்".split(),
}
SLOTS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}

TEXTS = {
    # --- First message, one per failure reason ---
    "open_CUSTOMER_NOT_REACHABLE": {
        "en": "Hello from Dellivery. We tried to deliver your {brand} order but could not reach you. Which day and time should we come again: morning, afternoon or evening? Reply STOP to get no more messages.",
        "hinglish": "Namaste, Dellivery se. Aapka {brand} order deliver karne aaye the, par aapse baat nahi ho payi. Dobara kis din aur kab aayein: subah, dopahar ya shaam? Message band karne ke liye STOP likhein.",
        "hi": "नमस्ते, Dellivery से। हम आपका {brand} ऑर्डर देने आए थे, पर आपसे संपर्क नहीं हो पाया। दोबारा किस दिन और कब आएँ: सुबह, दोपहर या शाम? मैसेज बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம், Dellivery இலிருந்து. உங்கள் {brand} ஆர்டரை வழங்க வந்தோம், ஆனால் உங்களைத் தொடர்பு கொள்ள முடியவில்லை. மீண்டும் எந்த நாள், எப்போது வரலாம்: காலை, மதியம் அல்லது மாலை? செய்திகளை நிறுத்த STOP என்று அனுப்பவும்.",
    },
    "open_FUTURE_DELIVERY_REQUESTED": {
        "en": "Hello from Dellivery. You asked us to bring your {brand} order later. Which day and time suits you: morning, afternoon or evening? Reply STOP to get no more messages.",
        "hinglish": "Namaste, Dellivery se. Aapne {brand} order baad mein laane ko kaha tha. Kaunsa din aur time theek rahega: subah, dopahar ya shaam? Message band karne ke liye STOP likhein.",
        "hi": "नमस्ते, Dellivery से। आपने {brand} ऑर्डर बाद में लाने को कहा था। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम? मैसेज बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம், Dellivery இலிருந்து. உங்கள் {brand} ஆர்டரைப் பிறகு கொண்டு வரச் சொன்னீர்கள். எந்த நாள், எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை? செய்திகளை நிறுத்த STOP என்று அனுப்பவும்.",
    },
    "open_ADDRESS_ISSUE": {
        "en": "Hello from Dellivery. We could not find the address for your {brand} order. Please send your house number and street, a landmark, and the 6-digit pincode. Reply STOP to get no more messages.",
        "hinglish": "Namaste, Dellivery se. Aapke {brand} order ka address nahi mila. Please ghar ka number aur gali, ek landmark aur 6 digit ka pincode bhejein. Message band karne ke liye STOP likhein.",
        "hi": "नमस्ते, Dellivery से। आपके {brand} ऑर्डर का पता नहीं मिला। कृपया मकान नंबर और गली, एक लैंडमार्क और 6 अंकों का पिनकोड भेजें। मैसेज बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம், Dellivery இலிருந்து. உங்கள் {brand} ஆர்டருக்கான முகவரியைக் கண்டுபிடிக்க முடியவில்லை. வீட்டு எண் மற்றும் தெரு, ஒரு அடையாள இடம், 6 இலக்க பின்கோடு அனுப்பவும். செய்திகளை நிறுத்த STOP என்று அனுப்பவும்.",
    },
    "open_COD_NOT_READY": {
        "en": "Hello from Dellivery. The cash for your {brand} order was not ready when we came. Would you like to pay online instead, or should we come again on another day? Reply STOP to get no more messages.",
        "hinglish": "Namaste, Dellivery se. Jab hum aapka {brand} order laaye, cash ready nahi tha. Kya aap online pay karna chahenge, ya hum kisi aur din aayein? Message band karne ke liye STOP likhein.",
        "hi": "नमस्ते, Dellivery से। जब हम आपका {brand} ऑर्डर लाए, नकद तैयार नहीं था। क्या आप ऑनलाइन भुगतान करना चाहेंगे, या हम किसी और दिन आएँ? मैसेज बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம், Dellivery இலிருந்து. உங்கள் {brand} ஆர்டரைக் கொண்டு வந்தபோது பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்த விரும்புகிறீர்களா, அல்லது வேறு நாள் வரலாமா? செய்திகளை நிறுத்த STOP என்று அனுப்பவும்.",
    },
    "open_CUSTOMER_REFUSED": {
        "en": "Hello from Dellivery. Your {brand} order was not accepted at the door. May we know why? We can deliver it again on another day, or return it to the seller. Reply STOP to get no more messages.",
        "hinglish": "Namaste, Dellivery se. Aapka {brand} order darwaze par nahi liya gaya. Kya wajah thi? Hum kisi aur din dobara la sakte hain, ya seller ko wapas bhej sakte hain. Message band karne ke liye STOP likhein.",
        "hi": "नमस्ते, Dellivery से। आपका {brand} ऑर्डर दरवाज़े पर नहीं लिया गया। क्या वजह थी? हम किसी और दिन दोबारा ला सकते हैं, या विक्रेता को वापस भेज सकते हैं। मैसेज बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம், Dellivery இலிருந்து. உங்கள் {brand} ஆர்டர் வாங்கப்படவில்லை. காரணம் சொல்ல முடியுமா? வேறு நாள் மீண்டும் கொண்டு வரலாம், அல்லது விற்பனையாளருக்குத் திருப்பி அனுப்பலாம். செய்திகளை நிறுத்த STOP என்று அனுப்பவும்.",
    },
    "open_COD_NOT_READY_cash_only": {  # for a brand that does not allow online payment
        "en": "Hello from Dellivery. The cash for your {brand} order was not ready when we came. Which day and time should we come again: morning, afternoon or evening? Reply STOP to get no more messages.",
        "hinglish": "Namaste, Dellivery se. Jab hum aapka {brand} order laaye, cash ready nahi tha. Dobara kis din aur kab aayein: subah, dopahar ya shaam? Message band karne ke liye STOP likhein.",
        "hi": "नमस्ते, Dellivery से। जब हम आपका {brand} ऑर्डर लाए, नकद तैयार नहीं था। दोबारा किस दिन और कब आएँ: सुबह, दोपहर या शाम? मैसेज बंद करने के लिए STOP लिखें।",
        "ta": "வணக்கம், Dellivery இலிருந்து. உங்கள் {brand} ஆர்டரைக் கொண்டு வந்தபோது பணம் தயாராக இல்லை. மீண்டும் எந்த நாள், எப்போது வரலாம்: காலை, மதியம் அல்லது மாலை? செய்திகளை நிறுத்த STOP என்று அனுப்பவும்.",
    },
    "reminder": {
        "en": "A reminder from Dellivery: your {brand} order is still waiting. Tell us a day and time for delivery, or what else you need.",
        "hinglish": "Dellivery se reminder: aapka {brand} order abhi bhi ruka hua hai. Delivery ka din aur time bata dein, ya jo bhi chahiye woh likhein.",
        "hi": "Dellivery से याद दिलाना: आपका {brand} ऑर्डर अभी रुका हुआ है। डिलीवरी का दिन और समय बताएँ, या जो भी चाहिए लिखें।",
        "ta": "Dellivery நினைவூட்டல்: உங்கள் {brand} ஆர்டர் இன்னும் காத்திருக்கிறது. டெலிவரிக்கான நாளும் நேரமும் சொல்லுங்கள், அல்லது வேறு என்ன தேவை என்று எழுதுங்கள்.",
    },
    # --- Re-attempt ---
    "ask_day": {
        "en": "Which day and time should we deliver: morning, afternoon or evening? We can come on {days}.",
        "hinglish": "Kis din aur kab deliver karein: subah, dopahar ya shaam? Hum {days} ko aa sakte hain.",
        "hi": "किस दिन और कब डिलीवर करें: सुबह, दोपहर या शाम? हम {days} को आ सकते हैं।",
        "ta": "எந்த நாள், எப்போது டெலிவரி செய்யலாம்: காலை, மதியம் அல்லது மாலை? {days} ஆகிய நாட்களில் வரலாம்.",
    },
    "ask_slot": {
        "en": "{date} works. Which time: morning, afternoon or evening?",
        "hinglish": "{date} theek hai. Kis time: subah, dopahar ya shaam?",
        "hi": "{date} ठीक है। किस समय: सुबह, दोपहर या शाम?",
        "ta": "{date} சரி. எந்த நேரம்: காலை, மதியம் அல்லது மாலை?",
    },
    "problem_sunday": {
        "en": "We do not deliver on Sundays.",
        "hinglish": "Sunday ko delivery nahi hoti.",
        "hi": "रविवार को डिलीवरी नहीं होती।",
        "ta": "ஞாயிற்றுக்கிழமை டெலிவரி இல்லை.",
    },
    "problem_too_far": {
        "en": "We can only book up to 3 days ahead.",
        "hinglish": "Hum sirf 3 din aage tak book kar sakte hain.",
        "hi": "हम सिर्फ़ 3 दिन आगे तक बुक कर सकते हैं।",
        "ta": "3 நாட்கள் வரை மட்டுமே முன்பதிவு செய்ய முடியும்.",
    },
    "problem_past": {
        "en": "That day has passed.",
        "hinglish": "Woh din nikal chuka hai.",
        "hi": "वह दिन निकल चुका है।",
        "ta": "அந்த நாள் முடிந்துவிட்டது.",
    },
    "problem_slot_over": {
        "en": "That time is over for today.",
        "hinglish": "Aaj ka woh time nikal chuka hai.",
        "hi": "आज का वह समय निकल चुका है।",
        "ta": "இன்று அந்த நேரம் முடிந்துவிட்டது.",
    },
    "confirm_reattempt": {
        "en": "Shall we deliver on {date} in the {slot}? Please reply YES to confirm.",
        "hinglish": "Kya hum {date}, {slot} ko deliver karein? Confirm karne ke liye HAAN likhein.",
        "hi": "क्या हम {date}, {slot} को डिलीवर करें? पक्का करने के लिए हाँ लिखें।",
        "ta": "{date}, {slot} டெலிவரி செய்யலாமா? உறுதி செய்ய ஆம் என்று அனுப்பவும்.",
    },
    "done_reattempt": {
        "en": "Done. Your delivery is booked for {date} in the {slot}. If you need to change it, just message here.",
        "hinglish": "Ho gaya. Aapki delivery {date}, {slot} ke liye book hai. Badalna ho to yahin message karein.",
        "hi": "हो गया। आपकी डिलीवरी {date}, {slot} के लिए बुक है। बदलना हो तो यहीं मैसेज करें।",
        "ta": "முடிந்தது. உங்கள் டெலிவரி {date}, {slot} பதிவு செய்யப்பட்டது. மாற்ற வேண்டுமென்றால் இங்கே செய்தி அனுப்பவும்.",
    },
    # --- Address ---
    "ask_line1": {
        "en": "Please send your house or flat number and the street or area.",
        "hinglish": "Please ghar ya flat number aur gali ya area bhejein.",
        "hi": "कृपया मकान या फ्लैट नंबर और गली या इलाका भेजें।",
        "ta": "வீடு அல்லது பிளாட் எண், தெரு அல்லது பகுதியை அனுப்பவும்.",
    },
    "ask_landmark": {
        "en": "Thank you. Which landmark is near you, such as a shop, school or temple?",
        "hinglish": "Shukriya. Aapke paas kaunsa landmark hai, jaise dukaan, school ya mandir?",
        "hi": "धन्यवाद। आपके पास कौन सा लैंडमार्क है, जैसे दुकान, स्कूल या मंदिर?",
        "ta": "நன்றி. அருகில் எந்த அடையாள இடம் உள்ளது: கடை, பள்ளி அல்லது கோயில்?",
    },
    "ask_pincode": {
        "en": "Please send your 6-digit pincode.",
        "hinglish": "Please apna 6 digit ka pincode bhejein.",
        "hi": "कृपया अपना 6 अंकों का पिनकोड भेजें।",
        "ta": "உங்கள் 6 இலக்க பின்கோடை அனுப்பவும்.",
    },
    "bad_pincode": {
        "en": "The pincode {pincode} is not correct: it must have 6 digits. Please send the right pincode.",
        "hinglish": "Pincode {pincode} sahi nahi hai, usmein 6 digit hone chahiye. Please sahi pincode bhejein.",
        "hi": "पिनकोड {pincode} सही नहीं है, उसमें 6 अंक होने चाहिए। कृपया सही पिनकोड भेजें।",
        "ta": "பின்கோடு {pincode} சரியில்லை, அதில் 6 இலக்கங்கள் இருக்க வேண்டும். சரியான பின்கோடை அனுப்பவும்.",
    },
    "unserved_pincode": {
        "en": "We do not deliver to pincode {pincode}. Please check it, or send another address where we can deliver.",
        "hinglish": "Pincode {pincode} par hum deliver nahi karte. Please check karein, ya koi doosra address bhejein.",
        "hi": "पिनकोड {pincode} पर हम डिलीवर नहीं करते। कृपया जाँच लें, या कोई दूसरा पता भेजें।",
        "ta": "பின்கோடு {pincode} பகுதிக்கு நாங்கள் டெலிவரி செய்வதில்லை. சரிபார்க்கவும், அல்லது வேறு முகவரி அனுப்பவும்.",
    },
    "confirm_address": {
        "en": "Is this address correct? {line1}, landmark: {landmark}, pincode {pincode}. Please reply YES to confirm.",
        "hinglish": "Kya yeh address sahi hai? {line1}, landmark: {landmark}, pincode {pincode}. Confirm karne ke liye HAAN likhein.",
        "hi": "क्या यह पता सही है? {line1}, लैंडमार्क: {landmark}, पिनकोड {pincode}। पक्का करने के लिए हाँ लिखें।",
        "ta": "இந்த முகவரி சரியா? {line1}, அடையாளம்: {landmark}, பின்கோடு {pincode}. உறுதி செய்ய ஆம் என்று அனுப்பவும்.",
    },
    "done_address": {
        "en": "Done. Your address is updated.",
        "hinglish": "Ho gaya. Aapka address update ho gaya hai.",
        "hi": "हो गया। आपका पता अपडेट हो गया है।",
        "ta": "முடிந்தது. உங்கள் முகவரி புதுப்பிக்கப்பட்டது.",
    },
    # --- Online payment ---
    "confirm_prepaid": {
        "en": "Shall we switch this order from cash to online payment? You will get a payment link. Please reply YES to confirm.",
        "hinglish": "Kya hum is order ko cash se online payment mein badal dein? Aapko payment link milega. Confirm karne ke liye HAAN likhein.",
        "hi": "क्या हम इस ऑर्डर को नकद से ऑनलाइन भुगतान में बदल दें? आपको पेमेंट लिंक मिलेगा। पक्का करने के लिए हाँ लिखें।",
        "ta": "இந்த ஆர்டரை ரொக்கத்திலிருந்து ஆன்லைன் கட்டணத்துக்கு மாற்றலாமா? கட்டண இணைப்பு வரும். உறுதி செய்ய ஆம் என்று அனுப்பவும்.",
    },
    "done_prepaid": {
        "en": "Done. Your order is switched to online payment, and Dellivery is sending you the payment link.",
        "hinglish": "Ho gaya. Aapka order online payment par badal gaya hai, Dellivery aapko payment link bhej raha hai.",
        "hi": "हो गया। आपका ऑर्डर ऑनलाइन भुगतान पर बदल गया है, Dellivery आपको पेमेंट लिंक भेज रहा है।",
        "ta": "முடிந்தது. உங்கள் ஆர்டர் ஆன்லைன் கட்டணத்துக்கு மாற்றப்பட்டது, Dellivery கட்டண இணைப்பை அனுப்புகிறது.",
    },
    # --- Return ---
    "confirm_rto": {
        "en": "Understood. Shall we return this order to the seller? It will not be delivered. Please reply YES to confirm.",
        "hinglish": "Samajh gaye. Kya hum yeh order seller ko wapas bhej dein? Phir yeh deliver nahi hoga. Confirm karne ke liye HAAN likhein.",
        "hi": "समझ गए। क्या हम यह ऑर्डर विक्रेता को वापस भेज दें? फिर यह डिलीवर नहीं होगा। पक्का करने के लिए हाँ लिखें।",
        "ta": "புரிந்தது. இந்த ஆர்டரை விற்பனையாளருக்குத் திருப்பி அனுப்பலாமா? பிறகு டெலிவரி செய்யப்படாது. உறுதி செய்ய ஆம் என்று அனுப்பவும்.",
    },
    "done_rto": {
        "en": "Done. This order is being returned to the seller. You do not need to do anything.",
        "hinglish": "Ho gaya. Yeh order seller ko wapas bheja ja raha hai. Aapko kuch nahi karna hai.",
        "hi": "हो गया। यह ऑर्डर विक्रेता को वापस भेजा जा रहा है। आपको कुछ नहीं करना है।",
        "ta": "முடிந்தது. இந்த ஆர்டர் விற்பனையாளருக்குத் திருப்பி அனுப்பப்படுகிறது. நீங்கள் எதுவும் செய்ய வேண்டாம்.",
    },
    # --- Everything else ---
    "no_promise": {
        "en": "Sorry, we cannot offer or promise any change in price or money. We can deliver your order again on a day you choose, or return it to the seller. Which would you like?",
        "hinglish": "Maaf kijiye, price ya paise mein hum koi badlaav ka vaada nahi kar sakte. Hum order aapke bataye din dobara la sakte hain, ya seller ko wapas bhej sakte hain. Aap kya chahenge?",
        "hi": "माफ़ कीजिए, कीमत या पैसों में हम किसी बदलाव का वादा नहीं कर सकते। हम ऑर्डर आपके बताए दिन दोबारा ला सकते हैं, या विक्रेता को वापस भेज सकते हैं। आप क्या चाहेंगे?",
        "ta": "மன்னிக்கவும், விலை அல்லது பணத்தில் எந்த மாற்றமும் எங்களால் உறுதியளிக்க முடியாது. நீங்கள் சொல்லும் நாளில் மீண்டும் டெலிவரி செய்யலாம், அல்லது விற்பனையாளருக்குத் திருப்பி அனுப்பலாம். எது வேண்டும்?",
    },
    "polite_close": {
        "en": "We are sorry for the trouble. We will not press you further. If you need help with this order, please write to our team at {contact}.",
        "hinglish": "Pareshani ke liye maaf kijiye. Hum aapko aur tang nahi karenge. Is order mein madad chahiye to hamari team ko {contact} par likhein.",
        "hi": "परेशानी के लिए माफ़ कीजिए। हम आपको और तंग नहीं करेंगे। इस ऑर्डर में मदद चाहिए तो हमारी टीम को {contact} पर लिखें।",
        "ta": "சிரமத்துக்கு மன்னிக்கவும். உங்களை மேலும் தொந்தரவு செய்ய மாட்டோம். இந்த ஆர்டரில் உதவி தேவைப்பட்டால் எங்கள் குழுவுக்கு {contact} இல் எழுதவும்.",
    },
    "redirect": {
        "en": "I can only help with the delivery of your {brand} order. Which day and time should we deliver it: morning, afternoon or evening?",
        "hinglish": "Main sirf aapke {brand} order ki delivery mein madad kar sakta hoon. Kis din aur kab deliver karein: subah, dopahar ya shaam?",
        "hi": "मैं सिर्फ़ आपके {brand} ऑर्डर की डिलीवरी में मदद कर सकता हूँ। किस दिन और कब डिलीवर करें: सुबह, दोपहर या शाम?",
        "ta": "உங்கள் {brand} ஆர்டரின் டெலிவரிக்கு மட்டுமே என்னால் உதவ முடியும். எந்த நாள், எப்போது டெலிவரி செய்யலாம்: காலை, மதியம் அல்லது மாலை?",
    },
    "options": {
        "en": "How can we help with your {brand} order? You can tell us a new delivery day and time, a corrected address, that you want to pay online, or that you want it returned.",
        "hinglish": "Aapke {brand} order mein kya madad karein? Aap delivery ka naya din aur time, sahi address, online payment, ya order wapas karna bata sakte hain.",
        "hi": "आपके {brand} ऑर्डर में क्या मदद करें? आप डिलीवरी का नया दिन और समय, सही पता, ऑनलाइन भुगतान, या ऑर्डर वापस करना बता सकते हैं।",
        "ta": "உங்கள் {brand} ஆர்டரில் எப்படி உதவலாம்? புதிய டெலிவரி நாள் மற்றும் நேரம், சரியான முகவரி, ஆன்லைன் கட்டணம், அல்லது ஆர்டரைத் திருப்பி அனுப்புவது பற்றிச் சொல்லலாம்.",
    },
    "opted_out": {
        "en": "You will not get any more messages from us about this order. Thank you.",
        "hinglish": "Is order ke baare mein ab aapko hamara koi message nahi aayega. Dhanyavaad.",
        "hi": "इस ऑर्डर के बारे में अब आपको हमारा कोई मैसेज नहीं आएगा। धन्यवाद।",
        "ta": "இந்த ஆர்டர் பற்றி இனி எங்களிடமிருந்து செய்திகள் வராது. நன்றி.",
    },
    "handed": {
        "en": "Our team will look at your order and message you here.",
        "hinglish": "Hamari team aapka order dekhegi aur yahin message karegi.",
        "hi": "हमारी टीम आपका ऑर्डर देखेगी और यहीं मैसेज करेगी।",
        "ta": "எங்கள் குழு உங்கள் ஆர்டரைப் பார்த்து இங்கேயே செய்தி அனுப்பும்.",
    },
    "delayed": {
        "en": "We have noted your request. The courier system is slow right now, so it is not booked yet. We will confirm here once it is.",
        "hinglish": "Aapki request note kar li hai. Courier system abhi slow hai, isliye abhi book nahi hua. Hote hi yahin confirm karenge.",
        "hi": "आपका अनुरोध नोट कर लिया है। कूरियर सिस्टम अभी धीमा है, इसलिए अभी बुक नहीं हुआ। होते ही यहीं पक्का करेंगे।",
        "ta": "உங்கள் கோரிக்கையைக் குறித்துக்கொண்டோம். கூரியர் அமைப்பு இப்போது மெதுவாக உள்ளது, இன்னும் பதிவாகவில்லை. பதிவானதும் இங்கே உறுதி செய்வோம்.",
    },
    "all_set": {
        "en": "You are all set. If anything changes, just message here.",
        "hinglish": "Sab ho gaya hai. Kuch badalna ho to yahin message karein.",
        "hi": "सब हो गया है। कुछ बदलना हो तो यहीं मैसेज करें।",
        "ta": "எல்லாம் முடிந்தது. ஏதாவது மாற்ற வேண்டுமென்றால் இங்கே செய்தி அனுப்பவும்.",
    },
}
WARM_LINE = {  # added to openings and "done" messages when a brand chooses the warm tone
    "en": " Thank you for shopping with {brand}!",
    "hinglish": " {brand} se shopping karne ke liye shukriya!",
    "hi": " {brand} से खरीदारी करने के लिए धन्यवाद!",
    "ta": " {brand} இல் வாங்கியதற்கு நன்றி!",
}
LANGUAGE_HINT = "தமிழிலும் பதிலளிக்கலாம்."  # "You can also reply in Tamil"


def show_date(day, language):
    return f"{DAY_NAMES[language][day.weekday()]} {day.day} {MONTHS[language][day.month - 1]}"


def say(name, language, tone="plain", **values):
    text = TEXTS[name][language or "en"]
    if tone == "warm" and name.startswith(("open_", "done_")):
        text += WARM_LINE[language or "en"]
    return text.format(contact=OPS_CONTACT, **values)


def opening(reason_code, language, brand, rules):
    """The first message. If we don't know the language we use two, and never guess from the name."""
    name = f"open_{reason_code}"
    if reason_code == "COD_NOT_READY" and "prepaid" not in rules["actions"]:
        name = "open_COD_NOT_READY_cash_only"
    if name not in TEXTS:
        name = "open_CUSTOMER_NOT_REACHABLE"
    if language in TEXTS[name]:
        return say(name, language, rules["tone"], brand=brand)
    both = [one for one in ("en", "hi") if one in rules["languages"]] or rules["languages"][:1]
    parts = [say(name, one, rules["tone"], brand=brand) for one in both]
    return "\n\n".join(parts + ([LANGUAGE_HINT] if "ta" in rules["languages"] else []))
