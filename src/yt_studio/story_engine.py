"""Original Hindi/Hinglish survival & horror story generator + 21-formula hook & title scorer."""
import json
import os
import random
import re
import sys
from pathlib import Path
from typing import Any

from .config import ROOT_DIR, load_config, load_voice_profile
from . import editorial
from .sequels import MIN_VIEWS
from .shot_direction import prepare_shots

YT_TOOLS_DIR = ROOT_DIR / "src" / "yt_tools"
if str(YT_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(YT_TOOLS_DIR))

# pyrefly: ignore[missing-import]
from hookscore import count_hinglish_cues, score_hooks_list  # noqa: E402
# pyrefly: ignore[missing-import]
from title import check as check_title  # noqa: E402


# Original curated story blueprints (100% original scenarios inspired by RefrenceReels pacing & tone)
ORIGINAL_STORIES: list[dict[str, Any]] = [
    {
        "id": "hospital-ward-minus-two",
        "series_id": "hospital-ward-minus-two",
        "part": 1,
        "genre": "zombie_survival",
        "format": "short",
        "topic": "Hospital Basement Quarantine — Ward -2 Trap",
        "open_mysteries": [
            "Who unlocked Ward -2 from the inside?",
            "Why is Dr. Verma alive holding the protagonist's own ID badge inside the lift?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, terrified 2d cartoon boy with round pale face olive hoodie orange knit beanie left side illuminated by flashlight beam, creepy red-eyed shadow monster reaching through cracked door right side, thick black ink outlines, flat muted cel shading, empty dark lower center, no text",
        "hooks": [
            "Tumhare hospital floor par 02:14 baje lights band ho gayi — lekin bahar 300 infected kyun khade hain?",
            "Ward -2 mein 40 second bache hain. Lift mein tumhara badge kisne lagaya?",
            "Aaj hospital mein sirf tum akeli shift par ho, aur lift bina button dabaye neeche ja rahi hai.",
            "Hospital ka guard marne se pehle tumhare haath mein ek note de gaya: saans rok lena agar light laal ho.",
            "Yeh kahani ek aise hospital ki hai jahan raat ko koi zinda bahar nahi aaya.",
        ],
        "titles": [
            ("Ward -2 Ka Lock Khula: 40 Seconds to Survive", "MAT KHOLNA"),
            ("300 Infected Bahar Hain — Nightmare Begins", "YEH KAUN THA?!"),
            ("Raat 2:14 Baje Hospital Ki Lift B2 Kyun Gayi?", "YEH KAISE"),
            ("Hospital Night Shift Rule #1 Tod Diya — 02:14 AM", "LOCK TOOTA"),
            ("Floor 3 Quarantine Active: Tum Akela Nahi Hai", "TRAP HAI YEH"),
        ],
        "beats": [
            {
                "scene": "aisle_shelves",
                "prompt": "wide shot, 2d cartoon boy with round face olive hoodie orange beanie shining flashlight down dark hospital pharmacy shelves",
                "vo": "रात के दो चौदह बजे, hospital की सारी lights अचानक बंद।",
                "subtitle": "02:14 AM — Saari lights band!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "02:14"},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "wide_exterior_crowd",
                "prompt": "view through hospital glass doors, terrified 2d cartoon boy watching hundreds of zombie silhouettes running across dark parking lot",
                "vo": "बाहर parking में तीन सौ infected दौड़ रहे हैं।",
                "subtitle": "Bahar 300 infected daud rahe hain!",
                "tone": "panic",
                "camera": "zoom_out",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "shocked", "flashlight": False},
                "threat": {"kind": "horde_door"},
                "pause_after": 0.10,
            },
            {
                "scene": "hospital_corridor",
                "prompt": "older cartoon security guard in dark blue uniform sprinting inside corridor shouting and pointing toward steel shutter",
                "vo": "सन्नाटा चीरता guard चिल्लाता है — shutter गिराओ! जल्दी!",
                "subtitle": "Guard: Shutter girao! Jaldi!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.08,
            },
            {
                "scene": "shutter_breach_hand",
                "prompt": "cartoon security guard pulling heavy metal chain slamming down rusted hospital shutter door with sparks",
                "vo": "धड़ाम! लोहे का भारी shutter नीचे गिरता है।",
                "subtitle": "DHADAAM! Shutter neeche gira!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "shutter_breach_hand",
                "prompt": "2d horror comic, huge dark zombie shadow smashing violently against dented metal shutter door, comic impact shockwaves",
                "vo": "उसी पल, बाहर से ज़ोर की टक्कर!",
                "subtitle": "Zor ki takkar!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.12,
            },
            {
                "scene": "phone_pov",
                "vo": "तभी तुम्हारा phone vibrate होता है।",
                "subtitle": "Phone vibrate hua!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Security Desk", "phone_msgs": ["Ward -2 ka lock toot gaya hai.", "Koi awaz mat karna. Woh sunte hain."]},
                "protagonist": {"pose": "phone", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "phone_pov",
                "vo": "Security desk का message, Ward minus-two का lock टूट चुका है। कोई आवाज़ मत करना।",
                "subtitle": "ALERT: Ward -2 lock toot gaya!",
                "tone": "whisper",
                "camera": "pulse",
                "sfx": "tick",
                "hud": {"phone_from": "Security Desk", "phone_msgs": ["Ward -2 ka lock toot gaya hai.", "Koi awaz mat karna. Woh sunte hain."]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "whisper_two_shot",
                "prompt": "close two shot, 2d cartoon security guard whispering urgently into ear of scared boy with orange beanie in dark hospital counter",
                "vo": "Guard काँपती आवाज़ में फुसफुसाया, ये आँख से नहीं, आवाज़ से शिकार करते हैं।",
                "subtitle": "Guard: Ye aawaz se shikar karte hain!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {},
                "protagonist": {"pose": "hiding", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.16,
            },
            {
                "scene": "whisper_two_shot",
                "prompt": "2d cartoon boy with orange beanie pressing finger to lips shushing in dark flickering pharmacy aisle",
                "vo": "रूल नंबर एक, पहला दुश्मन तुम्हारा panic होता है। साँस भी धीमी रखो।",
                "subtitle": "RULE #1: Saans dheemi rakho!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"rule": "RULE #1: Aawaz mat karo"},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "shutter_peek_low",
                "prompt": "crouching 2d cartoon boy in olive hoodie peeking through narrow bottom gap under rusted steel shutter",
                "vo": "तुमने shutter की झिरी से बाहर झाँका।",
                "subtitle": "Tumne jhirri se bahar jhaanka...",
                "tone": "dread",
                "camera": "pan_left",
                "sfx": "riser",
                "hud": {"clock": "02:15"},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "shutter_peek_low",
                "prompt": "scary 2d cartoon thin dark zombie standing under dark streetlight with bent neck and empty glowing white eyes",
                "vo": "एक आदमी खड़ा था, गर्दन टेढ़ी, आँखें बिल्कुल खाली।",
                "subtitle": "Gardan tedhi, aankhein khaali!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.14,
            },
            {
                "scene": "clipboard_note",
                "vo": "दीवार के log board पर लिखा था, Floor Survivors — सिर्फ़ एक।",
                "subtitle": "Floor Survivors: 1",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"note_title": "FLOOR 3 LOG", "note_lines": ["QUARANTINE ACTIVE", "SURVIVORS: 1"]},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "phone_drop_impact",
                "prompt": "2d cartoon security guard shocked as glowing smartphone slips out of uniform pocket falling toward dark floor tiles",
                "vo": "और तभी guard की जेब से phone छिटककर तेज़ ringtone के साथ नीचे गिर पड़ा!",
                "subtitle": "Phone pocket se gira — RING!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "phone_drop_impact",
                "prompt": "2d horror comic closeup, glowing cracked phone lying face up on dark floor surrounded by wide-eyed boy and guard in shadow",
                "vo": "एक सेकंड का सन्नाटा...",
                "subtitle": "Ek second ka sannata...",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.65,
            },
            {
                "scene": "shutter_breach_hand",
                "prompt": "horror 2d comic closeup, rusted steel shutter corner bending up with grey zombie fingers sliding underneath gap on floor",
                "vo": "तभी लोहे का कोना मुड़ा, और एक दस्ताने वाला हाथ अंदर सरक आया।",
                "subtitle": "Shutter muda... sada haath andar!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "02:16"},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.12,
            },
            {
                "scene": "elevator_doors",
                "prompt": "dark hospital corridor view, glowing red elevator floor display turning to B2 as metal lift doors rumble",
                "vo": "तुम साँस रोककर पीछे भागे, तभी B2 से lift अपने आप ऊपर आने लगती है।",
                "subtitle": "Lift apne aap B2 -> 03 aa rahi hai!",
                "tone": "panic",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "looking_back", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "pillar_ambush",
                "prompt": "2d cartoon boy with orange beanie hiding pressed against pillar while tall black shadow entity leans behind shoulder",
                "vo": "तुम pillar के पीछे छुपे, लेकिन तुम्हारे ठीक पीछे... किसी ने अभी-अभी साँस ली।",
                "subtitle": "Theek peeche kisi ne saans li...",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"rule": "RULE #2: Peeche mat mudna"},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.24,
            },
            {
                "scene": "clipboard_note",
                "vo": "Log board पर नंबर बदल चुका था, Survivors — एक से सीधे दो।",
                "subtitle": "SURVIVORS: 1 -> 2 !",
                "tone": "dread",
                "camera": "shake",
                "sfx": "sting",
                "hud": {"note_title": "FLOOR 3 LOG", "note_lines": ["QUARANTINE ACTIVE", "SURVIVORS: 2"]},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "phone_pov",
                "vo": "Phone पर आखिरी message, मैं अंदर आ गया हूँ, storage दरवाज़ा खोलो।",
                "subtitle": "Security: Darwaza kholo, main andar hoon!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Security Desk", "phone_msgs": ["Main andar aa gaya hoon.", "Storage room kholo. Jaldi."]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "2d comic extreme closeup terrified round-face boy orange beanie sweating in crimson light staring at reflection",
                "vo": "लेकिन glass की परछाई में उसके हाथ में torch नहीं, तुम्हारा खोया हुआ बैज है।",
                "subtitle": "Haath mein torch nahi — mera badge hai!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "sting",
                "hud": {"clock": "02:17"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "horror comic climax, red lit elevator doors sliding open revealing sinister white-haired doctor in stained lab coat holding ID card",
                "vo": "सामने lift खुली, वहाँ वह डॉक्टर खड़ा था जिसे तुमने सुबह बेसमेंट में बंद किया था।",
                "subtitle": "Basement wala doctor bahar khada hai?!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {"clock": "02:18"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.14,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "dramatic horror closeup, silent doctor silhouette bathed in crimson alarm glow holding glowing scratched hospital ID badge toward camera",
                "vo": "और उसके हाथ में तुम्हारा ID badge है! पीछे मुड़कर देखते हो, तुम्हारी जेब खाली है।",
                "subtitle": "TUMHARA ID badge?!",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"cliffhanger": "B3 SECRET"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "hospital-ward-minus-two-part-2",
        "series_id": "hospital-ward-minus-two",
        "part": 2,
        "genre": "zombie_survival",
        "format": "short",
        "topic": "Hospital Basement Quarantine — Part 2: Cleanroom B3 Secret",
        "open_mysteries": [
            "Why are there four empty stasis pods and a fifth pod labeled with the protagonist's photo?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, shocked 2d cartoon boy with round pale face olive hoodie orange knit beanie left corner staring at glowing green glass containment pods in dark crimson underground lab right side, spooky monster reflection on glass, thick black ink outlines, flat cel shading, crisp empty bottom center, no text",
        "hooks": [
            "Lift khuli — aur doctor ke haath mein TUMHARA ID badge kyun tha?",
            "Tumhare paas sirf 18% oxygen bacha hai, aur B3 lab mein ek jhoot tumhari jaan le sakta hai — kyun?",
            "Hospital guard ne tumhe kabhi bachaya hi nahi — raat 02:19 par radio par asli raaz khula!",
            "Agar tumne B3 cleanroom ka gate khol diya toh 12 second mein poora floor khatam ho jayega.",
            "Pod number 5 par tumhara naam likha tha — matlab pichhle 4 infected kaun the?",
        ],
        "titles": [
            ("Ward -2 Ka Raaz: Lift Wale Doctor Ka Sach | Part 2", "TUMHARA NAAM?!"),
            ("18% Oxygen Bacha Hai — B3 Lab Trap | S1E2", "POD #5 KHULA"),
            ("Basement Se Doctor Bahar Kaise Aaya? | Part 2 Horror", "FAKE SHIFT"),
            ("Hospital Night Shift Sabse Bada Jhoot | E2", "TEST SUBJECT"),
            ("Ward -2 Part 2: B3 Bunker Ka Akhri Lock Toot Gaya", "MAT DEKHNA"),
        ],
        "beats": [
            {
                "scene": "elevator_doors",
                "prompt": "dramatic horror closeup, silent white-coat doctor silhouette under red siren glow dropping scratched hospital ID badge on dark elevator floor",
                "vo": "पिछली बार डॉक्टर के हाथ में तुम्हारा बैज था।",
                "subtitle": "PART 1 RECAP: Lift se gira tumhara ID badge!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "sting",
                "hud": {"clock": "02:18", "alert": "PART 1 CONTINUATION"},
                "protagonist": {"pose": "looking_back", "expr": "terrified", "flashlight": True},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.12,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "extreme closeup 2d cartoon boy with orange beanie olive hoodie sweating terrified eyes wide under flashing crimson alarm",
                "vo": "उसी पल पूरे कॉरिडोर में लाल emergency siren गूँज उठा!",
                "subtitle": "Emergency siren goonj utha!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.08,
            },
            {
                "scene": "hospital_corridor",
                "prompt": "creepy zombie doctor slowly raising trembling bloody finger pointing down toward dark basement stairs labeled B3",
                "vo": "डॉक्टर हिलता नहीं — बस एक काँपती उँगली नीचे B3 Cleanroom की तरफ़ इशारा करती है!",
                "subtitle": "Doctor ka ishaara: B3 Cleanroom...",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {"clock": "02:19", "rule": "OXYGEN: 18% DROPPING"},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.08,
            },
            {
                "scene": "shutter_breach_hand",
                "prompt": "2d cartoon boy with orange beanie ducking under heavy iron shutter as two pale clawed zombie hands grab his olive backpack",
                "vo": "तुम भारी लोहे का shutter पार कर ही रहे थे — तभी दो सड़े हुए हाथ तुम्हारे backpack को पीछे खींच लेते हैं!",
                "subtitle": "Haath ne backpack pakad liya!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"alert": "BREACH DETECTED"},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.10,
            },
            {
                "scene": "hospital_corridor",
                "prompt": "action shot 2d cartoon boy with orange beanie unclipping backpack straps running blindly down dark emergency stairwell with flashlight beam",
                "vo": "तुम एक झटके में backpack छोड़कर नीचे B3 सीढ़ियों पर कूद जाते हो!",
                "subtitle": "Backpack chhodkar B3 mein koode!",
                "tone": "shout",
                "camera": "pan_left",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.08,
            },
            {
                "scene": "phone_pov",
                "vo": "तभी तुम्हारे radio पर कंट्रोल रूम से टूटती आवाज़ गूँजती है: सॉरी बेटा...",
                "subtitle": "Radio: Sorry beta...",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Control Room B3", "phone_msgs": ["Night shift fake thi.", "Ward -2 test subject ke liye khola gaya."]},
                "protagonist": {"pose": "phone", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.08,
            },
            {
                "scene": "phone_pov",
                "vo": "तुम्हारी night shift कभी duty नहीं थी — Ward minus-two सिर्फ़ तुम्हारे लिए खोला गया था!",
                "subtitle": "Ward -2 sirf TUMHARE liye khola gaya!",
                "tone": "normal",
                "camera": "pulse",
                "sfx": "tick",
                "hud": {"phone_from": "Control Room B3", "phone_msgs": ["Night shift fake thi.", "Ward -2 test subject ke liye khola gaya."]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "bunker_room",
                "prompt": "2d cartoon boy with orange beanie olive hoodie aiming flashlight at five tall glowing green glass stasis capsules inside dark dusty underground cleanroom",
                "vo": "तुम B3 bunker के भारी काँच से धूल साफ करते हो। अंदर पाँच बड़े glass capsules हैं!",
                "subtitle": "B3 Bunker mein 5 glass capsules!",
                "tone": "whisper",
                "camera": "pan_right",
                "sfx": "tick",
                "hud": {"clock": "02:20"},
                "protagonist": {"pose": "standing", "expr": "shocked", "flashlight": True},
                "threat": None,
                "pause_after": 0.08,
            },
            {
                "scene": "bunker_room",
                "prompt": "closeup dark laboratory row of four shattered empty glass containment pods with broken tubes and warning labels in moody green light",
                "vo": "उनमें से चार capsules अंदर से पूरी तरह चकनाचूर हो चुके हैं!",
                "subtitle": "4 capsules andar se toote hue!",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "clipboard_note",
                "vo": "तुम पांचवें capsule पर चिपकी पर्ची पढ़ते हो। चार पुराने night-shift interns के नाम लाल निशान से कटे हैं...",
                "subtitle": "4 purane interns ke naam kate hain...",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {"note_title": "B3 SUBJECT LOG", "note_lines": ["#1-#4: COMPROMISED", "#5: NIGHT INTERN (YOU)"]},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.08,
            },
            {
                "scene": "clipboard_note",
                "vo": "और पांचवें खाली capsule पर साफ तुम्हारा अपना नाम लिखा है!",
                "subtitle": "Subject #5: TUMHARA NAAM!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "sting",
                "hud": {"note_title": "B3 SUBJECT LOG", "note_lines": ["#1-#4: COMPROMISED", "#5: NIGHT INTERN (YOU)"]},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "horrified closeup 2d cartoon boy with orange beanie olive hoodie pale sweating turning slowly as four shadowy zombie interns loom behind glass",
                "vo": "मतलब बाहर घूम रहे चारों zombies भी पहले तुम्हारी तरह रात की shift करने आए थे!",
                "subtitle": "Woh 4 zombies... pichhle interns the!",
                "tone": "whisper",
                "camera": "shake",
                "sfx": "heartbeat",
                "hud": {"clock": "02:21"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.12,
            },
            {
                "scene": "bunker_room",
                "prompt": "2d cartoon boy with orange beanie spinning around panicked as steel bunker emergency blast hatch slams shut with red countdown display",
                "vo": "और तभी पीछे का emergency hatch अपने आप बंद! स्पीकर पर तीन... दो... एक की गिनती शुरू!",
                "subtitle": "Blast hatch lock! 3... 2... 1...",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "02:21", "alert": "B3 LOCKDOWN ACTIVE"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "dramatic horror finale 2d comic boy trapped facing red alarm hatch glass as shadowy hand slams from dark side, crimson bunker light",
                "vo": "काँच पर दस्तक हुई। पाँचवें पॉड से तुम ख़ुद बाहर देख रहे थे।",
                "subtitle": "Paanchve pod mein tum!",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"clock": "02:21", "cliffhanger": "FINAL ESCAPE"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.45,
            },
        ],
    },
    {
        "id": "highway-fog-bunker-long",
        "genre": "wilderness_survival",
        "format": "long",
        "topic": "Highway Zero Visibility & Underground Bunker — 3-Chapter Survival Thriller",
        "hooks": [
            "Tumhari car 11:45 PM par band ho gayi, -4 degree thand hai — lekin peeche 1 headlight kyun ruki hai?",
            "Car band hote hi peeche ki headlight bhi ruk gayi. Tumhare paas sirf 10 second hain.",
            "Tumne sirf shortcut lene ke liye purana highway chuna tha, ab dashboard par temperature minus-4 dikha raha hai.",
            "GPS kehta hai aage rasta band hai, lekin peeche jo headlights aa rahi hain woh 20 minute se ek hi jagah ruki hain.",
            "Aaj main tumhe ek aisi raat ki kahani sunane wala hoon jahan har galti aakhri thi.",
        ],
        "titles": [
            ("11:45 PM Highway Band: 3 Rules Jo Jaan Bacha Sakte Hain", "0 KM FUEL"),
            ("Purane Highway Par Car Band Ho Gayi — Aakhri Raat?", "RULE #1"),
            ("Zero Visibility Fog Survival: Bunker Ke Andar Kaun Tha?", "MAT KHOLNA"),
            ("Minus 4 Degree Highway Trap | Full 2D Horror Story", "SURVIVAL GUIDE"),
            ("Dashboard Par -4°C Aur Peeche Sirf Ek Headlight", "ENGINE BAND"),
        ],
        "chapters": [
            {"title": "11:45 PM — Engine Band", "beat_start": 0},
            {"title": "Rule #1, #2, #3 — Survival Checklist", "beat_start": 5},
            {"title": "Bunker Door & The Final Knock", "beat_start": 10},
        ],
        "beats": [
            {
                "scene": "mountain_road",
                "vo": "Raat ke gyarah bajkar paintalis minute. Tumhare dashboard par fuel warning laal jal rahi hai, aur agla shehar nabbe kilometer door hai.",
                "subtitle": "11:45 PM — Fuel: Empty. Next town: 90 km.",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "23:45", "alert": "FUEL: 04 KM"},
                "protagonist": {"pose": "standing", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "mountain_road",
                "vo": "Kohra itna ghana hai ki saamne ki sadak sirf paanch meter tak dikhti hai. Subah yahi shortcut aasaan lag raha tha.",
                "subtitle": "Saamne sirf 5 meter tak dikhta hai.",
                "camera": "pan_left",
                "sfx": "breath",
                "hud": {"clock": "23:47"},
                "protagonist": {"pose": "walking", "expr": "calm", "flashlight": True},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "phone_pov",
                "vo": "Tum phone nikaalte ho. Network zero. Map wahin freeze ho chuka hai jahan tumne main highway chhoda tha.",
                "subtitle": "No Network — Map Freeze.",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "SYSTEM ALERT", "phone_msgs": ["NO SERVICE", "Offline GPS unavailable in this valley."]},
                "protagonist": {"pose": "phone", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "mountain_road",
                "vo": "Tabhi mod ke paas tumhe rukna padta hai. Pahad se badi chattanein sadak par giri hain. Aage jaane ka rasta poori tarah band hai.",
                "subtitle": "Landslide — Rasta poori tarah band.",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "23:50", "alert": "ROAD BLOCKED"},
                "protagonist": {"pose": "standing", "expr": "shocked", "flashlight": True},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "mountain_road",
                "vo": "Bahar taapman minus chaar degree par gir raha hai. Aur peeche kohre mein ek ajeeb si aawaz goonjti hai — jaise koi metal ghasit raha ho.",
                "subtitle": "Temp: -4°C — Kohre mein metal ki aawaz.",
                "camera": "zoom_out",
                "sfx": "riser",
                "hud": {"clock": "23:52"},
                "protagonist": {"pose": "looking_back", "expr": "terrified", "flashlight": True},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.4,
            },
            {
                "scene": "bunker_room",
                "vo": "Yaad rakho, aisi raat mein ghabrahat mein tum galat raasta chun sakte ho. Rule number ek: sadak ke beech mein khade mat raho.",
                "subtitle": "RULE #1: Sadak ke beech mat ruko.",
                "camera": "pan_right",
                "sfx": "heartbeat",
                "hud": {"rule": "RULE #1: Hawa se bacho"},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "bunker_room",
                "vo": "Rule number do: jab tak roshni zaroori na ho, apni flashlight band rakho. Andhere mein roshni sabse door se dikhti hai.",
                "subtitle": "RULE #2: Zaroorat bina roshni band rakho.",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"rule": "RULE #2: Flashlight off"},
                "protagonist": {"pose": "hiding", "expr": "sweat", "flashlight": False},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "bunker_room",
                "vo": "Rule number teen: hawa aur barf se bachne ke liye pakki chhat dhoondo. Pahad ke neeche tumhe ek purana Forest Bunker dikhta hai.",
                "subtitle": "RULE #3: Forest Bunker mein shelter lo.",
                "camera": "pan_left",
                "sfx": "slam",
                "hud": {"rule": "RULE #3: Shelter dhoondo"},
                "protagonist": {"pose": "standing", "expr": "calm", "flashlight": True},
                "threat": None,
                "pause_after": 0.4,
            },
            {
                "scene": "clipboard_note",
                "vo": "Bunker ke andar diwar par ek loha ka plate laga hai. Us par likha hai: Night Shelter — Capacity 1. Bahar se lock mat karna.",
                "subtitle": "Capacity: 1 — Bahar se lock mat karna.",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {"note_title": "FOREST POST 09", "note_lines": ["SHELTER CAPACITY: 1", "DO NOT ANSWER KNOCKS"]},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.4,
            },
            {
                "scene": "bunker_room",
                "vo": "Tum loha ka darwaza band karte ho. Pehli baar poori ghati mein sannata chha jaata hai. Itna gehra ki tum apni saans sun sakte ho.",
                "subtitle": "Poori ghati mein gehra sannata...",
                "camera": "zoom_out",
                "sfx": "breath",
                "hud": {"clock": "00:05"},
                "protagonist": {"pose": "crouch", "expr": "calm", "flashlight": False},
                "threat": None,
                "pause_after": 0.4,
            },
            {
                "scene": "bunker_room",
                "vo": "Tabhi bunker ki chhoti khidki ke bahar kohre mein ek torch ki roshni dikhti hai. Koi dheere dheere sadak par chal kar aa raha hai.",
                "subtitle": "Kohre mein ek torch aage badh rahi hai...",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {"clock": "00:12"},
                "protagonist": {"pose": "looking_back", "expr": "terrified", "flashlight": False},
                "threat": {"kind": "torch_far"},
                "pause_after": 0.35,
            },
            {
                "scene": "bunker_room",
                "vo": "Woh aadmi darwaze ke theek bahar rukta hai. Teen baar dheere se khatkhatata hai. Aur kehta hai: Bhai, meri gaadi mein petrol khatam ho gaya hai.",
                "subtitle": "Bahar se awaz: Darwaza kholo bhai...",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "00:14", "alert": "KNOCK x3"},
                "protagonist": {"pose": "hiding", "expr": "terrified", "flashlight": False},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.4,
            },
            {
                "scene": "bunker_room",
                "vo": "Lekin jab tum khidki ki darar se dekhte ho, toh bahar koi gaadi nahi hai. Aur uske pairon ke neeche barf par koi nishaan nahi bane hain.",
                "subtitle": "Barf par uske pairon ke nishaan nahi hain!",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {"clock": "00:15"},
                "protagonist": {"pose": "crouch", "expr": "terrified", "flashlight": False},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.45,
            },
            {
                "scene": "option_choice",
                "vo": "Tum bunker ke andar akeli saans roke baithe ho. Sawaal yeh hai: kya woh bahar hai, ya pehle se andar?",
                "subtitle": "Kya woh bahar hai, ya pehle se andar?",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"option_a": "ANDAR LOCK RAHO", "option_b": "KHIDKI CHECK KARO"},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.5,
            },
        ],
    },
    {
        "id": "last-metro-1152",
        "genre": "night_commute_horror",
        "format": "short",
        "topic": "Last Metro 11:52 PM — Empty Coach Anomaly",
        "hooks": [
            "Tum 11:52 PM ki aakhri metro mein ho, par display par 'UNKNOWN' kyun likha hai — galat train?",
            "Tumhari metro 12 minute se ek surang mein hai, aur aakhri stop par zinda utarna namumkin kyun lag raha hai?",
            "Aakhri metro ke coach number 4 mein sirf ek rule likha hai: saamne baithe aadmi ki aankhon mein mat dekhna.",
            "Agar 11:52 ki metro tumhara station skip kar de, toh agla stop shahar mein nahi hota.",
            "Metro driver ne announcement kiya: sabhi passengers apni aankhein band kar lein.",
        ],
        "titles": [
            ("11:52 PM Last Metro Ne Station Skip Kar Diya", "NEXT: UNKNOWN"),
            ("Metro Coach 4 Ka Rule Mat Todna | 2D Horror", "DO NOT LOOK"),
            ("12 Minute Se Surang Khatam Kyun Nahi Hui?", "TRAP TRAIN"),
            ("Aakhri Metro Mein Akela Passenger? | Horror Story", "COACH #4"),
            ("Driver Ka Aakhri Announcement Sabko Dara Gaya", "EYES CLOSED"),
        ],
        "beats": [
            {
                "scene": "metro_train",
                "vo": "Raat ke gyarah bajkar baawan minute. Tum bhaag kar aakhri metro pakad lete ho.",
                "subtitle": "11:52 PM — Last Metro.",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "23:52", "alert": "DOORS CLOSING"},
                "protagonist": {"pose": "standing", "expr": "calm"},
                "threat": None,
                "pause_after": 0.35,
            },
            {
                "scene": "metro_train",
                "vo": "Coach mein tumhare alawa sirf ek passenger kone mein baitha hai. Sar jhuka hua, haath bilkul sthir.",
                "subtitle": "Coach mein sirf ek aur passenger hai.",
                "camera": "pan_right",
                "sfx": "breath",
                "hud": {"clock": "23:54"},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.35,
            },
            {
                "scene": "metro_train",
                "vo": "Tabhi tumhara station bahar se nikal jaata hai. Metro ruki hi nahi. Speed aur tez hoti ja rahi hai.",
                "subtitle": "Station skip! Speed badh rahi hai.",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "23:58", "alert": "NEXT: ???"},
                "protagonist": {"pose": "looking_back", "expr": "shocked"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.35,
            },
            {
                "scene": "phone_pov",
                "vo": "Tum emergency intercom ke paas jaate ho. Phone par station friend ka message aata hai: Aaj 11:52 ki last metro cancel thi. Tum kis train mein ho?",
                "subtitle": "Friend: Aaj 11:52 ki train cancel thi!",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Aarav", "phone_msgs": ["Bhai kahan pahuncha?", "11:52 ki last metro aaj maintenance ke liye cancel thi!"]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.4,
            },
            {
                "scene": "metro_train",
                "vo": "Coach ki lights teen baar flicker hoti hain. Jab roshni wapas aati hai, kone wala passenger ab tumhari seat ke theek saamne khada hai.",
                "subtitle": "Lights flicker... aur woh bilkul paas hai.",
                "camera": "shake",
                "sfx": "sting",
                "hud": {"clock": "00:00"},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.4,
            },
            {
                "scene": "option_choice",
                "vo": "Speaker par awaz aati hai: Emergency brake kheecho ya agle station ka intezaar karo? Option A ya Option B — comment mein likho!",
                "subtitle": "OPTION A vs OPTION B — Jaldi batao!",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"option_a": "EMERGENCY BRAKE", "option_b": "INTERCOM TOD DO"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.5,
            },
        ],
    },
    {
        "id": "midnight-chakwa-bypass",
        "series_id": "midnight-chakwa-bypass",
        "part": 1,
        "genre": "wilderness_survival",
        "format": "short",
        "topic": "Raat 1:18 AM Chakwa Bypass Loop — Uncanny Indian Folklore Thriller",
        "open_mysteries": [
            "Why did the same roadside 'Sharma Tea 12 KM' milestone and two steaming cups appear three times?",
            "Whose identical bike was already parked inside the abandoned 1984 stone gate?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail matching Part 1 comic style, shocked 2d cartoon boy with round pale face olive hoodie orange knit beanie on right side terrified eyes wide open looking into mirror showing dark figure behind him, foggy highway 1984 stone gate glowing amber/crimson on left side, bold black ink outlines, flat muted cel shading, empty dark lower-left space, zero anime, no text",
        "hooks": [
            "Raat 1:18 par 12 KM ke bypass par tum 3 baar phanse aur peeche koi baith gaya, toh kaise bachoge?",
            "Tumhare bike par sirf 1 seat hai, par raat 1:18 par peeche dusri aawaz kyun bol rahi hai?",
            "Agar purane bypass par ek hi chai tapri teen baar guzar jaye, toh samajh lo tum Chakwa mein phans gaye.",
            "Tumne sirf 12 kilometer ka shortcut liya tha, lekin speedometer 40 minute se ek hi mile par kyun atka hai?",
            "Highway par peeche se kisi ne kandhe par haath rakha — jabki tum akela bike chala rahe the?",
        ],
        "titles": [
            ("1:18 AM Chakwa Bypass: Ek Hi Tapri 3 Baar Kyun Aayi?", "MAT MUDNA"),
            ("12 KM Shortcut Trap: Mirror Mein Kaun Baitha Tha?", "AKELA NAHI"),
            ("Raat 1:18 Baje Purane Bypass Ka Asli Chakwa Raaz", "LOOP CHALU"),
            ("Bike Par Ek Rider Par Mirror Mein Do Log", "PEECHE KAUN?"),
            ("40 Minute Se Ek Hi Mile Par Kyun Atki Hai Bike?", "YEH KAISE"),
        ],
        "beats": [
            {
                "scene": "mountain_road",
                "prompt": "2d thick-ink cartoon boy orange knit beanie olive hoodie riding solo black motorcycle at 01:18 AM on misty empty Indian highway under cold blue streetlight",
                "vo": "रात के एक अट्ठारह बजे, तुम शादी से घर लौटने के लिए जंगल वाला पुराना बाईपास शॉर्टकट पकड़ते हो।",
                "subtitle": "01:18 AM — Old bypass shortcut.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "01:18"},
                "protagonist": {"pose": "walking", "expr": "calm", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "mountain_road",
                "prompt": "wide foggy night road comic shot, lonely yellow headlight sweeping past weathered crooked wooden tea stall with fading yellow board SHARMA TEA 12 KM",
                "vo": "घने कोहरे में एक छोटी-सी चाय टपरी गुज़रती है — पीले बोर्ड पर लिखा है, शर्मा टी बारह किलोमीटर।",
                "subtitle": "Sharma Tea — 12 KM.",
                "tone": "normal",
                "camera": "pan_left",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "mountain_road",
                "prompt": "2d thick-ink cartoon boy orange beanie halting bike stunned as identical twisted neem tree and yellow board SHARMA TEA 12 KM emerge again from thick mist",
                "vo": "तुम दस मिनट तक लगातार बाइक चलाते हो... लेकिन सामने से फिर वही नीम का पेड़ और वही पीला बोर्ड निकलता है।",
                "subtitle": "10 min baad... phir wahi board?!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {"clock": "01:28"},
                "protagonist": {"pose": "looking_back", "expr": "shocked", "flashlight": True},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "phone_pov",
                "prompt": "over-shoulder 2d comic view of cartoon boy gloved hand holding bright cracked smartphone showing red NO SIGNAL map pin frozen on winding highway at 01:28",
                "vo": "फ़ोन निकालकर मैप चेक किया तो तुम्हारी नीली पिन बिल्कुल भी नहीं हिल रही। बारह किलोमीटर... वहीं अटकी हुई है।",
                "subtitle": "GPS Freeze — Still 12 KM!",
                "tone": "panic",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Maps Alert", "phone_msgs": ["No Network", "Distance: 12 KM (Locked)"]},
                "protagonist": {"pose": "phone", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "mountain_road",
                "prompt": "moody 2d comic closeup inside abandoned roadside wooden tea counter glowing faintly under fog, empty stools yet TWO hot steaming clay kulhad tea cups sitting neatly",
                "vo": "इस बार तुम बाइक टपरी के पास रोकते हो — स्टॉल खाली है, पर काउंटर पर भाप उठती हुई दो चाय रखी हैं।",
                "subtitle": "Stall khaali hai... par do chai?!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "mountain_road",
                "prompt": "dynamic motion blur 2d cartoon boy leaning low racing motorcycle through swirling fog past the same yellow milestone for a third haunting time under red tail-light haze",
                "vo": "घबराकर तुम पूरी स्पीड से आगे भागते हो, पर तीन मिनट में फिर वही बोर्ड सामने आता है — इस बार हवा में अजीब सिसकी गूँजती है।",
                "subtitle": "Teesri baar wahi board — 12 KM!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "riser",
                "hud": {"clock": "01:31"},
                "protagonist": {"pose": "walking", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "clipboard_note",
                "prompt": "atmospheric dark 2d flashback comic panel showing wise elderly villager warning silhouette beside glowing lantern and winding infinite circle road symbol",
                "vo": "तभी दादी की कही पुरानी बात याद आती है — रात को चकवा घेर ले, तो कभी रास्ता पूरा मत गिनना और पीछे मुड़कर मत देखना।",
                "subtitle": "Dadi ki baat: Peeche mat dekhna.",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"note_title": "CHAKWA FOLKLORE", "note_lines": ["IF ROAD LOOPS 3 TIMES:", "NEVER LOOK BEHIND YOU"]},
                "protagonist": {"pose": "hiding", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "intense horror closeup 2d cartoon boy orange beanie round pale sweating face wide terrified eyes staring into small bike side mirror reflecting his own eerie smiling duplicate raising a waving hand",
                "vo": "लेकिन तुम्हारी नज़र अचानक साइड मिरर पर चली जाती है — मिरर में तुम्हारा अपना चेहरा मुस्कराकर हाथ हिला रहा है।",
                "subtitle": "Mirror mein khud ka haath?!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.18,
            },
            {
                "scene": "mountain_road",
                "prompt": "2d comic side shot of moving motorcycle rear suspension compressing heavily as a tall ink-black transparent shadow silhouette materializes sitting right behind the terrified rider",
                "vo": "अचानक बाइक का पिछला हिस्सा भारी होकर झुकता है — जैसे खाली सीट पर अभी-अभी कोई बैठ गया हो।",
                "subtitle": "Khali seat par koi baith gaya!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "terrified", "flashlight": True},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.16,
            },
            {
                "scene": "pillar_ambush",
                "prompt": "chilling over-shoulder closeup 2d cartoon boy trembling on bike gripping handlebars while pale shadowy silhouette leans close beside his neck in thick crimson fog",
                "vo": "बिल्कुल कान के पास एक बर्फीली फुसफुसाहट आती है — तुम तो कब से इस सड़क पर घूम रहे हो, घर पहुँचोगे कैसे?",
                "subtitle": "Tum kab se ghoom rahe ho?",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"clock": "01:39"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.22,
            },
            {
                "scene": "mountain_road",
                "prompt": "dramatic wide 2d comic reveal, fog tearing apart before bike headlight showing no modern town, only an ancient moss-covered stone archway towering in forest carved 1984",
                "vo": "हवा तेज़ होती है और सामने का कोहरा फटता है — शहर की जगह एक पुराना पत्थर का गेट खड़ा है, जिस पर लिखा है 1984।",
                "subtitle": "Bypass nahi... Gate 1984!",
                "tone": "dread",
                "camera": "zoom_out",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.16,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "climactic horror closeup 2d cartoon boy frozen in pale horror staring past rusted iron gate 1984 where an identical dusty black motorcycle with an orange beanie hanging on handle is already parked inside fog",
                "vo": "गेट के अंदर तुम्हारी ही जैसी एक और बाइक पहले से खड़ी है।",
                "subtitle": "Andar tumhari hi bike?!",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"cliffhanger": "GATE 1984"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "midnight-chakwa-bypass-part-2",
        "series_id": "midnight-chakwa-bypass",
        "part": 2,
        "genre": "wilderness_survival",
        "format": "short",
        "topic": "Gate 1984 Ka Raaz — Chakwa Bypass Part 2",
        "open_mysteries": [
            "If Maa texts that the protagonist parked his bike and went to sleep 20 minutes ago, who rode out of Gate 1984?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail matching Part 1 comic style, terrified 2d cartoon boy with round pale face olive hoodie orange knit beanie on left side staring at old wooden logbook and two steaming clay cups on right side under foggy Gate 1984 glowing red headlight, bold black ink outlines, flat muted cel shading, empty dark lower center, zero anime, no text",
        "hooks": [
            "Gate 1984 ke andar tumhari hi bike khadi thi — par uske mirror mein 01:18 kaise atka hai?",
            "Chakwa Bypass mein tum akele nahi phanse, register par aaj ka 14va naam abhi kyun likha gaya?",
            "Agar tumne Gate 1984 ke andar rakhi garam chai ko haath lagaya, toh baahar kabhi nahi nikaloge.",
            "Raat 01:41 par tumhare hi phone se 4 saal purana voice note kyun bajne laga?",
            "Tumhari asli bike kaunsi hai — woh jo tum chala rahe ho, ya jo 1984 se yahan khadi hai?",
        ],
        "titles": [
            ("1984 Gate Ka Raaz: Andar Tumhari Bike Kaise Aayi? | P2", "MAT PEEYONA"),
            ("Chakwa Bypass Part 2: Register Mein Likha Agla Naam", "RIDER #2"),
            ("01:41 AM Chakwa Trap: Sharma Tea Ka Asli Malik | E2", "CHABI YAHAAN"),
            ("Gate 1984 Ke Peeche Do Bike Aur Do Chai Kyun Thi?", "KAUN BACHEGA"),
            ("Chakwa Part 2: Tumhari Hi Aawaz Ka Voice Note", "WAPAS MAT JA"),
        ],
        "beats": [
            {
                "scene": "mountain_road",
                "prompt": "2d thick-ink cartoon boy orange beanie olive hoodie inside foggy 1984 stone gate touching warm dusty identical black motorcycle with hanging orange beanie",
                "vo": "पार्ट वन में गेट 1984 के अंदर वही बाइक खड़ी थी, और उसका इंजन अब भी गर्म है!",
                "subtitle": "PART 2: Engine ab bhi garam hai!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {"clock": "01:40", "alert": "GATE 1984 INSIDE"},
                "protagonist": {"pose": "crouch", "expr": "shocked", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "phone_pov",
                "prompt": "over-shoulder 2d comic closeup of gloved hand holding cracked smartphone showing 01:41 playing old VOICE NOTE 2021 waveform in thick fog",
                "vo": "तभी तुम्हारे फोन में चार साल पुराना वॉइस नोट खुद बजता है — गेट पर मत रुकना!",
                "subtitle": "2021 Voice Note: Mat rukna!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Draft Voice Note (2021)", "phone_msgs": ["Teesri baar Sharma Tea dikhe...", "Toh Gate 1984 ke andar mat rukna!"]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "mountain_road",
                "prompt": "dramatic low angle 2d horror comic panel, heavy rusted iron gates of 1984 stone archway slamming shut automatically behind terrified boy in olive hoodie",
                "vo": "अचानक पीछे से लोहे का भारी गेट अपने आप धड़ाम से बंद हो जाता है।",
                "subtitle": "Pichhe ka gate band ho gaya!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "01:41"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "mountain_road",
                "prompt": "moody 2d comic shot inside foggy stone courtyard revealing ancient wooden tea shack SHARMA TEA 1984 with yellow lantern glow and two steaming clay cups",
                "vo": "कोहरा छंटता है तो अंदर वही पुरानी टपरी दिखती है — और काउंटर पर दो गर्म चाय!",
                "subtitle": "Andar wahi tapri aur do chai!",
                "tone": "whisper",
                "camera": "pan_left",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "clipboard_note",
                "prompt": "2d horror comic closeup open weathered 1984 paper register beside steaming clay tea cup as fresh dark ink writes RIDER #2 WATCHING with no hand holding pen",
                "vo": "पास रखे उन्नीस सौ चौरासी के रजिस्टर में बिना किसी हाथ के तुम्हारा नाम खुद लिख रहा है!",
                "subtitle": "Register mein naam khud likha!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"note_title": "LOGBOOK 1984", "note_lines": ["01:18 - RIDER #1 ENTERED", "01:42 - RIDER #2 READING THIS"]},
                "protagonist": {"pose": "crouch", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "intense horror closeup 2d cartoon boy orange beanie pale sweating eyes wide turned toward sudden blinding yellow motorcycle headlight behind him in crimson fog",
                "vo": "तभी पीछे खड़ी दूसरी बाइक की हेडलाइट अचानक जलती है — और ज़मीन पर दो परछाइयाँ बनती हैं।",
                "subtitle": "Doosri bike ki light jali!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "riser",
                "hud": {"clock": "01:42"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.12,
            },
            {
                "scene": "mountain_road",
                "prompt": "2d comic tight closeup of clay tea cup cracking cleanly in half on wooden counter spilling dark tea and revealing a shiny antique brass key stamped EXIT",
                "vo": "काउंटर पर रखा दूसरा कुल्हड़ बीच से चटकता है — अंदर एक पुरानी पीतल की चाबी चमक रही है!",
                "subtitle": "Kulhad toota — andar brass key!",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "pillar_ambush",
                "prompt": "chilling 2d horror comic shot across mist, silent shadowy duplicate silhouette wearing identical olive hoodie and orange beanie standing beside spare motorcycle under crimson light",
                "vo": "कोहरे के पार तुम्हारे ही कपड़े पहने एक और साया दूसरी बाइक के पास खड़ा है।",
                "subtitle": "Tumhare hi kapdon mein kaun?!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {"clock": "01:43"},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.14,
            },
            {
                "scene": "whisper_two_shot",
                "prompt": "eerie 2d comic two-shot, pale terrified cartoon boy orange beanie facing his calm smiling black-eyed shadow twin under glowing 1984 stone arch",
                "vo": "वो साया बिना पलक झपकाए बोलता है — बाहर सिर्फ़ एक ही राइडर जा सकता है, तुम या मैं?",
                "subtitle": "Sirf ek bahar ja sakta hai!",
                "tone": "whisper",
                "camera": "pulse",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.16,
            },
            {
                "scene": "mountain_road",
                "prompt": "dramatic 2d comic closeup cartoon boy gloved hand snatching antique brass key as his fingertips turn glowing pale translucent cyan inside swirling mist",
                "vo": "तुम पीतल की चाबी झपटते हो — लेकिन धुंध में तुम्हारा अपना हाथ काँच जैसा हल्का होने लगता है!",
                "subtitle": "Haath dhundh mein gayab ho raha?!",
                "tone": "panic",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "mountain_road",
                "prompt": "dynamic action 2d comic shot of boy orange beanie racing black motorcycle straight through narrow closing gap of 1984 iron gate into wet midnight forest highway",
                "vo": "तुम पूरी जान से किक मारकर बंद होते गेट के बीच से बाहर हाईवे पर निकल भागते हो!",
                "subtitle": "Band hote gate se bahar nikle!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "chilling closeup 2d cartoon boy stopped under streetlight reading bright cracked phone message HOME 01:44 AM while ghostly white fingers knock from inside his own bike mirror",
                "vo": "बाहर आते ही माँ का मैसेज आता है — तुम तो बीस मिनट पहले सो चुके हो, फिर घर कौन आया?",
                "subtitle": "Tum ghar mein so rahe ho?!",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"cliffhanger": "WHO CAME HOME?"},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "lift-floor-14-anomaly",
        "series_id": "lift-floor-14-anomaly",
        "part": 1,
        "genre": "locked_building_entity",
        "format": "short",
        "topic": "12-Floor Building Stopping at Floor 14 — Uncanny Mirror Signature",
        "open_mysteries": [
            "How was the protagonist's signature already written in the security register 12 minutes prior?",
            "Who lives on Floor 14 when the building blueprint ends at Floor 12?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, puzzled terrified cartoon boy olive hoodie orange beanie inside vintage metal elevator looking at glowing 14 button right side while panel ends at 12, dark shadows, bold black ink outlines, empty dark lower center, no text",
        "hooks": [
            "Building mein sirf 12 manzilein hain, toh raat 11:40 par yeh lift 14 par kaise ruki?",
            "Tumne gate register par abhi entry ki bhi nahi, par tumhara signature 12 minute pehle se kyun likha hai?",
            "Lift ke mirror par kisi ne chalk se likha hai: Floor 14 par aawaz aaye toh naam mat batana.",
            "Agar raat ko delivery karte waqt tumhe apna hi duplicate lobby mein dikh jaye, toh kya karoge?",
            "Flat 1204 mein parcel dene aaye the, lekin lift button 14 apne aap kyun dab gaya?",
        ],
        "titles": [
            ("12 Floor Ki Building Mein Lift 14 Par Kaise Ruki?", "FLOOR 14?!"),
            ("Gate Register Par Tumhara Pehle Se Signature Kyun Tha?", "KAUN AAYA"),
            ("Raat 11:40 Delivery Mystery: Lift Mirror Ka Raaz", "CHUP RAHO"),
            ("Apartment Mirror Note: Naam Mat Batana", "GALAT FLOOR"),
            ("12 Minute Pehle Ki Entry Aur Band Lift", "YEH KAISE"),
        ],
        "beats": [
            {
                "scene": "clipboard_note",
                "vo": "रात के ग्यारह चालीस बजे, तुम बारह मंज़िल की शांत अपार्टमेंट बिल्डिंग के रजिस्टर में एंट्री करने झुकते हो।",
                "subtitle": "11:40 PM — Apartment entry register.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"note_title": "VISITOR REGISTER", "note_lines": ["11:28 PM - YOUR NAME (SIGNED)", "11:40 PM - (NOW)"]},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "closeup 2d cartoon boy orange beanie shocked staring down at visitor paper notebook seeing his exact handwriting earlier",
                "vo": "रजिस्टर पर ग्यारह बजकर अट्ठाईस मिनट पर पहले से तुम्हारे नाम के हस्ताक्षर बने हुए हैं।",
                "subtitle": "12 minute pehle tumhara sign?!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {"clock": "23:40"},
                "protagonist": {"pose": "standing", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.16,
            },
            {
                "scene": "elevator_doors",
                "prompt": "2d cartoon boy orange beanie olive hoodie stepping inside dimly lit steel apartment elevator holding parcel box, floor display glowing 12",
                "vo": "तुम सिर झटककर लिफ़्ट के अंदर आते हो और बारहवाँ बटन दबाते हो। लिफ़्ट धीरे-धीरे ऊपर उठती है।",
                "subtitle": "Lift 12th floor ki taraf badhi...",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "elevator_doors",
                "prompt": "eerie red flicker inside metal elevator panel where digital floor display jumps past 12 to 13 and stops at 14",
                "vo": "बारह पर पहुँचकर लिफ़्ट रुकी नहीं। डिजिटल स्क्रीन लाल झिलमिलाती है — तेरह... और फिर चौदह।",
                "subtitle": "12... 13... aur screen par 14!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"alert": "FLOOR 14 DETECTED"},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "phone_pov",
                "vo": "उसी पल फ़ोन पर बिल्डिंग ग्रुप से एक पिन मैसेज आता है — अगर लिफ़्ट बारह के ऊपर जाए, तो बाहर पैर मत रखना।",
                "subtitle": "Resident Alert: 12 ke upar mat utarna!",
                "tone": "whisper",
                "camera": "pulse",
                "sfx": "buzz",
                "hud": {"phone_from": "Resident Desk", "phone_msgs": ["Building ends at 12.", "Never answer if lift stops at 14."]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.16,
            },
            {
                "scene": "pillar_ambush",
                "prompt": "terrified 2d cartoon boy pressing back against corner inside half-open elevator doorway facing pitch black silent 14th hallway",
                "vo": "दरवाज़ा आधी आवाज़ के साथ खुलता है। सामने बिल्कुल सन्नाटा है... पर कॉरिडोर से बिल्कुल तुम्हारी जैसी आवाज़ पुकारती है।",
                "subtitle": "Andhere se bilkul tumhari aawaz aayi...",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"clock": "23:42"},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.24,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "dramatic closeup 2d cartoon boy inside lift looking shocked as pale twin duplicate silhouette stands calmly in dark corridor holding same parcel",
                "vo": "हूबहू तुम्हारे जैसा कोई अंधेरे में पार्सल लिए खड़ा मुस्कुरा रहा है।",
                "subtitle": "Tumhara hi duplicate?!",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"cliffhanger": "FLOOR 14"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "tara-talkies-night-show",
        "series_id": "tara-talkies-night-show",
        "part": 1,
        "genre": "rules_horror",
        "format": "long",
        "topic": "Tara Talkies 2:00 AM Screen Paradox — Abandoned Indian Theatre Thriller",
        "open_mysteries": [
            "Why does the 1996 projector beam show live footage of the empty hall 30 seconds in the future?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, terrified boy orange beanie olive hoodie sitting alone in dusty vintage Indian cinema seat looking up at giant glowing white movie screen showing himself from behind with a tall dark shadow standing behind his chair, bold ink lines, no text",
        "hooks": [
            "Tum baarish se bachne 1996 se band theatre mein gaye, par screen par abhi ka live CCTV kyun chal raha hai?",
            "Purane Tara Talkies ke 2:00 AM show mein agar screen par tumhara apna sar dikh jaye, toh seat mat chhodna.",
            "Tees second aage ki video dikhane wala woh purana projector aakhir chala kaun raha hai?",
            "Band cinema hall ke andar akela baitha tha, phir ticket counter par ek aur seat book kaise hui?",
            "Mousam ki baarish ne tumhe jis purane hall mein bheja, wahan aaj bhi parda girte hi show shuru hota hai.",
        ],
        "titles": [
            ("Tara Talkies 2 AM: Screen Par Tumhari Apni Seat | Story", "LIVE SCREEN"),
            ("1996 Se Band Cinema Hall Aur Live Camera Ka Raaz", "30 SEC AAGE"),
            ("Baarish Mein Purana Theatre: Akela Viewer Kaun Tha?", "SEAT G-14"),
            ("Bhootiya Talkies Mystery: Projector Room Mein Kaun Hai?", "MAT UTHNA"),
            ("2 AM Secret Show | Hindi 2D Horror Mystery Thriller", "SHOW SHURU"),
        ],
        "chapters": [
            {"title": "2:00 AM — Rain Shelter Inside Tara Talkies", "beat_start": 0},
            {"title": "Projector Starts — Your Own Seat On Screen", "beat_start": 4},
            {"title": "30 Seconds Ahead — The Projection Booth Door", "beat_start": 8},
        ],
        "beats": [
            {
                "scene": "hospital_corridor",
                "prompt": "2d thick-ink cartoon boy orange knit beanie olive hoodie dripping rain pushing creaking heavy wooden door into dusty vintage Indian cinema lobby",
                "vo": "रात के दो बजे तेज़ बारिश में तुम्हारी बाइक बंद हो जाती है। पनाह के लिए तुम बंद पड़े तारा टॉकीज़ के हॉल में अंदर आते हो।",
                "subtitle": "02:00 AM — Abandoned Tara Talkies.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "02:00"},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.20,
            },
            {
                "scene": "clipboard_note",
                "vo": "धूल से ढके बॉक्स ऑफ़िस के काँच पर उन्नीस सौ छियानवे का आखिरी शो बोर्ड अब भी लटका है। अंदर एक भी इंसान नहीं है।",
                "subtitle": "1996 se band... poora hall khali hai.",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"note_title": "TARA TALKIES (1996)", "note_lines": ["LAST NIGHT SHOW: 02:00 AM", "SEATS OCCUPIED: 01"]},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.20,
            },
            {
                "scene": "bunker_room",
                "prompt": "terrified 2d cartoon boy sitting on torn velvet cinema chair G-14 looking startled as old projector light beam suddenly flickers above",
                "vo": "तुम जी चौदह सीट पर बैठकर जैकेट सुखाते हो — तभी ऊपर प्रोजेक्टर रूम से गड़गड़ाहट के साथ सफेद रोशनी स्क्रीन पर पड़ती है।",
                "subtitle": "Projector apne aap chalu ho gaya!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "02:04"},
                "protagonist": {"pose": "crouch", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.18,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "extreme closeup shocked 2d cartoon boy orange beanie wide eyes lit by glowing pale white cinema screen light inside pitch black theatre",
                "vo": "स्क्रीन पर कोई पुरानी फ़िल्म नहीं चल रही। वहाँ इसी खाली हॉल का वीडियो दिख रहा है — जिसमें तुम ठीक अभी जी चौदह पर बैठे हो।",
                "subtitle": "Screen par abhi ka video chal raha hai!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.24,
            },
            {
                "scene": "hospital_corridor",
                "prompt": "wide cinema perspective, boy holding flashlight shaking looking back toward empty rows while silver screen ahead clearly shows a tall dark figure standing three rows behind him",
                "vo": "स्क्रीन पर तीन कतार पीछे एक लंबा साया खड़ा दिखता है। तुम तुरंत पीछे मुड़ते हो — पर असली कुर्सियों के बीच कोई नहीं है।",
                "subtitle": "Screen par peeche saya hai, par hall khali!",
                "tone": "dread",
                "camera": "pan_left",
                "sfx": "heartbeat",
                "hud": {"clock": "02:07"},
                "protagonist": {"pose": "looking_back", "expr": "terrified", "flashlight": True},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.24,
            },
            {
                "scene": "phone_pov",
                "vo": "तुम ध्यान से स्क्रीन की कोने वाली घड़ी देखते हो — स्क्रीन पर समय दो बजकर आठ मिनट लिखा है, जबकि तुम्हारे फ़ोन में अभी दो सात हैं।",
                "subtitle": "Screen 30 second aage chal rahi hai!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Local Time", "phone_msgs": ["Your Phone: 02:07:20", "Projection Screen: 02:07:50"]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.25,
            },
            {
                "scene": "aisle_shelves",
                "prompt": "panicked 2d cartoon boy running up narrow dark theater balcony stairs with flashlight beam toward locked iron projector booth door",
                "vo": "वह स्क्रीन तीस सेकंड भविष्य दिखा रही थी — और अभी उसमें वह साया तुम्हारी कुर्सी तक पहुँच चुका था। तुम सीधे प्रोजेक्टर रूम की सीढ़ियाँ चढ़ते हो।",
                "subtitle": "Projector room ki seedhiyan chadhne lage!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "riser",
                "hud": {"clock": "02:08"},
                "protagonist": {"pose": "walking", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.18,
            },
            {
                "scene": "elevator_doors",
                "prompt": "rusted metal projection booth door with tiny rectangular glass slit glowing faintly amber inside dark corridor",
                "vo": "ऊपर प्रोजेक्टर रूम बाहर से जंजीर से बंद है, लेकिन अंदर मशीन लगातार घूम रही है — और काँच से कोई धीरे से साँस ले रहा है।",
                "subtitle": "Darwaza bahar se lock... andar kaun hai?",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.25,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "dramatic horror closeup, vintage projector booth tiny window lit crimson as pale eye peers out toward terrified orange beanie boy holding lock",
                "vo": "तभी अंदर से फ़िल्म की रील अचानक रुकती है और एक भारी आवाज़ कहती है — अगला शो दो दस पर शुरू होगा, अपनी सीट पर वापस जाओ।",
                "subtitle": "Agla show 02:10 par...",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"clock": "02:09", "cliffhanger": "NEXT SHOW: 02:10 ->"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "bhangarh-fort-6pm-curse",
        "series_id": "bhangarh-fort-6pm-curse",
        "part": 1,
        "genre": "true_incident_horror",
        "format": "short",
        "topic": "Bhangarh Fort (Alwar, Rajasthan) — Backstory: 17th-century tantrik curse & ASI sunset ban; Incident: a solo traveler stays past 6:15 PM near Someshwar Temple and hears his mother's voice from an empty stone balcony",
        "comment_question": "Bhangarh mein 6 baje ke baad woh aawaz kiski thi — tantrik ka jaal ya kuch aur?",
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, shocked 2d cartoon boy with round pale face olive hoodie orange knit beanie standing at ancient dark stone archway of Bhangarh Fort Rajasthan at 6:15 PM dusk holding glowing phone flashlight left side, eerie glowing red silhouette in ruined upper palace balcony right side, bold black ink outlines, flat cel shading, crisp dark bottom space, no text",
        "hooks": [
            "Bhangarh Fort mein sooraj dhalne ke baad sarkar ne jaana kyun ban kiya hai? 17vi sadi ke shraap ki kahani suno.",
            "Sadiyon pehle ek tantrik ke shraap se poora Bhangarh ek raat mein veeran ho gaya, par shaam 6:15 par chhat par kaun tha?",
            "ASI ke board par saaf likha hai ki 6 baje ke baad Bhangarh mein rukna mana hai, par Arjun ne darwaza cross kar diya.",
            "Bhangarh ke khandahar mein jab 6:15 PM par tumhara phone signal gayab ho, toh upar jharokhe se maa ki aawaz kaise aayi?",
            "Rajasthan ke sabse khatarnak Bhangarh Fort mein koi shraap hai ya aaj bhi wahan koi rehta hai?",
        ],
        "titles": [
            ("Bhangarh Fort 6:15 PM: Shraap Ya Asli Khatra?", "SURYAAST BAN"),
            ("17vi Sadi Ka Shraap: Bhangarh Mein 6 Baje Kya Hua?", "MAT RUKNA"),
            ("ASI Ne Bhangarh Raat Ko Band Kyun Kiya?", "AAWAZ SUNI"),
            ("Bhangarh Fort Backstory: 6:15 PM Par Maa Ki Aawaz?", "UPAR KAUN"),
            ("Bhangarh Ki Asli Kahani: Khambe Pe Naam Kyun Likha Tha?", "PEHLE SE"),
        ],
        "beats": [
            {
                "scene": "forest_trail",
                "prompt": "wide establishing 2d thick-ink cartoon shot of ancient weathered stone ruins of Bhangarh Fort Rajasthan at crimson twilight with ASI warning signboard at main gate",
                "vo": "राजस्थान के भानगढ़ किले के बाहर आज भी सरकारी बोर्ड पर साफ़ लिखा है — सूर्यास्त के बाद अंदर रुकना सख़्त मना है।",
                "subtitle": "Bhangarh Fort — Suryaaast ke baad entry ban.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "05:55", "rule": "SUNSET BAN: LEAVE BEFORE 6 PM"},
                "protagonist": {"pose": "standing", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "village_well_kuan",
                "prompt": "eerie 2d comic flashback of dark ruined stone palace courtyards and empty market street in Bhangarh under swirling dusty twilight mist",
                "vo": "लोककथा के मुताबिक सतरहवीं सदी में तांत्रिक सिंधिया के श्राप से यह पूरा हँसता-बोलता नगर एक ही रात में वीरान खंडहर बन गया था।",
                "subtitle": "17vi sadi mein tantrik ke shraap se veeran hua.",
                "tone": "normal",
                "camera": "pan_left",
                "sfx": "riser",
                "hud": {},
                "protagonist": None,
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.12,
            },
            {
                "scene": "peepal_chudail",
                "prompt": "2d comic shot of old stone temple steps and gnarled banyan tree shadows inside Bhangarh ruins as last tourists hurry out of gate",
                "vo": "कहते हैं आज भी जो सूरज ढलने के बाद सोमेश्वर मंदिर की सीढ़ियों से ऊपर जाता है, वह कभी नीचे लौटकर नहीं आता।",
                "subtitle": "Jo suraj dhalne ke baad ruka, wapas nahi aaya.",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {},
                "protagonist": None,
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "forest_trail",
                "prompt": "2d cartoon boy with olive hoodie orange knit beanie hiding behind carved sandstone pillar inside Bhangarh courtyard checking watch at 6:15 PM",
                "vo": "लेकिन रील बनाने की ज़िद में अर्जुन शाम छह बजकर पंद्रह मिनट पर एक टूटे खंभे के पीछे छिपकर अंदर ही रुक गया।",
                "subtitle": "06:15 PM — Arjun chhupkar andar ruk gaya.",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "06:15"},
                "protagonist": {"pose": "hiding", "expr": "determined"},
                "threat": None,
                "pause_after": 0.10,
            },
            {
                "scene": "phone_pov",
                "prompt": "extreme closeup 2d comic shot of boy hand holding smartphone showing NO SERVICE and sudden 1 percent battery drop in dark fort",
                "vo": "गार्ड के गेट बंद करते ही पूरे किले में सन्नाटा छा गया और अर्जुन के फ़ोन का नेटवर्क और बैटरी अचानक एक प्रतिशत पर गिर गए।",
                "subtitle": "Gate band — Network aur battery gayab.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "System Alert", "phone_msgs": ["No Service", "Battery 1%"]},
                "protagonist": {"pose": "phone", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "peepal_chudail",
                "prompt": "over-shoulder 2d comic shot of boy shining weak phone light up toward dark carved second-floor stone balcony jharokha of Bhangarh palace",
                "vo": "तभी ऊपर के टूटे झरोखे से किसी ने बिल्कुल उसकी माँ की आवाज़ में उसका नाम पुकारा — अर्जुन, सीढ़ियों से ऊपर आ जा।",
                "subtitle": "Upar jharokhe se maa ki aawaz aayi!",
                "tone": "whisper",
                "camera": "pan_left",
                "sfx": "creak",
                "hud": {},
                "protagonist": {"pose": "looking_up", "expr": "terrified", "flashlight": True},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.14,
            },
            {
                "scene": "phone_pov",
                "prompt": "2d comic closeup of smartphone screen glowing in dark fort showing WhatsApp message from Maa sent from home 200 km away",
                "vo": "अर्जुन का हाथ काँप गया, क्योंकि स्क्रीन पर उसकी माँ का पुराना मैसेज था — मैं जयपुर घर पर हूँ, तुम किले से बाहर निकले या नहीं?",
                "subtitle": "Maa toh 200 km door Jaipur mein thi!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {"phone_from": "Maa", "phone_msgs": ["Main Jaipur ghar par hoon.", "Kile se bahar nikle?"]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "village_well_kuan",
                "prompt": "low-angle 2d horror shot of boy running backward down narrow dark stone stairs as heavy ankle-bell ghungroo echoes from above",
                "vo": "जैसे ही वह उल्टे पाँव नीचे भागा, ऊपर से पायल और चूड़ियों की तेज़ खनक उसके ठीक पीछे सीढ़ियों पर उतरती सुनाई दी।",
                "subtitle": "Pichhe seedhiyon par payal ki tez khanak!",
                "tone": "fast",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "running", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.10,
            },
            {
                "scene": "forest_trail",
                "prompt": "2d comic shot of boy pressing against iron-barred locked main gate of Bhangarh Fort looking back into pitch-black courtyard",
                "vo": "मुख्य दरवाज़े का ताला बाहर से बंद था और अंधेरे में खंभों के बीच एक लंबी काली परछाईं धीरे-धीरे उसकी ओर बढ़ रही थी।",
                "subtitle": "Gate par taala — parchhai paas aa rahi thi.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "cornered", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.25,
            },
            {
                "scene": "peepal_chudail",
                "prompt": "dramatic horror closeup 2d comic shot of dusty stone pillar glowing under phone beam with fresh chalk scratch writing ARJUN 6:15 PM",
                "vo": "जब उसने घबराकर पास के खंभे पर टॉर्च मारी, तो पत्थर पर ताज़ा खुरचकर लिखा था — अर्जुन, आज छह पंद्रह पर।",
                "subtitle": "Patthar par taaza likha tha: ARJUN 6:15 PM.",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {},
                "protagonist": {"pose": "looking_back", "expr": "shocked", "flashlight": True},
                "threat": None,
                "pause_after": 0.22,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "dramatic horror closeup 2d comic shot of shadowy figure standing right behind terrified boy at locked fort gate whispering in moonlight",
                "vo": "अचानक उसके कंधे पर बर्फ़ जैसी ठंडी उँगलियाँ टिकीं और वही मीठी आवाज़ कान में फुसफुसाई — अंदर जाने का वक़्त खुद तुमने चुना था।",
                "subtitle": "Kandhe par thandi ungliyan: Waqt tumne chuna.",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "shriek",
                "hud": {"clock": "06:18"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.14,
            },
            {
                "scene": "forest_trail",
                "prompt": "wide eerie 2d comic shot of empty Bhangarh Fort gate at dawn with lone dropped phone flashlight glowing on stone step",
                "vo": "सुबह गार्ड को सिर्फ़ चालू टॉर्च मिली। तुम्हें क्या लगता है — वह आवाज़ किसकी थी, तांत्रिक का जाल या कुछ और?",
                "subtitle": "Woh aawaz kiski thi? Comment karo!",
                "tone": "whisper",
                "camera": "zoom_out",
                "sfx": "breath",
                "hud": {},
                "protagonist": None,
                "threat": None,
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "haunted-lighthouse-cyclone-shift",
        "series_id": "haunted-lighthouse-cyclone-shift",
        "part": 1,
        "genre": "wilderness_survival",
        "format": "short",
        "topic": "Storm-Locked Lighthouse Caretaker Shift — Wet Footprints Inside Locked Tower",
        "open_mysteries": [
            "If the Coast Guard confirmed the island was evacuated before the cyclone, who broke the cellar lock from the inside?",
            "Why did the intruder take only the emergency flare gun and cut the diesel breaker?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, shocked 2d cartoon boy with round pale face olive hoodie orange knit beanie holding flashlight left side staring at muddy wet footprints leading up dark spiral iron lighthouse stairs toward glowing amber storm door right side, bold black ink outlines, flat cel shading, crisp dark bottom space, no text",
        "hooks": [
            "Cyclone mein tum akela lighthouse par phanse ho, par niche locked cellar se bheege kadam upar kyun aa rahe hain?",
            "Coast Guard ne confirm kiya ki poora island khaali hai, toh tumhari kitchen ki chai abhi bhi garam kyun hai?",
            "Tumhare paas sirf do ghante ka diesel aur ek flare bacha hai — agar light band hui toh kaun andar ghusega?",
            "Raat 01:20 par lighthouse ka horn apne aap band hua, aur seedhiyon par kisi ke bheege jute ke nishan dikhe.",
            "Teen din tak koi rescue boat nahi aayegi, aur radar par koi dusri naav nahi thi — toh upar chat par kaun chal raha hai?",
        ],
        "titles": [
            ("01:20 AM Cyclone Lighthouse: Island Khaali Toh Footprints Kiske?", "AKELA NAHI"),
            ("3 Din Rescue Nahi — Lighthouse Mein Kaun Chhupa Hai?", "DARWAZA BAND"),
            ("Diesel Khatam Hone Se Pehle Lighthouse Ka Asli Raaz", "NEECHE MAT JA"),
            ("Storm Cellar Ka Lock Andar Se Toota Hai — 2 Hr Left", "FLARE GAYAB"),
            ("Haunted Lighthouse Shift: Radio Katne Ke Baad Ki Aahat", "YEH KAISE"),
        ],
        "beats": [
            {
                "scene": "mountain_road",
                "prompt": "2d thick-ink cartoon boy orange knit beanie olive hoodie standing inside high glass lighthouse lantern room watching violent storm waves at 01:20 AM",
                "vo": "रात के एक बीस बजे समुद्री तूफ़ान के बीच तुम अकेले आइलैंड लाइटहाउस की ड्यूटी पर हो।",
                "subtitle": "01:20 AM — Cyclone lighthouse shift.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "01:20", "rule": "NEXT BOAT: 48 HOURS"},
                "protagonist": {"pose": "standing", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "phone_pov",
                "prompt": "over-shoulder 2d comic shot of boy holding marine VHF radio flashing LOW BATTERY and STATIC ALERT by foggy window",
                "vo": "रेडियो पर कोस्ट गार्ड का आखिरी मैसेज गूँजता है — दो दिन तक कोई नाव नहीं आएगी, और टापू पर तुम्हारे सिवा कोई नहीं है।",
                "subtitle": "Coast Guard: Station evacuated.",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "buzz",
                "hud": {"phone_from": "Coast Guard VHF", "phone_msgs": ["Cyclone tide rising 48h.", "All staff evacuated. You are alone."]},
                "protagonist": {"pose": "phone", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "bunker_room",
                "prompt": "dramatic 2d comic panel of bright lighthouse beacon beam suddenly clicking black while foghorn dies into silence",
                "vo": "तभी अचानक छत का मुख्य बीकन और फॉगहॉर्न दोनों एक साथ बंद हो जाते हैं — मतलब नीचे जनरेटर ट्रिप हुआ है।",
                "subtitle": "Generator aur beacon band!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"clock": "01:23", "alert": "MAIN POWER OFF"},
                "protagonist": {"pose": "crouch", "expr": "shocked", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "hospital_corridor",
                "prompt": "2d thick-ink cartoon boy holding flashlight pointing beam down dark wet spiral iron lighthouse stairs spotting muddy seawater footprints ascending",
                "vo": "टॉर्च लेकर नीचे उतरते ही तुम्हारी नज़र लोहे की सीढ़ियों पर पड़ती है — खारे पानी के ताज़ा जूते के निशान नीचे से ऊपर आ रहे हैं!",
                "subtitle": "Ceedhiyon par bheege footprints?!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "sting",
                "hud": {},
                "protagonist": {"pose": "looking_back", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "clipboard_note",
                "prompt": "closeup open steel storm hatch padlock smashed clean with bolt marks and rusted iron handle wet with seawater",
                "vo": "नीचे तहखाने का भारी ताला बाहर से नहीं — अंदर से लोहे की रॉड से तोड़ा गया है। कोई तूफ़ान से पहले ही अंदर छिपा था।",
                "subtitle": "Storm cellar lock andar se toota!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {"note_title": "MAINTENANCE LOG", "note_lines": ["DIESEL LEFT: 2.0 HRS", "EMERGENCY FLARES: 1 -> 0"]},
                "protagonist": {"pose": "crouch", "expr": "shocked"},
                "threat": None,
                "pause_after": 0.14,
            },
            {
                "scene": "bunker_room",
                "prompt": "2d comic panel inside diesel generator room showing main red breaker handle physically pulled down and glass emergency flare box empty",
                "vo": "जनरेटर खराब नहीं हुआ था — किसी ने मेन स्विच जानबूझकर नीचे गिराया, और दीवार से तुम्हारी आखिरी फ्लेयर गन गायब है!",
                "subtitle": "Breaker giraya gaya, flare gayab!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "terrified", "flashlight": True},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "whisper_two_shot",
                "prompt": "boy ducking silent beside steel fuel drum listening as heavy wet boots stomp slowly across metal walkway directly overhead",
                "vo": "रूल साफ है — जब तक दूसरी नाव न आए, अँधेरे में कोई आवाज़ मत करो। लेकिन ठीक ऊपर लोहे के फर्श पर भारी बूट चल रहे हैं!",
                "subtitle": "Upar wale floor par heavy boots!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {"clock": "01:27"},
                "protagonist": {"pose": "hiding", "expr": "terrified"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.14,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "extreme closeup sweating cartoon boy orange beanie pressing back against steel wall as flashlight beam catches tall raincoat silhouette peeking down stair gap",
                "vo": "तुम टॉर्च बंद करते हो — लेकिन ऊपर की जाली से एक पीली रेनकोट वाली परछाई सीधा नीचे तुम्हारी तरफ़ झाँकती है!",
                "subtitle": "Upar se koi neeche dekh raha hai!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.16,
            },
            {
                "scene": "shutter_breach_hand",
                "prompt": "heavy rusted steel generator room door slammed from outside as thick iron pipe slides through latch locking boy inside",
                "vo": "तुम भागकर सीढ़ी तक पहुँचते हो — तभी वह बाहर से भारी लोहे का दरवाज़ा बंद कर बाहर सरिया फँसा देता है!",
                "subtitle": "Darwaze mein bahar se sariya phasaya!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.12,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "terrified boy trapped inside dim diesel room holding wrench between steep storm vent shaft up to roof and dark flooded cellar tunnel below as footsteps stop outside",
                "vo": "कमरे में धुआँ भर रहा है — ऊपर तेज़ तूफ़ान वाली छत का वेंट है या नीचे डूबा सुरंग रास्ता? अब क्या चुनोगे?",
                "subtitle": "Vent ya Cellar Tunnel?",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"clock": "01:29", "cliffhanger": "VENT OR TUNNEL?"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "apartment-quarantine-outbreak-day1",
        "series_id": "apartment-quarantine-outbreak-day1",
        "part": 1,
        "genre": "zombie_survival",
        "format": "short",
        "topic": "Day-1 Apartment Quarantine — Neighbour's Peephole Crowbar Trap",
        "open_mysteries": [
            "Why did neighbor Kulkarni hide an iron crowbar and wrapped forearm outside Flat 402?",
            "Can the protagonist reach the rooftop water tank before the main stairwell gate breaks?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon comic thumbnail, terrified 2d cartoon boy with round pale face olive hoodie orange knit beanie leaning away from apartment wooden door peephole on right side while glowing peephole fish-eye shows neighbor holding iron crowbar in dark corridor left side, bold black ink outlines, flat muted cel shading, dark empty lower center, no text",
        "hooks": [
            "Day 1 quarantine mein padosi bimaar bete ke liye darwaza khulwa raha hai, par peephole mein uske haath mein crowbar kyun hai?",
            "Tumhare paas sirf 1.5 litre paani aur 24% battery bachi hai, aur neeche 3rd floor ka lock toot chuka hai.",
            "Agar tumne raat 02:10 par padosi ke liye latch khol diya, toh poore building ka aakhri safe flat khatam ho jayega.",
            "Bahar siren baj rahe hain aur corridor mein har aawaz par infected bheed upar chadh rahi hai — par balcony ke neeche kaun chhupa hai?",
            "Flat 402 mein tumne fridge se darwaza block kiya hai, par abhi-abhi kitchen ki khidki par kisne dastak di?",
        ],
        "titles": [
            ("Day 1 Zombie Lockdown: Peephole Mein Padosi Ki Sachai", "MAT KHOLNA"),
            ("1.5L Paani Aur 24% Battery — 4th Floor Trap | Outbreak", "CROWBAR THA"),
            ("Raat 02:10 Quarantine Alert: Padosi Jhoot Kyun Bola?", "AAWAZ BAND"),
            ("Apartment Stairwell Lock Toota — Ab Kaunsa Rasta?", "BALCONY TRAP"),
            ("Building Outbreak Survival Rule: Har Madad Sach Nahi", "YEH KAISE"),
        ],
        "beats": [
            {
                "scene": "bunker_room",
                "prompt": "2d thick-ink cartoon boy orange knit beanie olive hoodie pushing heavy wooden bookshelf against apartment front door listening to distant street sirens at 02:10 AM",
                "vo": "आउटब्रेक के पहले दिन तुमने चौथे माले के फ्लैट को भारी अलमारी से ब्लॉक कर लिया है। बाहर इमरजेंसी सायरन गूँज रहे हैं।",
                "subtitle": "02:10 AM — Flat 402 barricaded.",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "02:10", "rule": "WATER: 1.5L | BATTERY: 24%"},
                "protagonist": {"pose": "crouch", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "whisper_two_shot",
                "prompt": "boy freezing in silence pressing ear close to wooden front door as urgent knocking echoes from dark apartment corridor",
                "vo": "तभी दरवाज़े पर धीमी दस्तक होती है। बाहर से पड़ोसी कुलकर्णी फुसफुसाते हैं — जल्दी खोलो, मेरे बेटे को तेज बुखार है!",
                "subtitle": "Neighbor: Darwaza kholo, madad chahiye!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "hiding", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "face_closeup_fear",
                "prompt": "fish-eye peephole horror view showing neighbor man standing alone in dim flickering hallway tightly hiding steel crowbar behind back with bandaged arm",
                "vo": "तुम बिना आवाज़ किए पीपहोल से झाँकते हो — बाहर कोई बच्चा नहीं है। और उनकी बाईं बांह पर लाल कपड़ा कसकर बंधा है!",
                "subtitle": "Bacha nahi... haath mein crowbar!",
                "tone": "panic",
                "camera": "shake",
                "sfx": "sting",
                "hud": {"clock": "02:11"},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.14,
            },
            {
                "scene": "shutter_breach_hand",
                "prompt": "heavy iron crowbar tip wedged violently between wooden apartment door frame cracking wood splinters inward",
                "vo": "जैसे ही वह समझते हैं कि तुम अंदर चुप हो, खट से भारी क्रोबार दरवाज़े की दरार में फँसाकर ज़ोर लगाते हैं!",
                "subtitle": "Crowbar se darwaza tod rahe hain!",
                "tone": "shout",
                "camera": "shake",
                "sfx": "slam",
                "hud": {"alert": "DOOR FRAME CRACKING"},
                "protagonist": {"pose": "crouch", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.12,
            },
            {
                "scene": "phone_pov",
                "prompt": "cracked smartphone alert displaying APARTMENT WATCH: 3RD FLOOR STAIR GATE BREACHED — DO NOT USE STAIRS",
                "vo": "उसी पल सोसाइटी ग्रुप पर अलर्ट चमकता है — तीसरे माले का लोहे का गेट टूट चुका है, सीढ़ियों से भागना नामुमकिन है!",
                "subtitle": "Alert: 3rd floor stairs unsafe!",
                "tone": "panic",
                "camera": "pulse",
                "sfx": "buzz",
                "hud": {"phone_from": "Society Watch", "phone_msgs": ["3rd floor gate broken!", "Infected climbing stairs — stay off!"]},
                "protagonist": {"pose": "phone", "expr": "terrified"},
                "threat": None,
                "pause_after": 0.12,
            },
            {
                "scene": "hospital_corridor",
                "prompt": "cartoon boy tying bedsheet around waist rushing onto narrow rainy 4th floor balcony looking up toward roof tank ladder vs down rain drainpipe",
                "vo": "शोर सुनकर भीड़ अब ऊपर की ओर दौड़ रही है। तुम चप्पल उतारकर पीछे की संकरी बालकनी में निकलते हो।",
                "subtitle": "Chappal utaaro — aawaz mat karo!",
                "tone": "whisper",
                "camera": "pan_left",
                "sfx": "heartbeat",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": {"kind": "horde_door"},
                "pause_after": 0.12,
            },
            {
                "scene": "cliffhanger_end",
                "prompt": "dramatic split 2d comic shot, boy gripping metal balcony rail peering down at heavy rusted metal gate lock on empty car alley vs rusted roof ladder above while wooden door crashes open behind",
                "vo": "पीछे फ्लैट की अलमारी चरमराकर गिरती है — नीचे गली में एक खुली गाड़ी है या ऊपर छत पर ताला लगा है? किधर कूदोगे?",
                "subtitle": "Neeche gaadi ya upar roof?",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"clock": "02:13", "cliffhanger": "ALLEY OR ROOFTOP?"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "rahasyami-kuan-dadi-rule-part-1",
        "series_id": "rahasyami-kuan-dadi-rule",
        "part": 1,
        "genre": "village_folklore_prohibition",
        "format": "short",
        "topic": "Gaon Ka Rahasyami Kuan — Amavasya Ko Kuan Mein Jhankne Ki Manaahi (Belief + Domestic + Prohibition)",
        "open_mysteries": [
            "Why was Dadi's brass bucket rope swaying tightly when there was zero wind inside the dry well?",
            "Whose white chalk handprint appeared inside the courtyard threshold after midnight?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink cartoon horror comic, mossy stone village well under dark peepal tree glowing cyan mist on left, terrified round pale cartoon face olive hoodie orange beanie right, bold charcoal ink outlines, dark bottom corner, zero text",
        "hooks": [
            "Daadi ne kaha tha amavasya ki raat purane kuan mein mat jhankna — par rassi apne aap kyun khich gayi?",
            "Gaon ke us sookhe kuan se raat 1 baje paani bharne ki aawaz aa rahi thi jab pura gaon so raha tha?",
            "Kya tum jante ho peepal ke neeche bane kuan mein raat ko parchhaai kyun nahi dikhti?",
            "Raat barah baje aangan ke kuan par Dadi ki chappal mili, par Dadi toh kamre mein so rahi thi?",
            "Agar purane kuan ke paas zameen par tooti choodiyan milen, toh peeche mudkar mat dekhna!",
        ],
        "titles": [
            ("Rahasyami Kuan: Dadi Ne Raat Ko Jhankne Se Kyun Roka?", "JHANKNA MAT"),
            ("Amavasya Ka Sookha Kuan Aur Peepal Ki Chudail", "RASSI HILGAYI"),
            ("01:12 AM Gaon Ke Kuan Mein Kaun Rassi Khinch Raha Tha?", "PAAS MAT JAO"),
            ("Peepal Ke Kuan Ka Asli Raaz: Dadi Ka Aakhri Niyam", "NIYAM TOOTA"),
            ("Sookhe Kuan Se Paani Ki Awaaz Kyun Aayi?", "YEH KAISE"),
        ],
        "beats": [
            {
                "scene": "village_dadi_room",
                "cast": "other_character",
                "shot": "wide_establishing",
                "prompt": "dimly lit Indian village verandah night, trembling elderly Indian grandmother Dadi in simple cotton saree sitting on wooden cot under hanging lantern pointing finger warning",
                "vo": "गाँव जाने से पहले दादी ने साफ़ कहा था — अमावस्या की रात पीपल वाले पुराने कुएँ में भूलकर भी मत झाँकना।",
                "subtitle": "Dadi rule: Kuan mein mat jhankna!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "00:45"},
                "protagonist": {"pose": "standing", "expr": "calm"},
                "threat": None,
                "pause_after": 0.04,
            },
            {
                "scene": "village_well_kuan",
                "cast": "scene_only",
                "shot": "top_down",
                "prompt": "ancient moss-covered stone village well under gnarled peepal tree in misty moonlight with brass pot beside well edge and stretched taut rope, no people",
                "vo": "रात पौने एक बजे आँगन में अचानक बाल्टी की तेज़ खनक गूँजती है और कुएँ की रस्सी बिना हवा के खिंचने लगती है।",
                "subtitle": "Bina hawa ke rassi khinch rahi hai!",
                "tone": "normal",
                "camera": "pan_left",
                "sfx": "buzz",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "nervous"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.04,
            },
            {
                "scene": "village_well_kuan",
                "cast": "hero",
                "shot": "over_shoulder",
                "prompt": "over-shoulder shot of 2d thick-ink cartoon boy orange beanie olive hoodie holding brass torch cautiously approaching misty stone well",
                "vo": "तुम्हें लगा कोई बिल्ली फँसी है, इसलिए तुम टॉर्च जलाकर कुएँ के पत्थर तक जाते हो।",
                "subtitle": "Tum torch lekar kuan ke paas gaye.",
                "tone": "normal",
                "camera": "zoom_in",
                "sfx": "breath",
                "hud": {},
                "protagonist": {"pose": "walking", "expr": "nervous", "flashlight": True},
                "threat": None,
                "pause_after": 0.06,
            },
            {
                "scene": "peepal_chudail",
                "cast": "other_character",
                "shot": "low_angle",
                "prompt": "low-angle moonlit peepal tree trunk covered in red threads showing eerie backwards bare footprints in damp courtyard mud leading toward well wall",
                "vo": "टॉर्च की रोशनी ज़मीन पर पड़ती है — मिट्टी में उल्टे पैरों के ताज़ा गीले निशान सीधे कुएँ की मुंडेर पर खत्म होते हैं।",
                "subtitle": "Mitti mein ulte pairon ke nishaan!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {"rule": "RULE #1: KUAN MEIN MAT JHANKNA"},
                "protagonist": {"pose": "crouch", "expr": "shocked"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.06,
            },
            {
                "scene": "village_dadi_room",
                "cast": "hero",
                "shot": "extreme_closeup",
                "prompt": "close-up hand shaking over stone well rim illuminated by dim moonlight as faint cold whisper echoes upward from dark water",
                "vo": "तभी कुएँ की गहराई से बिल्कुल दादी जैसी धीमी फुसफुसाहट आती है — बेटा, जरा नीचे तो देख...",
                "subtitle": "Kuan ke andar se Dadi ki aawaz?!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "sweat"},
                "threat": None,
                "pause_after": 0.28,
            },
            {
                "scene": "face_closeup_fear",
                "cast": "other_character",
                "shot": "low_angle",
                "prompt": "terrifying pale backwards-footed witch Chudail silhouette with disheveled long dark hair gripping stone well rim with bright crimson eyes glowing inside pit, not the boy",
                "vo": "अचानक टॉर्च नीचे गिरती है — और पीली रोशनी में पानी के ऊपर लटके दो बड़े लाल चेहरे ऊपर झपटते हैं!",
                "subtitle": "Paani ke upar do laal aankhein!",
                "tone": "shout",
                "camera": "shake",
                "jumpscare": True,
                "sfx": "sting",
                "hud": {"clock": "01:12"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.14,
            },
            {
                "scene": "village_dadi_room",
                "cast": "hero_and_other",
                "shot": "two_shot",
                "prompt": "dramatic two-shot at carved wooden village door as terrified boy orange beanie olive hoodie sprints back meeting trembling elderly Dadi holding iron lamp",
                "vo": "तुम उल्टे कदम पीछे भागकर चौखट के अंदर कूदते हो — सामने असली दादी कमरा बंद करके खड़ी काँप रही हैं!",
                "subtitle": "Asli Dadi toh ghar ke andar thin!",
                "tone": "panic",
                "camera": "pan_right",
                "sfx": "slam",
                "hud": {},
                "protagonist": {"pose": "standing", "expr": "terrified"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.08,
            },
            {
                "scene": "cliffhanger_end",
                "cast": "scene_only",
                "shot": "wide_establishing",
                "prompt": "eerie wide comic shot from inside open wooden door looking out at foggy courtyard well rope slowly snapping tight while chalk handprints climb steps",
                "vo": "तभी बाहर आँगन में रस्सी खुद ब खुद खुलती है — चौखट पर पीतल का लोटा लुढ़क आया, अब गेट पर कुंडी लगाओगे या लालटेन बुझाओगे?",
                "subtitle": "Kundi lagaoge ya batti bujhaoge?",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"cliffhanger": "KUNDI YA LALTEEN?"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
    {
        "id": "haunted-pine-forest-job-rules-part-1",
        "series_id": "haunted-pine-forest-job-rules",
        "part": 1,
        "genre": "haunted_job_rules",
        "format": "short",
        "topic": "Fictional pine-forest night ranger shift — 3 rules and a family call that comes from the wrong side of the locked gate",
        "open_mysteries": [
            "Why did camera #3 outside the pine cabin show someone wearing your orange beanie standing on the misty road?",
            "Who wrote Rule #4 in red marker underneath the dusty timber desk drawer?",
        ],
        "thumb_prompt": "rule of thirds 2d thick-ink horror comic thumbnail, wooden pine forest watchtower CCTV screen glowing green on left showing tall dark silhouette in mist, terrified round pale cartoon guard orange beanie olive hoodie right, charcoal ink linework, zero text",
        "hooks": [
            "Jungle ke is wooden cabin mein teen niyam hain — aur ek awaaz unmein likhi hi nahi thi.",
            "Raat 2 baje CCTV camera teen par tum khud cabin ke bahar khade dikho, toh kundi kyun mat kholna?",
            "Is haunted forest ranger shift mein pichhle teeno guards subah tak gayab kyun ho gaye?",
            "Jungle checkpost par agar koi tumhara naam lekar madad maange, toh pehle yeh do kaam zaroor check karna!",
            "Duty sheet par teen rules likhe the — par raat 1:40 par drawer ke neeche chautha rule kisne likha?",
        ],
        "titles": [
            ("Night Forest Ranger Job: Never Break Rule #3", "RULE #3 TOOTA"),
            ("Haunted Jungle Job: CCTV Par Kaun Tha?", "MAT KHOLNA"),
            ("Haunted Pine Forest Night Shift Rules", "NIYAM NO. 2"),
            ("Cabin CCTV Mein Bahar Meri Shakal Kaise Dikhi?", "BAHAR KAUN?"),
            ("Haunted Jungle Cabin Mein 2 AM Ka Asli Khatra", "YEH KAISE"),
        ],
        "beats": [
            {
                "scene": "forest_cabin_cctv",
                "cast": "other_character",
                "shot": "wide_establishing",
                "prompt": "old timber forest checkpost cabin interior with glowing 4-grid monochrome CCTV monitor, older mustachioed forest supervisor handing laminated rule sheet",
                "vo": "पैंतीस हज़ार प्रति रात की इस जंगल चेकपोस्ट जॉब में पुराना रेंजर जाते वक्त सिर्फ तीन नियम थमा कर चला गया।",
                "subtitle": "Jungle night shift — 3 rules!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "tick",
                "hud": {"clock": "01:15"},
                "protagonist": {"pose": "standing", "expr": "calm"},
                "threat": None,
                "pause_after": 0.04,
            },
            {
                "scene": "clipboard_note",
                "cast": "scene_only",
                "shot": "top_down",
                "prompt": "top-down wooden desk under green desk lamp showing handwritten night duty rules notepad beside brass bell and radio handset, no people",
                "vo": "नियम एक — रात दो से चार के बीच दरवाज़ा बंद रहेगा। नियम दो — रेडियो बंद हो जाए तो खिड़की का पर्दा मत हटाना।",
                "subtitle": "Rule 1 & 2: Parda kabhi mat hatana!",
                "tone": "normal",
                "camera": "pulse",
                "sfx": "buzz",
                "hud": {"note_title": "FOREST SHIFT RULES", "note_lines": ["1. Keep door bolted 2-4 AM", "2. Never open curtain if radio dies", "3. Ignore anyone calling your name"]},
                "protagonist": {"pose": "reading", "expr": "nervous"},
                "threat": None,
                "pause_after": 0.04,
            },
            {
                "scene": "forest_cabin_cctv",
                "cast": "hero",
                "shot": "over_shoulder",
                "prompt": "over-shoulder shot of 2d cartoon boy orange beanie olive hoodie leaning closely at glowing green CCTV monitor showing tall shadow near pine road gate",
                "vo": "ठीक दो बजकर दस मिनट पर रेडियो में तेज़ सीटी बजती है — और कैमरा नंबर तीन की स्क्रीन पर घने कोहरे में कोई हिलता है।",
                "subtitle": "02:10 AM — Radio dies, Cam 3 moves!",
                "tone": "dread",
                "camera": "zoom_in",
                "sfx": "heartbeat",
                "hud": {"clock": "02:10"},
                "protagonist": {"pose": "crouch", "expr": "nervous"},
                "threat": {"kind": "shadow_far"},
                "pause_after": 0.06,
            },
            {
                "scene": "mountain_fog_trail",
                "cast": "other_character",
                "shot": "low_angle",
                "prompt": "low-angle eerie monochrome pine trail outside frosted cabin glass window where gaunt tall shadow figure in hooded coat slowly raises lantern",
                "vo": "तुम्हारे हाथ काँपते हैं — बाहर से बिल्कुल तुम्हारे दोस्त जैसी घबराई आवाज़ आती है, जल्दी खोलो, मेरी कार खराब हो गई है!",
                "subtitle": "Bahar dost ki aawaz madad maang rahi!",
                "tone": "whisper",
                "camera": "zoom_in",
                "sfx": "riser",
                "hud": {},
                "protagonist": {"pose": "hiding", "expr": "sweat"},
                "threat": {"kind": "entity_near"},
                "pause_after": 0.28,
            },
            {
                "scene": "face_closeup_fear",
                "cast": "hero",
                "shot": "extreme_closeup",
                "prompt": "extreme close-up terrified 2d cartoon boy eyes wide in red emergency cabin strobe light staring at frosted window glass",
                "vo": "पर तभी तुम्हारी नज़र सीसीटीवी ज़ूम पर जाती है — बाहर खड़े उस शख्स के पीछे कोई परछाई ही नहीं है, और मुँह तक खिंची मुस्कान है!",
                "subtitle": "CCTV par uski parchhaai hi nahi!",
                "tone": "shout",
                "camera": "shake",
                "jumpscare": True,
                "sfx": "sting",
                "hud": {"clock": "02:14"},
                "protagonist": {"pose": "terrified", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.14,
            },
            {
                "scene": "cliffhanger_end",
                "cast": "scene_only",
                "shot": "wide_establishing",
                "prompt": "wide eerie pine checkpost interior as steel door handle begins rattling violently from outside while hidden Rule 4 card slides from desk edge",
                "vo": "अचानक हैंडल तेज़ी से हिलता है और मेज़ के नीचे से चौथा लाल कार्ड सरकता है — लाइट बंद करोगे या सरकती खिड़की लॉक करोगे?",
                "subtitle": "Rule #4 nikla! Light off ya lock window?",
                "tone": "shout",
                "camera": "pulse",
                "sfx": "sting",
                "hud": {"cliffhanger": "RULE 4: LIGHTS OR WINDOW?"},
                "protagonist": {"pose": "looking_back", "expr": "terrified"},
                "threat": {"kind": "entity_close"},
                "pause_after": 0.65,
            },
        ],
    },
]

_REALISTIC_SURVIVAL_TOPICS: list[dict[str, str]] = [
    {"genre": "true_incident_horror", "topic": "Bhangarh Fort (Alwar, Rajasthan) — Backstory: 17th-century tantrik curse & ASI sunset ban; Incident: a solo traveler stays past 6:15 PM near Someshwar Temple and hears his mother's voice from an empty stone balcony"},
    {"genre": "village_folklore_prohibition", "topic": "Midnight Highway Tapri Loop — 1:18 AM Par Ek Hi Chai Ki Dukaan 3 Baar Kyun Aayi Jabki GPS Seedha Dikha Raha Tha? (Belief + Domestic + Prohibition)"},
    {"genre": "locked_building_entity", "topic": "Shaadi Ki Raat 6 Saal Se Laapata Rishtedaar Ka Voice Note — 'Main Gate Pe Hoon, Akeli Aana' Par Ghar Ke Bahar Koi Nahi Tha (Belief + Domestic + Prohibition)"},
    {"genre": "locked_building_entity", "topic": "Purani Chhat Par 3 Baje Sookhte Kapde — Daadi Ne Raat Ko Chhat Pe Jaane Se Kyun Roka Jabki Upar Koi Nahi Rehta? (Belief + Domestic + Prohibition)"},
    {"genre": "night_commute_horror", "topic": "Aakhri Night Bus Seat No. 13 — Conductor Ne Ticket Kisi Aur Ke Naam Pe Kyun Kaata Jabki Bus Poori Khaali Thi? (Belief + Domestic + Prohibition)"},
    {"genre": "true_incident_horror", "topic": "Kuldhara Village (Jaisalmer, Rajasthan) — Backstory: 84 Paliwal villages vanished overnight leaving a curse; Incident: a road-trip driver's car stalls at dusk and fresh footprints circle the sand around his tyres"},
    {"genre": "village_folklore_prohibition", "topic": "Pahaadon Ka Bhoot & Naam Pukarne Wali Awaaz — Nani Ki Kashmere Shawl Aur Raat 12 Baje Peeche Mudne Ki Manaahi (Belief + Domestic + Prohibition)"},
    {"genre": "true_incident_horror", "topic": "Dow Hill (Kurseong, West Bengal) — Backstory: Victoria Boys School & Death Road forest whispers; Incident: a late trekker follows a red lantern through the pine mist only to find his own phone recording a second breath"},
    {"genre": "locked_building_entity", "topic": "Hostel Wing B Room 204 — Warden Ne Raat 2 Baje Kundi Kholne Se Mana Kiya Jabki Bahar Tumhare Dost Ki Awaaz Thi (Belief + Domestic + Prohibition)"},
    {"genre": "true_incident_horror", "topic": "Begunkodor Railway Station (Purulia, West Bengal) — Backstory: closed for 42 years after the stationmaster's sighting on the tracks; Incident: a night traveler checks the dark platform log and sees tomorrow's train time already signed"},
    {"genre": "true_incident_horror", "topic": "Dumas Beach (Surat, Gujarat) — Backstory: black-sand Arabian Sea shore once used as a cremation ground; Incident: a late tea-stall worker hears footsteps beside him in the wet sand with no second shadow"},
    {"genre": "true_incident_horror", "topic": "Shaniwarwada Fort (Pune, Maharashtra) — Backstory: full-moon Peshwa palace legend of a young prince's final cry; Incident: a heritage guard doing his 1:00 AM round hears footsteps racing up the closed courtyard stairs"},
    {"genre": "true_incident_horror", "topic": "Agrasen ki Baoli (New Delhi) — Backstory: 108 stone steps & dark water pull at dusk; Incident: a student descending for photos hears his name echoed from the bottom step where nobody is standing"},
    {"genre": "true_incident_horror", "topic": "Barog Tunnel No. 33 (Shimla, Himachal Pradesh) — Backstory: Colonel Barog's unfinished Kalka-Shimla tunnel legend; Incident: a rail maintenance worker hears a friendly whistle inside the damp 1-km bore when the line is closed"},
    {"genre": "true_incident_horror", "topic": "Ranchi-Jamshedpur Highway (NH-33, Jharkhand) — Backstory: forested ghat corridor famous in local folklore for a white-clad figure near the accident black-spot temple; Incident: a group of friends driving at 1:45 AM sees their headlights flicker off as someone stands at the empty bend"},
    {"genre": "true_incident_horror", "topic": "Delhi-Jaipur Highway (NH-48 Bhangarh-Shahpura Stretch) — Backstory: late-night desert highway folklore of phantom hitchhikers near closed dhabas; Incident: a carpool group picks up a silent passenger at a dark milestone who vanishes before the toll plaza"},
    {"genre": "true_incident_horror", "topic": "Satyamangalam Forest Highway (NH-948, Tamil Nadu-Karnataka) — Backstory: dense midnight wildlife corridor haunted by lantern-carrying traveler legends; Incident: a family car's GPS loops back to the exact same milestone three times at 2:10 AM"},
    {"genre": "true_incident_horror", "topic": "Kasara Ghat Highway (NH-3, Maharashtra) — Backstory: fog-choked Sahyadri ghat bends where night drivers report a figure waving in heavy mist; Incident: a late-night cab group slows for a drenched passenger who is already visible in the rearview mirror"},
    {"genre": "true_incident_horror", "topic": "Marve-Madh Island Road (Mumbai, Maharashtra) — Backstory: narrow coastal mangrove stretch linked to the famous bridal folklore after midnight; Incident: two friends driving home at 1:30 AM hear bangle knocks on the car glass on an empty road"},
    {"genre": "true_incident_horror", "topic": "East Coast Road / ECR (Chennai-Pondicherry, Tamil Nadu) — Backstory: dark coastal highway folklore of sudden sea-mist and a figure crossing near deserted beach bends; Incident: a midnight road-trip group brakes hard for a shadow and finds wet footprints on the rear bumper"},
]


def _pick_daily_grounded_topic(
    genre: str | None = None,
    playbook: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Select a non-repeating topic from available public trend signals and grounded fictional premises."""
    # pyrefly: ignore[unknown-name]
    cfg = load_config()
    hist_path = ROOT_DIR / cfg["paths"]["analytics_dir"] / "published_horror_topics.json"
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    recent: list[str] = []
    if hist_path.exists():
        try:
            recent = list(json.loads(hist_path.read_text(encoding="utf-8")))
        except Exception:
            recent = []

    recent_low = {r.lower() for r in recent}
    researched = list((playbook or {}).get("researched_topic_pool") or [])
    combined: list[dict[str, str]] = []
    seen_topics: set[str] = set()
    for item in researched + _REALISTIC_SURVIVAL_TOPICS:
        t = str(item.get("topic") or "").strip()
        g = str(item.get("genre") or "village_folklore_prohibition").strip()
        t_low = t.lower()
        if (
            t
            and t_low not in seen_topics
            and not editorial.REJECTED.search(t)
            and "bhangarh" not in t_low
            and "भानगढ़" not in t
            and "teesri dastak" not in t_low
            and "sheeshe ka sach" not in t_low
            and "35k" not in t_low
            and "jungle job" not in t_low
            and "forest ranger" not in t_low
            and "pine forest" not in t_low
            and "pine-forest" not in t_low
        ):
            seen_topics.add(t_low)
            combined.append({"genre": g, "topic": t, "source": str(item.get("source", "curated"))})

    pool = [item for item in combined if (not genre or item["genre"] == genre)]
    if not pool:
        pool = combined
    fresh = [item for item in pool if item["topic"].lower() not in recent_low]
    if not fresh:
        fresh = [item for item in combined if item["topic"].lower() not in recent_low]
    chosen = fresh[0] if fresh else pool[len(recent) % len(pool)]

    recent.append(chosen["topic"])
    hist_path.write_text(json.dumps(recent[-35:], indent=2, ensure_ascii=False), encoding="utf-8")
    return chosen["genre"], chosen["topic"]


_RETIRED_SERIES_IDS = {
    "midnight-chakwa-bypass",
    "midnight-chakwa-bypass-part-2",
    "day-1-quarantine-flat-lockdown",
    "apartment-quarantine-outbreak-day1",
    "bhangarh-fort-6pm-curse",
    "bhangarh-6pm-incident",
    "teesri-dastak-217",
    "teesri-dastak-217-part-1",
    "sheeshe-ka-sach-3d",
    "purani-chhat-par-3-baje-sookhte-kapde",
    "haunted-pine-forest-job-rules",
    "haunted-pine-forest-job-rules-part-1",
    "haunted-lighthouse-cyclone-shift",
    "lift-floor-14-anomaly",
    "last-metro-1152",
    "tara-talkies-night-show",
    "rahasyami-kuan-dadi-rule",
    "gaon-ka-rahasyami-kuan",
    "gaon-ka-rahaysami-kuan",
    "zombie-platform",
    "zombie-mela",
}


def eligible_sequel(insights: dict[str, Any], fmt: str = "short", series_id: str | None = None) -> dict[str, Any] | None:
    """Only a viewer request on the exact published original can unlock one Part 2."""
    for field, env in (("run_id", "GITHUB_RUN_ID"), ("run_attempt", "GITHUB_RUN_ATTEMPT")):
        if os.getenv(env) and insights.get(field) != os.environ[env]:
            return None  # The monitor failed or the cache is from another run.
    evidence = {}
    for row in insights.get("part_two_requests") or []:
        if not isinstance(row, dict) or not row.get("video_id") or not row.get("comment_id"):
            continue
        try:
            views = int(row.get("views") or 0)
        except (ValueError, TypeError):
            continue
        if views >= MIN_VIEWS:
            evidence[row["video_id"]] = views
    if not evidence:
        return None
    matches = []
    for path in sorted((ROOT_DIR / "output" / "series").glob("*/series_state.json")):
        sid = path.parent.name
        if sid in _RETIRED_SERIES_IDS or (series_id and sid != series_id):
            continue
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(state, dict) or state.get("completed") or state.get("arc") or state.get("latest_part") != 1:
            continue
        if editorial.REJECTED.search(json.dumps(state, ensure_ascii=False)):
            continue
        episodes = state.get("episodes") or []
        if len(episodes) != 1 or not isinstance(episodes[0], dict):
            continue
        first = episodes[0]
        video_id = first.get("youtube_video_id")
        if first.get("part") != 1 or first.get("format", "short") != fmt or video_id not in evidence:
            continue
        matches.append((evidence[video_id], {
            "mode": "auto_sequel", "part": 2, "series_id": sid, "video_id": video_id,
            "genre": state.get("genre"), "topic": f"{first.get('title', sid)} — viewer-requested conclusion",
            "reason": f"Part 2 requested on the original upload with {evidence[video_id]} views",
        }))
    return max(matches, key=lambda item: item[0])[1] if matches else None


def select_next_story_plan(
    fmt: str = "short",
    genre: str | None = None,
) -> dict[str, Any]:
    """Select a verified sequel or a fresh standalone when there is no dated script."""
    intel = _load_studio_intelligence()
    insights = intel.get("insights") or {}
    playbook = intel.get("playbook") or {}
    winning = insights.get("winning_pattern") or {}
    sequel = eligible_sequel(insights, fmt)
    if sequel:
        return sequel

    # 2. Fresh grounded-fiction topic informed by public topic signals and channel feedback
    hot_sg = ((playbook.get("hot_subgenres") or [[winning.get("winning_subgenre") or "village_folklore_prohibition"]])[0][0])
    chosen_genre = genre or hot_sg or winning.get("winning_subgenre")
    top_ex = (playbook.get("viral_examples_analyzed") or [None])[0]
    picked_genre, picked_topic = _pick_daily_grounded_topic(genre=chosen_genre, playbook=playbook)
    trend_note = ""
    if top_ex and top_ex.get("title"):
        trend_note = f" (broad topic signal: {top_ex.get('subgenre', picked_genre)}; title pattern: {top_ex.get('inferred_hook_formula', 'unclassified')}; do not reuse the example's title or plot)"
    return {
        "mode": "trend_grounded_new",
        "reason": f"Selected original grounded-fiction topic ({picked_genre}); trend source status is recorded separately",
        "series_id": None,
        "part": 1,
        "genre": picked_genre,
        "topic": f"{picked_topic}{trend_note}",
    }


def _series_state_path(series_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in series_id.lower()).strip("-") or "default-series"
    return ROOT_DIR / "output" / "series" / safe / "series_state.json"


def _load_studio_intelligence() -> dict[str, Any]:
    """Load latest viral playbook, 21 hook formulas, and own-channel winner pattern for feedback-driven scripting."""
    # pyrefly: ignore[unknown-name]
    cfg = load_config()
    playbook_path = ROOT_DIR / cfg["paths"]["viral_cache"] / "viral_playbook.json"
    insights_path = ROOT_DIR / cfg["paths"]["analytics_dir"] / "channel_insights.json"
    hooks_path = YT_TOOLS_DIR / "hooks.json"

    playbook: dict[str, Any] = {}
    insights: dict[str, Any] = {}
    hook_formulas: list[dict[str, Any]] = []
    for p, target in ((playbook_path, "playbook"), (insights_path, "insights")):
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if target == "playbook":
                    playbook = data
                else:
                    insights = data
            except Exception:
                pass
    if hooks_path.exists():
        try:
            hook_formulas = json.loads(hooks_path.read_text(encoding="utf-8")).get("hooks", [])
        except Exception:
            pass
    return {"playbook": playbook, "insights": insights, "hook_formulas": hook_formulas}


def load_series_state(series_id: str | None) -> dict[str, Any] | None:
    if not series_id:
        return None
    p = _series_state_path(series_id)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
    return None


def save_series_state(series_id: str | None, story: dict[str, Any], pkg: dict[str, Any]) -> None:
    if not series_id:
        return
    p = _series_state_path(series_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    prev = load_series_state(series_id) or {"series_id": series_id, "episodes": []}
    episodes = [e for e in prev.get("episodes", []) if e.get("part") != pkg["part"]]
    beats = story.get("beats") or pkg.get("beats") or []
    recap_lines = " | ".join(str(b.get("subtitle") or "") for b in beats[-3:] if b.get("subtitle"))
    episodes.append({
        "part": pkg["part"],
        "story_id": pkg["id"],
        "youtube_video_id": pkg.get("youtube_video_id"),
        "format": pkg.get("format", "short"),
        "title": pkg["winning_package"]["title"],
        "next_part_hook": story.get("next_part_hook") or pkg.get("next_part_hook", ""),
        "open_mysteries": story.get("open_mysteries", []),
        "beat_recap": recap_lines,
    })
    episodes.sort(key=lambda e: int(e.get("part", 1)))
    cliffhanger = beats[-1] if beats else {}
    if len(beats) > 1 and cliffhanger.get("directed"):
        cliffhanger = beats[-2]
    prev_bible = prev.get("story_bible") or {}
    story_bible = {
        "belief": story.get("belief") or prev_bible.get("belief", ""),
        "domestic_reference": story.get("domestic_reference") or prev_bible.get("domestic_reference", ""),
        "prohibition": story.get("prohibition") or prev_bible.get("prohibition", ""),
        "setting": story.get("setting") or (pkg.get("story_bible") or {}).get("setting") or story.get("topic") or prev_bible.get("setting", ""),
        "cast_bible": pkg.get("cast_bible") or prev_bible.get("cast_bible", {}),
    }
    state = {
        "series_id": series_id,
        "genre": pkg["genre"],
        "latest_part": pkg["part"],
        "arc": pkg.get("arc"),
        "completed": bool(prev.get("completed")) or int(pkg["part"]) >= (
            len(pkg["arc"]["outline"]) if pkg.get("arc") else 2
        ),
        "last_cliffhanger": cliffhanger.get("vo", ""),
        "open_mysteries": story.get("open_mysteries", []),
        "story_bible": story_bible,
        "episodes": episodes,
    }
    p.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _cloudflare_llama_story(prompt: str, field: str = "beats") -> dict[str, Any] | None:
    """Fallback story JSON generator via Cloudflare Workers AI Llama-3.3-70B (supports primary + backup account)."""
    try:
        from .visual_generator import _cloudflare_credential_pairs, _discover_cloudflare_account_id
        import requests

        pairs = _cloudflare_credential_pairs()
        if not pairs:
            return None
        model_id = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
        for acct, tok in pairs:
            for attempt in range(2):
                url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model_id}"
                resp = requests.post(
                    url,
                    headers={"Authorization": f"Bearer {tok}"},
                    json={
                        "messages": [
                            {"role": "system", "content": "Return ONLY a valid JSON object matching the exact schema requested. No markdown fences."},
                            {"role": "user", "content": prompt},
                        ],
                        "max_tokens": 6000 if field == "beats" else 2500,
                    },
                    timeout=90,
                )
                if resp.status_code == 404 and "7003" in resp.text and attempt == 0:
                    disc = _discover_cloudflare_account_id(tok)
                    if disc:
                        acct = disc
                        continue
                if resp.status_code != 200:
                    print(f"[story_engine] Cloudflare Llama ({acct[:6]}...) HTTP {resp.status_code}: {resp.text[:160]}")
                    break
                raw = str(((resp.json().get("result") or {}).get("response")) or "").strip()
                if raw.startswith("```"):
                    raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
                if not raw.startswith("{") and "{" in raw and "}" in raw:
                    raw = raw[raw.find("{") : raw.rfind("}") + 1]
                data = json.loads(raw)
                if isinstance(data, dict) and isinstance(data.get(field), list) and data[field]:
                    print("[story_engine] Generated draft via Cloudflare Llama-3.3-70B fallback.")
                    return data
                break
    except Exception as exc:
        print(f"[story_engine] Cloudflare Llama fallback failed: {exc}")
    return None


def _gemini_story(
    topic: str,
    fmt: str,
    genre: str,
    series_id: str | None = None,
    part: int = 1,
    series_state: dict[str, Any] | None = None,
    arc: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    prompt = ""
    try:
        # pyrefly: ignore[missing-import]
        from google import genai
        # pyrefly: ignore[missing-import]
        from google.genai import types
        voice_md = load_voice_profile()
        intel = _load_studio_intelligence()
        playbook = intel.get("playbook") or {}
        insights = intel.get("insights") or {}
        hook_formulas = intel.get("hook_formulas") or []

        viral_notes = []
        for ex in (playbook.get("viral_examples_analyzed") or [])[:3]:
            viral_notes.append(
                f"- Observed public listing: \"{ex.get('title')}\" ({ex.get('views', 0):,} views; source={ex.get('url', 'unknown')}) | title pattern={ex.get('inferred_hook_formula')} | possible structure={ex.get('story_structure')}"
            )
        patterns_path = ROOT_DIR / "config" / "viral_story_patterns.json"
        if patterns_path.exists():
            try:
                vp = json.loads(patterns_path.read_text(encoding="utf-8"))
                for step_rule in vp.get("mandatory_daily_story_blueprint") or []:
                    viral_notes.append(f"- LEARNED RETENTION LAW: {step_rule}")
                for out_row in (vp.get("top_analyzed_outliers") or [])[:4]:
                    viral_notes.append(
                        f"- Top outlier pattern ({out_row.get('channel')}, {out_row.get('multiple_over_median')}x median, {out_row.get('archetype')}): {out_row.get('why_it_worked')}"
                    )
            except (OSError, ValueError):
                pass
        channel_notes = ""
        if insights.get("winning_pattern"):
            wp = insights["winning_pattern"]
            channel_notes = (
                f"\nYOUR CHANNEL PROVEN WINNER PATTERN (Replicate structure with an original plot):\n"
                f"- Top Format/Subgenre: {wp.get('winning_format')} / {wp.get('winning_subgenre')}\n"
                "- Audience data shows Indian Horror Mystery (familiar Indian home/village/highway/hostel/wedding setting + folklore/prohibition + concrete numbers/time) wins 3x-24x more views than generic tropes.\n"
                "- HAUNTED-PLACE STORY STRUCTURE (for standalone Indian horror place stories): Beats 0-3 MUST give the place's haunting backstory (why it is haunted / famous curse or rule); Beats 4-11 MUST follow a specific person's chilling night incident at that exact place with escalating physical clues and a twist + 1-question debate.\n"
                "- Engagement rule: open with an impossible contradiction in 0-3s, drop a new physical clue every 2 beats, and end on a chilling twist + 1-question debate.\n"
                "- Use the genre as inspiration. Follow only the episode instructions in this brief.\n"
            )
        formulas_block = "\n".join(f"- {hf['name']}: {hf['shape']}" for hf in hook_formulas[:21])

        beat_count = 12 if fmt == "short" else 48
        continuity_block = ""
        if part > 1 and series_state:
            bible = series_state.get("story_bible") or {}
            prev_eps = series_state.get("episodes") or []
            last_recap = prev_eps[-1].get("beat_recap", "") if prev_eps else ""
            prev_title = prev_eps[-1].get("title", "") if prev_eps else ""
            continuity_block = (
                f"\nMANDATORY PART-{part - 1} -> PART-{part} LINKED CONTINUITY (NEVER START AN UNRELATED NEW STORY!):\n"
                f"- Previous Episode: '{prev_title}'\n"
                f"- Exact Setting & Props (MUST STAY IDENTICAL): {bible.get('setting') or topic}\n"
                f"- Keep these exact cartoon character keys, designs and wardrobes: {bible.get('cast_bible', {})}\n"
                f"- Pre-Existing Belief: {bible.get('belief', 'Continue Part 1 belief')}\n"
                f"- Domestic Reference: {bible.get('domestic_reference', 'Continue same home/family/commute anchor')}\n"
                f"- Prohibition Rule: {bible.get('prohibition', 'Same strict rule from Part 1')}\n"
                f"- Final Scenes Recap: {last_recap}\n"
                f"- Exact Cliffhanger Where Part {part - 1} Ended: {series_state.get('last_cliffhanger')}\n"
                f"- Open Mysteries To Solve/Escalate Now: {series_state.get('open_mysteries')}\n"
                "- Start at the previous final action. Recap through the immediate danger in the first three seconds, without a generic recap introduction."
            )
        if part == 1 and not arc and (os.getenv("REQUIRE_3D", "0") == "1" or os.getenv("YT_3D_RENDER", "0") == "1"):
            assignment = (
                "new 3D horror story opener (no fake episode number in title yet) with a BREATHLESS CLIFFHANGER ending "
                "designed so viewers demand Part 2 in the comments! Keep the core mystery unsolved at the final second "
                "with a sharp reveal/betrayal, and end beats[-1] with this exact comment CTA so our sequel detector "
                "recognizes genuine demand: 'Part 2 chahiye? Comment mein Part 2 chahiye likho.' "
                "(in Devanagari vo: 'पार्ट टू चाहिए? कमेंट में पार्ट टू चाहिए लिखो।'). Never ask for a custom code word."
            )
        else:
            assignment = "standalone, no episode labels" if part == 1 else "viewer-requested Part 2 finale"
        if arc:
            cliffhanger_rule = (
                "CRITICAL THRILLER CLIFFHANGER: This is Part {0} of 3 — DO NOT resolve the main threat! "
                "Plant subtle physical clues that pay off later, and make beats[-1] freeze mid-danger / mid-betrayal / mid-reveal "
                "(e.g., wrong face behind the door, impossible phone evidence, countdown hitting zero) so anyone watching MUST watch the next part! "
                "Put a crisp 3-4 word ALL-CAPS Hinglish teaser in beats[-1]['hud']['cliffhanger'] (NO 'Part 2'/'next part' meta words inside vo/subtitle!)."
            ).format(part) if part < 3 else (
                "SERIES FINALE (Part 3 of 3): Resolve the overarching mystery cleanly by paying off every clue planted in Parts 1 & 2."
            )
            assignment = (f"planned chapter {part} of 3. Cover ONLY this chapter: {arc['outline'][part-1]}. "
                          "Keep the cast, rule and setting consistent. Pay off a clue now. "
                          f"{cliffhanger_rule} "
                          "Leave all numbering and series branding to the editor, "
                          f"including in titles. Keep chapter titles within {60 - len(arc['name']) - len(' |  Part 1')} characters.")
        prompt = f"""You are an Indian late-night 3D animated survival-horror showrunner writing high-retention, logical, 100% Advertiser-Friendly (Green $) cinematic 3D Reels/Shorts.
Follow this exact channel voice profile:
{voice_md[:2400]}

Task: Create a 100% ORIGINAL {fmt.upper()} 3D horror story — {assignment} (series: {series_id or 'auto'}, genre: {genre}, topic/angle: {topic}).
Write in the viral 3D Hindi horror style (cinematic moody lighting, mirror/doppelganger `aaina`, locked door `chaukhat`, fog-filled `gali`, `peepal`, `haveli`, `rasoi`, glowing `lantern`/`diya`, `sandook`, `chappal`, and multi-character spoken dialogue with speaker changes every 1-2 beats).
Use grounded Indian daily-life details, real physical constraints, and researched folklore as inspiration. Do not invent a real witness, date, quote, incident, statistic, or historical claim. Unless a verifiable source URL and factual notes are supplied in the topic, label the story as fictional and describe its basis only as a location, custom, or folklore inspiration. Never call it a true/sachchi incident.{continuity_block}{channel_notes}

CORE 3-PART HORROR FORMULA (REQUIRED IN EVERY STORY):
1. PRE-EXISTING BELIEF — Start from a superstition, elder warning, or common night rule Indian audiences already believe (e.g., raat 1 baje peeche se naam pukaarne par mudna mat, amavas ki chaukhat, chhat par sookhe kapde/jooton ki manaahi, bypass par garm chai).
2. DOMESTIC REFERENCE — Root the hero in everyday Indian home/family life (maa ka call/voice note, kitchen ki chai, papa ki bike, society guard kaka, chhat ki tanki, nani ke ghar ka kamra) so viewers immediately think "yeh mere ghar/raaste par bhi ho sakta hai!".
3. PROHIBITION — State 1 crisp rule early and make its danger follow from evidence. Escalate with varied suspense and at least one memorable scare, then pay off the setup with a fair twist. Resolve this chapter's central question. Avoid release promises.
4. INDIAN HAUNTED-PLACE BACKSTORY -> PERSONAL INCIDENT (MANDATORY WHEN TOPIC NAMES A HAUNTED PLACE):
   - NEVER replace the named Indian place from `topic` with a generic word like "लोकल स्टेशन" or "पुरानी जगह" — explicitly name the real Indian place (e.g. बेगुनकोदोर / Begunkodor, भानगढ़ / Bhangarh, कुलधरा / Kuldhara, डाउ हिल / Dow Hill, डुमस बीच / Dumas Beach) in Beat 0-2 AND in `titles`/`hooks`!
   - BEATS 0-3 (BACKSTORY): Open by telling WHY that place is haunted (its famous folklore, curse, or shutdown history) in crisp, gripping lines.
   - BEATS 4-{beat_count - 1} (PERSONAL INCIDENT): Transition directly into one person's night incident at that exact place, escalating physical clues and ending on a fair twist + 1-question debate.

TREND SIGNALS (public listing observations; not evidence that a video went viral or why):
{chr(10).join(viral_notes) if viral_notes else '- No current public trend observations available. Write a strong original premise without claiming it is trending.'}
Use only broad audience-interest signals (topic, format, curiosity gap). Do not reuse titles, names, plot beats, or claim a format guarantees views. Make the specific mystery and resolution original.

21 PROVEN YOUTUBE HOOK FORMULAS (Choose the 5 best distinct shapes below for `"hooks"`):
{formulas_block}

STRICT RETENTION, SCENE DIVERSITY, CAST VARIETY & LANGUAGE SPLIT RULES:
1. REAL-LIFE LOGIC — Zero nonsensical random teleportation. Every clue obeys physical or folklore-rule logic.
2. 3D CINEMATIC SCENE, PROP & MULTI-CHARACTER DIVERSITY (CRITICAL!):
   - Design every beat strictly for our REAL 3D Three.js engine so EVERY mentioned location and object actually renders on screen!
   - Allowed 3D sets (`"scene"`): `toll` (highway/ghat/toll booth + car + barrier), `station` (railway platform/tunnel/metro), `baoli` (well/stepwell/kuan/water), `kamra` (room/mirror/bed), `chaukhat` (door/gate/threshold), `gali` (foggy lane/street), `peepal` (forest/tree/hill), `haveli` (fort/corridor/temple), `rasoi` (kitchen/chulha).
   - Allowed 3D props (`"prop"`): `car`, `phone`, `ghadi`, `chai`, `aaina`, `lantern`, `diya`, `sandook`, `matka`, `chappal`, `khat`, `roti`. Never narrate a key location/vehicle/object that has no 3D set or prop!
   - Assign `"speaker"` on EVERY beat from (`narr`, `beta`, `beti`, `maa`, `dadi`, `chacha`, `bhoot_aurat`) so the 3D Reel plays with distinct multi-character Gemini 3.8 TTS voices.
   - Stage the first visible character right inside the 0-3s hook action with clear prop interaction and depth framing.
   - NEVER repeat the exact same camera framing or static pose in back-to-back beats!
   - Across all {beat_count} beats, rotate between `"cast": "hero"`, `"cast": "other_character"`, `"cast": "hero_and_other"`, and `"cast": "scene_only"` when the plot supports it.
   - Alternate `"shot"` across beats: `"wide_establishing"`, `"over_shoulder"`, `"low_angle"`, `"extreme_closeup"`, `"top_down"`, `"two_shot"`.
3. RETENTION THROUGH CAUSE AND EFFECT (short: 50-80 seconds; long: 4-6 minutes):
   - Short format: exactly 12 beats and 95-130 spoken words total (tight 40-55s Reel for max retention & replay). Long format: exactly 48 beats and 550-850 spoken words total. Aim for a natural pace around 2.3 Hindi words/second.
   - Open with two short spoken lines. When `genre` is `true_incident_horror` (or a named Indian haunted place), open Beats 0-1 directly with the place's real name + sunset ban/curse hook and use Beats 0-3 for its famous folklore backstory before transitioning to the personal incident in Beats 4-11; otherwise start with a concrete personal event. Follow with the consequence, impossible detail or choice. Show each line in its own shot.
     Write hooks[0] as the exact Roman Hindi of these two spoken lines together. Split it across
     the first two subtitles, matching their Devanagari narration. Keep the narrator's POV consistent.
     Make the title describe that same event or dilemma in natural Hindi. Distinguish a duration
     from a deadline. Never invent a number or promise an answer the story does not give.
   - Give each beat a new piece of evidence, decision, cost, or reversal. Vary the timing and visual form of scares; do not force a jump scare into the same numbered beat every episode.
   - Build a fair twist from earlier physical clues. The viewer should be able to understand it on a rewatch.
   - {"End beats[-1]['vo'] right on a breathless mid-action thriller cliffhanger/betrayal reveal forcing viewers into the next part (zero resolution yet, NO 'Part 2'/'next episode' meta words)." if (arc and part < 3) else "End cleanly with a twist payoff AND a sharp 2-4 word viewer debate question in beats[-1]['vo'] (e.g. 'दरवाज़ा खोलोगे या नहीं?' / 'कौन झूठ बोल रहा है?') that flows naturally back into beat 0 on auto-loop. No sequel promises, episode numbers or recap in standalone stories."}
   - Avoid filler recaps except at the start of a genuine sequel, where the recap must be under 4 seconds and immediately resume the prior scene.
3. LANGUAGE SPLIT RULE (CRITICAL!):
   - `"vo"` MUST be 100% pure Devanagari Hindi (देवनागरी लिपि ONLY) for fluent Hindi TTS pronunciation!
     WRONG "vo": "raat ke do baje kitchen ki meja par chai thandi ho gayi"
     RIGHT "vo": "रात के दो बजे किचन की मेज़ पर रखी चाय ठंडी हो गई।"
     Write EVERY English loanword phonetically in Devanagari (बिल्डिंग, लैच, इंटरकॉम, फ़्लैशलाइट, पीपहोल, गार्ड, जूते) and numbers in Hindi words — ZERO Roman A-Z letters inside `"vo"`! End every sentence with पूर्णविराम `।` or `?` cleanly.
   - `"hooks"`, `"titles"`, `"subtitle"`, `"comment_question"`, and `"next_part_hook"` MUST be 100% crisp ROMAN HINGLISH (Latin alphabet ONLY — ZERO Devanagari characters!) using at least 3 natural Hindi words in every hook and unmistakable Hindi words in every title. NEVER output pure-English titles like "Haunted Lab Nightmare" or pure-English hooks like "You're locked in...".
4. GREEN ($) SAFETY — Zero gore, blood/khoon, maut/death, corpse/lash, or morgue words anywhere.

Return ONLY valid JSON with keys:
- "id": clean kebab-case slug derived from the story (include "-part-{part}" when serialized)
- "series_id": "{series_id or 'auto-from-id'}"
- "part": {part}
- "episode_badge": null
- "genre": "{genre}"
- "format": "{fmt}"
- "topic": string
- "belief": concise sentence naming the Pre-Existing Belief used
- "domestic_reference": concise sentence naming the Domestic Reference used
- "prohibition": concise sentence naming the exact Prohibition rule
- "setting": exact consistent location description
- "open_mysteries": []
- "next_part_hook": ""
- "comment_question": crisp <=160-char ROMAN HINGLISH binary/1-word debate question to pin in comments (e.g. "Tumhara faisla: 1 (Andar jaoge) ya 2 (Bhaag jaoge)? Vote in comments!")
- "thumb_prompt": concise <=45-word rule-of-thirds horror comic prompt (the actual protagonist reacting on RIGHT, one unmistakable story-specific clue on LEFT, high contrast, dark lower-left space, bold ink outlines, zero text)
- "cast_bible": object mapping stable character keys to exact hair, clothing, age and prop colors. ALWAYS make the main protagonist (`hero`) the channel's signature boy (paper-white circular cartoon head, huge outlined circle eyes, zero nose, wispy white hair, orange knit beanie, olive hoodie). Every secondary character shares the exact same flat 2D thick-ink paper-white circular head and zero-nose cartoon style without wearing the orange beanie.
- "hooks": array of 5 distinct ROMAN HINGLISH opening hook sentences (ZERO Devanagari, 9-24 words each, >=3 Hindi words, no English-only hooks)
- "titles": array of 10 [title, thumb_text] pairs in ROMAN HINGLISH (headline <= 40 chars with unmistakable Hindi words, ZERO pure-English titles, thumb_text <= 3 ALL-CAPS Hinglish words with ZERO shared meaningful words from the title)
- "chapters": array of {{"title": string, "beat_start": int}} (at least 3 if format=="long", starting at beat_start 0)
- "beats": array of exactly {beat_count} rapid objects tightly SYNCED line-by-line to `"vo"` with story-specific poses, expressions, horror visuals, and varied shots. Finish the story here:
  - "scene": one of ["village_well_kuan","village_dadi_room","peepal_chudail","forest_cabin_cctv","haunted_mall","mountain_fog_trail","kala_jadu_chowk","zombie_mall_glass","wide_exterior_crowd","aisle_shelves","pillar_ambush","shutter_peek_low","shutter_breach_hand","whisper_two_shot","face_closeup_fear","phone_drop_impact","elevator_doors","hospital_corridor","metro_train","mountain_road","bunker_room","lighthouse_tower","apartment_peephole","forest_watchtower","hydro_dam_tunnel","cold_storage_lock","offshore_boat","parking_garage","phone_pov","clipboard_note","cliffhanger_end"]
  - "cast": one of ["hero","other_character","hero_and_other","scene_only"]. Use scene_only for object inserts. Only show people the viewer actually sees.
  - "characters": array of exact cast_bible keys visible now. Use [] for inserts. Exclude speakers off screen and people only remembered or heard.
  - "shot": one of ["wide_establishing","over_shoulder","low_angle","extreme_closeup","top_down","two_shot","profile","detail"]. Choose for the action.
  - "location": brief visible backdrop with exact time, light source and consistent physical landmarks for THIS shot, including flashbacks.
  - "prompt": REQUIRED unique English single cartoon frame depicting this exact Hindi vo. Name the visible subject, action, expression, prop and direction. Show the evidence before the reaction. Preserve handedness and wardrobe. Keep the reveal hidden until spoken. Never add unrelated ghosts, fog or trees. For visible zombies only use grey-green cartoon heads, vacant circle eyes, ragged everyday clothes and tilted poses.
  - "vo": Natural punchy spoken Hindi STRICTLY in pure Devanagari script (short: 10-15 words per beat; long: 11-18 words per beat; zero Roman letters, numbers in Hindi words)!
  - "subtitle": tight ROMAN HINGLISH caption (<= 7 words, ZERO Devanagari)
  - "tone": one of ["dread","whisper","normal","panic","shout"]
  - "jumpscare": optional boolean; use at most one sudden scare at the beat that best serves this story
  - "camera": one of ["zoom_in","zoom_out","pan_left","pan_right","shake","pulse"]
  - "sfx": one of ["tick","slam","buzz","heartbeat","riser","sting","breath","creak","shriek", null]
  - "speaker": ALWAYS assign the speaking character for multi-character voiceover! One of ["narr", "beta", "beti", "maa", "dadi", "chacha", "bhoot_aurat"] (include at least 2-3 speaking characters + narrator across the story)
  - "hud": dict (only add "clock", "rule", "cliffhanger", "phone_from", "phone_msgs", "note_title", "note_lines" when strictly needed on that beat)
  - "protagonist": null unless visible, otherwise {{"pose": "action just described", "expr": "emotion just described", "flashlight": bool}}
  - "threat": null or {{"kind": "shadow_far|entity_near|entity_close|horde_door|torch_far"}}
  - "pause_after": float (0.04 on fast beats, 0.28 on whisper beat right before jumpscare, 0.14 after jumpscare)
"""
        from .config import get_gemini_api_keys
        gemini_keys = get_gemini_api_keys(api_key)
        if not gemini_keys:
            return _cloudflare_llama_story(prompt)
        gemini_models = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash")
        for cur_key in gemini_keys:
            client = genai.Client(api_key=cur_key)
            for g_model in gemini_models:
                try:
                    gen_cfg = types.GenerateContentConfig(response_mime_type="application/json") if "lite" not in g_model else None
                    resp = client.models.generate_content(
                        model=g_model,
                        contents=prompt,
                        config=gen_cfg,
                    )
                    raw = (resp.text or "").strip()
                    if raw.startswith("```"):
                        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
                    if not raw.startswith("{") and "{" in raw and "}" in raw:
                        raw = raw[raw.find("{") : raw.rfind("}") + 1]
                    data = json.loads(raw)
                    beats_candidate = data.get("beats", []) if isinstance(data, dict) else []
                    candidate_words = sum(
                        len(str(b.get("vo") or "").split())
                        for b in beats_candidate
                        if isinstance(b, dict)
                    )
                    minimum_words = 95 if fmt == "short" else 525
                    if (
                        isinstance(data, dict)
                        and len(beats_candidate) == beat_count
                        and all(isinstance(b, dict) and str(b.get("vo") or "").strip() for b in beats_candidate)
                        and candidate_words >= minimum_words
                    ):
                        beats = beats_candidate
                        has_roman = any(re.search(r"[A-Za-z]{2,}", str(b.get("vo") or "")) for b in beats)
                        if has_roman:
                            try:
                                vo_list = [str(b.get("vo") or "") for b in beats]
                                fix_prompt = (
                                    "Rewrite every Hindi narration line below into fluent, natural spoken Hindi written "
                                    "100% in pure Devanagari script (देवनागरी ONLY, ZERO Latin A-Z letters). "
                                    "Transliterate all English nouns cleanly (e.g. building->बिल्डिंग, latch->लैच, curfew->कर्फ़्यू, "
                                    "kitchen->किचन, coffee/chai->चाय), fix Roman spelling mistakes (meja->मेज़, kahti->कहती, "
                                    "poori->पूरी), convert any digits to Hindi words, and end sentences naturally with '।' or '?'. "
                                    f"Return ONLY a JSON array of exactly {len(vo_list)} strings matching this input list:\n"
                                    + json.dumps(vo_list, ensure_ascii=False)
                                )
                                polish_cfg = types.GenerateContentConfig(response_mime_type="application/json") if "lite" not in g_model else None
                                fix_resp = client.models.generate_content(
                                    model=g_model,
                                    contents=fix_prompt,
                                    config=polish_cfg,
                                )
                                fix_raw = (fix_resp.text or "").strip()
                                if fix_raw.startswith("```"):
                                    fix_raw = fix_raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
                                fixed = json.loads(fix_raw)
                                if isinstance(fixed, list) and len(fixed) == len(beats):
                                    for b_item, clean_vo in zip(beats, fixed):
                                        if isinstance(clean_vo, str) and clean_vo.strip():
                                            b_item["vo"] = clean_vo.strip()
                            except Exception as fix_exc:
                                print(f"[story_engine] Devanagari VO polish skipped: {fix_exc}")
                        return data
                except Exception as inner_exc:
                    key_tag = f"{cur_key[:6]}..." if len(cur_key) >= 6 else "key"
                    print(f"[story_engine] Gemini ({g_model}, {key_tag}) failed: {inner_exc}")
    except Exception as exc:
        print(f"[story_engine] Gemini story setup error: {exc}")
    return _cloudflare_llama_story(prompt) if prompt else None


class SequelUnavailable(ValueError):
    """The requested story has no usable continuation available."""


def require_sequel_request(fmt: str, series_id: str | None, part: int, arc: dict | None = None) -> None:
    if arc:
        state = load_series_state(series_id)
        if (fmt != "short" or not series_id or series_id != arc.get("id")
                or len(arc.get("outline", [])) != 3 or part not in (1, 2, 3)
                or editorial.next_part(state) != part or (state and state.get("arc") != arc)):
            raise ValueError("Planned chapters must follow the same outline in confirmed YouTube order.")
        return
    if part == 1:
        return
    if part != 2 or not series_id or not eligible_sequel(_load_studio_intelligence()["insights"], fmt, series_id):
        raise ValueError("Part 2 requires 1,000+ YouTube views and a viewer request on the same original upload.")


def _unexpected_serialization(story: dict[str, Any], part: int) -> bool:
    # A model can ignore the prompt and write episode labels in captions or spoken lines.
    if str(story.get("part", part)) != str(part):
        return True
    public_fields = [story.get("hooks"), story.get("titles"), story.get("topic"), story.get("chapters")]
    for beat in story.get("beats") or []:
        if isinstance(beat, dict):
            public_fields.extend(beat.get(key) for key in ("vo", "subtitle", "hud"))
    text = json.dumps(public_fields, ensure_ascii=False)
    marker = (r"\b(?:part|pt|p|s1e|episode)\s*[-#]?\s*(?:[1-9]\d*|one|two|three|ii?)\b|(?:पार्ट|भाग)\s*(?:वन|टू|थ्री|एक|दो|तीन|[१२३1-9])"
              if part == 1 else r"\b(?:part|pt|p|s1e|episode)\s*[-#]?\s*(?:[3-9]|\d{2,}|three|iii)\b|(?:पार्ट|भाग)\s*(?:थ्री|तीन|३|[3-9])")
    return bool(re.search(marker + r"|\b(?:next part|next episode|to be continued|agla part|agle part)\b|अगले पार्ट|अगले भाग", text, re.I))


def _load_curated_viral_3d_series_part(topic: str | None) -> dict[str, Any] | None:
    """Load an exact scripted part from config/viral_3d_series.json (`parts` or `daily_viral_stories`)."""
    if not topic:
        return None
    slug = str(topic).strip().lower()
    cfg_path = Path(__file__).resolve().parents[2] / "config" / "viral_3d_series.json"
    if not cfg_path.exists():
        return None
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    candidates = list(data.get("daily_viral_stories") or []) + list(data.get("parts") or [])
    for part_row in candidates:
        if str(part_row.get("id") or "").lower() == slug:
            is_daily = part_row in (data.get("daily_viral_stories") or [])
            sid = str(part_row.get("series_id") or data.get("series_id") or part_row["id"])
            return {
                "id": part_row["id"],
                "series_id": sid,
                "part": int(part_row.get("part", 1)),
                "genre": str(part_row.get("genre") or data.get("genre", "locked_building_entity")),
                "topic": part_row["title"],
                "title": part_row["title"],
                "thumb": part_row["thumb"],
                "hooks": [part_row["hook"]],
                "titles": [[part_row["title"], part_row["thumb"]]],
                "comment_question": part_row.get("next_part_hook", ""),
                "beats": [
                    {
                        "vo": b["vo"],
                        "subtitle": b["subtitle"],
                        "speaker": b.get("speaker", "narr"),
                        "scene": b.get("set", "kamra"),
                        "prop": b.get("prop", ""),
                        "camera": b.get("camera", "push_in"),
                        "shot": b.get("camera", ""),
                        "tone": b.get("tone", "dread"),
                        "sfx": b.get("sfx"),
                        "jumpscare": bool(b.get("jumpscare")),
                        "prompt": f"3D horror scene ({b.get('set', 'kamra')}, prop {b.get('prop', 'lantern')}): {b['subtitle']}",
                    }
                    for b in part_row.get("beats") or []
                ],
                "arc": None if is_daily else {"id": sid, "outline": [p["title"] for p in data.get("parts") or []]},
                "episode_badge": part_row.get("episode_badge"),
                "next_part_hook": part_row.get("next_part_hook", ""),
            }
    return None


def generate_story_package(
    fmt: str = "short",
    genre: str | None = None,
    topic: str | None = None,
    seed: int | None = None,
    use_llm: bool = True,
    series_id: str | None = None,
    part: int = 1,
    planned: dict[str, Any] | None = None,
    brief: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Prepare a story without advancing publication history."""
    curated_3d = None
    if not planned and not brief:
        curated_3d = _load_curated_viral_3d_series_part(topic)
        if curated_3d is not None:
            planned = curated_3d
    arc = (planned or {}).get("arc")
    if planned and arc:
        if (series_id and series_id != planned["series_id"]) or part not in (1, planned["part"]):
            raise ValueError("Mismatched scheduled chapter")
        series_id, part = planned["series_id"], planned["part"]
    if brief:
        series_id, genre = brief["id"], brief["genre"]
        topic = json.dumps(brief, ensure_ascii=False)
        if len(brief["outline"]) == 3:
            arc = brief
    if curated_3d is None:
        require_sequel_request(fmt, series_id, part, arc)
    if part == 2 and not topic:
        topic = f"Resolve the original story for {series_id}"
    series_state = load_series_state(series_id)
    intel = _load_studio_intelligence() if use_llm else {}
    wp = (intel.get("insights") or {}).get("winning_pattern") or {}
    eff_genre = genre or wp.get("winning_subgenre") or "village_folklore_prohibition"
    eff_topic = topic
    if not planned and use_llm and not eff_topic and not series_id:
        examples = (intel.get("playbook") or {}).get("viral_examples_analyzed") or []
        picked_genre, picked_topic = _pick_daily_grounded_topic(genre=genre, playbook=intel.get("playbook"))
        eff_genre = picked_genre
        scout_angle = examples[0].get("original_adaptation_angle") if examples else ""
        eff_topic = f"{picked_topic} (inspired by trend: {scout_angle})" if scout_angle else picked_topic

    story = planned
    if not planned and use_llm and eff_topic:
        story = _gemini_story(
            topic=eff_topic,
            fmt=fmt,
            genre=eff_genre,
            series_id=series_id,
            part=part,
            series_state=series_state,
            arc=arc,
        )

    if story is not None and not planned:
        expected_beats = 12 if fmt == "short" else 48
        story_beats = story.get("beats") if isinstance(story.get("beats"), list) else []
        structurally_valid = all(
            isinstance(story.get(field), str) and story[field].strip() for field in ("genre", "topic", "id")
        ) and re.fullmatch(r"[A-Za-z0-9_-]{1,120}", story["id"]) and all(
            isinstance(b, dict) and isinstance(b.get("vo"), str) and b["vo"].strip() for b in story_beats
        )
        spoken_words = sum(
            len(str(b.get("vo") or "").split()) for b in story_beats if isinstance(b, dict)
        )
        minimum_words = 95 if fmt == "short" else 525
        reasons = []
        if not structurally_valid:
            reasons.append("struct")
        if len(story_beats) != expected_beats:
            reasons.append(f"beats={len(story_beats)}!={expected_beats}")
        if spoken_words < minimum_words:
            reasons.append(f"words={spoken_words}<{minimum_words}")
        if editorial.REJECTED.search(json.dumps(story, ensure_ascii=False)):
            reasons.append("rejected_pattern")
        if _unexpected_serialization(story, part):
            reasons.append("unexpected_serialization")
        if arc and _unexpected_serialization({**story, "part": 1}, 1):
            reasons.append("arc_serialization")
        if reasons:
            print(
                f"[story_engine] Rejecting malformed or incomplete model draft ({len(story_beats)} beats, "
                f"{spoken_words} words, reasons={reasons}); expected {expected_beats} beats and at least {minimum_words} words."
            )
            story = None
        elif brief:
            story["id"] = f"{series_id}-part-{part}" if arc else series_id
            story["genre"] = brief["genre"]

    if story is None:
        if arc:
            raise SequelUnavailable("No usable draft for this chapter. Keep the series in place.")
        if (os.getenv("REQUIRE_3D", "0") == "1" or os.getenv("YT_3D_RENDER", "0") == "1") and not brief and fmt == "short":
            for cand_id in ("diya-ka-sach-211-part-1", "ghat-toll-222-part-1"):
                curated_fb = _load_curated_viral_3d_series_part(cand_id)
                if curated_fb is not None and not load_series_state(curated_fb.get("series_id") or curated_fb["id"]):
                    story = curated_fb
                    print(f"[story_engine] Using unused Sheeshe-style 3D script: {story['id']}")
                    break
            if story is None:
                print("[story_engine] All curated 3D fallbacks already published; selecting a fresh non-repeating topic from pool.")
    if story is None:
        if brief:
            series_id = None
        pool = [s for s in ORIGINAL_STORIES if s["format"] == fmt]
        if not series_id:
            non_retired = [s for s in pool if s.get("series_id") not in _RETIRED_SERIES_IDS and s.get("id") not in _RETIRED_SERIES_IDS]
            pool = non_retired
        if part > 1:
            part_pool = [s for s in pool if int(s.get("part", 1)) == part]
            if part_pool:
                pool = part_pool
        else:
            part1_pool = [s for s in pool if int(s.get("part", 1)) == 1]
            if part1_pool:
                pool = part1_pool
        if not series_id and part == 1:
            fresh = [s for s in pool if not load_series_state(s.get("series_id") or s["id"])]
            if fresh:
                pool = fresh
        if genre:
            gpool = [s for s in pool if s["genre"] == genre]
            if gpool:
                pool = gpool
        if series_id:
            spool = [s for s in pool if s.get("series_id") == series_id]
            if spool:
                pool = spool
        if part == 2:
            pool = [s for s in pool if s.get("series_id") == series_id and s.get("part") == 2]
            if not pool:
                raise SequelUnavailable("Could not generate a matching Part 2.")
        if not pool:
            pool = [s for s in ORIGINAL_STORIES if s.get("series_id") not in _RETIRED_SERIES_IDS] or ORIGINAL_STORIES
        rng = random.Random(seed)
        story = dict(rng.choice(pool))

    # Score 5 hooks using yt-script hookscore.py
    beats = story.get("beats") or []
    if not isinstance(beats, list) or not beats or any(not isinstance(b, dict) or not str(b.get("vo") or "").strip() for b in beats):
        raise ValueError("Story generation returned no usable narration beats; refusing to render an incomplete episode.")

    norm_hooks = [
        str(h.get("hook") or h.get("text") or h) if isinstance(h, dict) else str(h)
        for h in (story.get("hooks") or [])
        if h
    ] or ["Raat ko yeh niyam mat todna warna pachtaaoge!"]
    scored_hooks = score_hooks_list(norm_hooks)
    scored_hooks.sort(
        key=lambda r: -(r["verdict"] - (60 if count_hinglish_cues(r["hook"]) == 0 else 0))
    )
    opening = " ".join(str(b.get("subtitle") or "").strip() for b in beats[:2])
    selected = norm_hooks[0] if planned else opening
    winning_hook = next((h for h in scored_hooks if h["hook"] == selected), scored_hooks[0])

    # Lint all title + thumb pairs using yt-package title.py (handle both [title, thumb] pairs and dicts)
    scored_titles = []
    for entry in (story.get("titles") or []):
        if isinstance(entry, dict):
            title_str = str(entry.get("title") or "").strip()
            thumb_str = str(entry.get("thumb_text") or entry.get("thumb") or "MAT DEKHNA").strip()
        elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
            title_str, thumb_str = str(entry[0]), str(entry[1])
        else:
            title_str, thumb_str = str(entry), "MAT DEKHNA"
        if not title_str:
            continue
        if arc and not planned:
            title_str = f"{title_str} | {arc['name']} Part {part}"
        res = check_title(title_str, thumb_str)
        # A series label may be cropped. The entire premise must still fit on mobile.
        issues = [code for code, _ in res["issues"]
                  if not (arc and code == "mobile" and len(title_str.split(" | ")[0]) <= 40)]
        if brief and (issues or len(thumb_str.split()) > 3):
            continue
        scored_titles.append(res)
    if arc and not scored_titles:
        raise SequelUnavailable("No usable chapter title.")
    if brief and series_id and not scored_titles:
        scored_titles = [check_title(brief["name"], brief["cover"])]
    if not scored_titles:
        # Keep the production pipeline recoverable when a model omits packaging fields.
        clean_topic = re.sub(r"\s+", " ", str(story.get("topic") or topic or "Raat Ka Raaz")).strip()
        fallback_title = clean_topic[:45].rstrip(" -—:") + (f" | Part {part}" if part > 1 else "")
        scored_titles = [check_title(fallback_title, "KAUN THA"), check_title(fallback_title, "MAT MUDNA")]
    scored_titles.sort(
        key=lambda r: -(
            r["score"]
            + (8 if (not planned and "?" in r["title"]) else 0)
            + (8 if (not planned and re.search(r"\d", r["title"].split(" | ")[0])) else 0)
            - (60 if count_hinglish_cues(r["title"].split(" | ")[0]) == 0 else 0)
            - (20 if count_hinglish_cues(r.get("thumb") or "") == 0 else 0)
        )
    )
    winning_pack = next((t for t in scored_titles if planned and t["title"] == planned["title"]
                        and t["thumb"] == planned["thumb"]), scored_titles[0])

    word_count = sum(len(str(b.get("vo", "")).split()) for b in beats)
    est_runtime_sec = round(word_count / 2.3, 1)
    raw_series = series_id or story.get("series_id")
    if not raw_series or raw_series in ("standalone", "auto-from-id"):
        raw_series = re.sub(r"-part-\d+$", "", str(story["id"])).strip("-") or str(story["id"])
    eff_series = raw_series
    eff_part = part

    cast = story.get("cast_bible") or {}
    if not isinstance(cast, dict):
        cast = {}
    if part > 1 and not planned:
        prior_cast = ((series_state or {}).get("story_bible") or {}).get("cast_bible")
        if isinstance(prior_cast, dict):
            cast = {**cast, **prior_cast}
    beats = prepare_shots(beats, cast, story.get("setting") or "", story["id"])

    pkg = {
        "id": story["id"],
        "series_id": eff_series,
        "part": eff_part,
        "arc": arc,
        "episode_badge": f"PART {eff_part}" if arc or eff_part > 1 else None,
        "description": (planned or {}).get("description"),
        "genre": story["genre"],
        "format": fmt,
        "topic": story["topic"],
        "cast_bible": cast,
        "story_bible": {key: story.get(key) for key in ("belief", "domestic_reference", "prohibition", "setting")},
        "next_part_hook": "",
        "comment_question": str(story.get("comment_question") or "").strip(),
        "open_mysteries": story.get("open_mysteries", []),
        "thumb_prompt": story.get("thumb_prompt"),
        "scored_hooks": scored_hooks,
        "top_two_hooks": scored_hooks[:2],
        "winning_hook": winning_hook,
        "scored_titles": scored_titles,
        "top_three_titles": scored_titles[:3],
        "winning_package": winning_pack,
        "chapters_blueprint": story.get("chapters", []),
        "beats": beats,
        "word_count": word_count,
        "est_runtime_sec": est_runtime_sec,
    }
    return pkg
