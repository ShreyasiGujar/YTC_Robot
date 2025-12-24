import json
import re
import pyttsx3
import speech_recognition as sr
import google.generativeai as genai
import os

# ----------------------------
# GEMINI API KEY 
# ----------------------------
GEMINI_API_KEY = "AIzaSyCGUaDW0zwmWMxIPS3Obkal3nY3kpAevls"
try:
    genai.configure(api_key=GEMINI_API_KEY)
except Exception as e:
    print(f"⚠️ Could not configure Gemini SDK: {e}")

# ----------------------------
# Load rules.json
# ----------------------------
RULES_FILE = "rules.json"
if not os.path.exists(RULES_FILE):
    with open(RULES_FILE, "w", encoding="utf-8") as f:
        json.dump([], f, indent=2, ensure_ascii=False)

try:
    with open(RULES_FILE, "r", encoding="utf-8") as f:
        rules_data = json.load(f)
except Exception:
    print("⚠️ Could not read rules.json or it is invalid JSON. Starting with empty rules.")
    rules_data = []

# ----------------------------
# Local regex matching (for fallback)
# ----------------------------
MAX_MATCHES = 6

def match_rules_all(user_input):
    if not user_input:
        return []
    user_input_lower = user_input.lower()
    matches = []
    for rule in rules_data:
        for pattern in rule.get("triggers", []):
            try:
                regex = re.compile(pattern, re.IGNORECASE)
                if regex.search(user_input_lower):
                    resp = rule.get("response", "").strip()
                    if resp and resp not in matches:
                        matches.append(resp)
                        break
            except re.error:
                pass
        if len(matches) >= MAX_MATCHES:
            break
    return matches

# ----------------------------
# Auto-learn: save Gemini answers locally
# ----------------------------
def save_new_rule(user_input, response):
    if not user_input or not response:
        return
    # avoid exact duplicate triggers
    for r in rules_data:
        if user_input in r.get("triggers", []):
            return
    new_rule = {"triggers": [user_input], "response": response}
    rules_data.append(new_rule)
    try:
        with open(RULES_FILE, "w", encoding="utf-8") as f:
            json.dump(rules_data, f, indent=4, ensure_ascii=False)
    except Exception:
        pass


ALLOWED_MODELS = ["gemini-1.5-pro", "gemini-1.5-flash", "gemini-pro"]
MODEL_NAME = None

def select_model_from_api():
    """Return the first available model that matches ALLOWED_MODELS, or None."""
    try:
        models = genai.list_models()
        for m in models:
            name = getattr(m, "name", None) or str(m)
            for allowed in ALLOWED_MODELS:
                if allowed in name:
                    return name
    except Exception:
        pass
    # fallback to common name if list_models not available
    for allowed in ALLOWED_MODELS:
        return allowed
    return None

# initialize model once at startup
MODEL_NAME = select_model_from_api()

def get_gemini_response(user_input):
    """
    Minimal Gemini call: supply rules as context, return text or empty string on failure.
    """
    if not MODEL_NAME:
        return ""

    rules_text = "\n".join([f"{r.get('triggers')} → {r.get('response')}" for r in rules_data])
    instruction = (
        "You are an assistant for Yashoda Technical Campus (YTC). "
        "Use the RULES provided below as the primary factual source about the college. "
        "You may supplement with general campus knowledge only if needed. "
        "Do not contradict the rules. Answer clearly and helpfully."
    )
    prompt = f"""{instruction}

Rules:
{rules_text}

User Question: {user_input}
"""
    try:
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(prompt)
        text = getattr(response, "text", None) or str(response)
        return text.strip() if text else ""
    except Exception:
        return ""

# ----------------------------
# Text-to-Speech
# ----------------------------
def speak(text):
    if not text:
        return
    print(f"\n🤖 Robot says: {text}\n")
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
    except Exception:
        pass

# ----------------------------
# Speech Recognition
# ----------------------------
def recognize_speech():
    r = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print("🎧 Listening...")
            r.pause_threshold = 1
            audio = r.listen(source, timeout=5, phrase_time_limit=10)
    except Exception:
        return ""
    try:
        text = r.recognize_google(audio)
        print(f"🗣 You said: {text}")
        return text
    except Exception:
        return ""

# ----------------------------
# Main Loop — Gemini-first, local fallback
# ----------------------------
if __name__ == "__main__":
    speak("Hello! I am YTC Assistant. Ask about hostel, library, canteen, or placements.")

    while True:
        query = recognize_speech()
        if not query:
            continue

        # Always ask Gemini first (minimal call)
        gemini_resp = get_gemini_response(query)

        if gemini_resp:
            # Save and speak Gemini answer
            save_new_rule(query, gemini_resp)
            speak(gemini_resp)
        else:
            # Fallback to local rules.json
            local_matches = match_rules_all(query)
            if local_matches:
                response = " ".join(local_matches)
                speak(response)
            else:
                speak("Sorry, I don’t have that information locally.")

        # Exit condition
        if any(word in query.lower() for word in ["bye", "exit", "stop", "goodbye"]):
            speak("Goodbye! Have a great day at YTC!")
            break
