# make_capture_chunks.py - English UI/tooltip lines captured in game (/df capture on) -> translatable chunks
# Reads DanishForever.lua from every WoW SavedVariables folder, drops text that is already Danish / already translated by the
# addon / meaningless, turns changing numbers into {1} {2} ... placeholders, and writes ONLY NEW entries as
# capture_chunks_en/names_NNNN.json ({"i", "en"}). capture_state.json remembers what was seen, so every run adds to it.
# Then: python scripts\run_items.py capture ; python scripts\build_capture_lua.py ; install work\addon\Captured.lua
import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "work"))   # scripts always run with work/ as the working directory
import glob, json, re, sys

WOW = r"C:\Program Files (x86)\World of Warcraft"
ADDON = os.path.join(WOW, "_forever_", "Interface", "AddOns", "DanishForever")
PER_CHUNK = 60
NUM = re.compile(r"\d+(?:[.,]\d+)*")
COLOR = re.compile(r"\|c[0-9a-fA-F]{8}|\|r|\|n|\|T[^|]*\|t|\|H[^|]*\|h|\|h|\|A[^|]*\|a|\|K[^|]*\|k")

def unlua(s):
    s = re.sub(r"\\(\d{1,3})", lambda m: chr(int(m.group(1))) if int(m.group(1)) < 128 else m.group(0), s)
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)), s)

def captured():
    out = []
    for p in glob.glob(os.path.join(WOW, "*", "WTF", "Account", "*", "SavedVariables", "DanishForever.lua")):
        txt = open(p, encoding="utf-8", errors="replace").read()
        out += [unlua(m.group(1)) for m in re.finditer(r'^\["((?:[^"\\]|\\.)*)"\] = true,$', txt, re.M)]
    return out

def known_keys():
    keys = set()
    for p in glob.glob(os.path.join(ADDON, "*.lua")):
        if os.path.basename(p) in ("Captured.lua",):
            continue
        txt = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r'^\s*\["((?:[^"\\]|\\.)*)"\]\s*=\s*"((?:[^"\\]|\\.)*)"', txt, re.M):
            keys.add(unlua(m.group(1)))
            keys.add(unlua(m.group(2)))           # Danish values too: text that is already Danish is not "missing"
        for m in re.finditer(r'^\s*\["((?:[^"\\]|\\.)*)"\]\s*=', txt, re.M):
            keys.add(unlua(m.group(1)))
        for m in re.finditer(r'^\s*[A-Za-z_]\w*\s*=\s*"((?:[^"\\]|\\.)*)"', txt, re.M):     # GlobalStrings: TAG = "Danish"
            keys.add(unlua(m.group(1)))
    return keys

# Since 2026-11-28 other addons' text is translated too; only technical junk is dropped (Prat copy frames, icon paths, bracketed colour-link lines)
OTHER_ADDONS = re.compile(r"Hpratcopy|Interface[\\/]|^\|c[0-9a-fA-F]{8}\[", re.I)
LOWER_CHAT = re.compile(r"^[a-z ,.!'-]+$")

WORD = re.compile(r"[A-Za-zÆØÅæøåéüÉ]{3,}")

def vocabularies():
    """words that appear in the English keys / Danish values of the addon's own tables"""
    en_w, da_w = set(), set()
    for p in glob.glob(os.path.join(ADDON, "*.lua")):
        if os.path.basename(p) == "Captured.lua":
            continue
        txt = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r'^\s*\["((?:[^"\\]|\\.)*)"\]\s*=\s*"((?:[^"\\]|\\.)*)"', txt, re.M):
            en_w.update(w.lower() for w in WORD.findall(unlua(m.group(1))))
            da_w.update(w.lower() for w in WORD.findall(unlua(m.group(2))))
        for m in re.finditer(r'^\s*[A-Za-z_]\w*\s*=\s*"((?:[^"\\]|\\.)*)"', txt, re.M):
            da_w.update(w.lower() for w in WORD.findall(unlua(m.group(1))))
    return en_w, da_w

EN_WORDS, DA_WORDS = vocabularies()

def looks_danish(text):
    """only words we know from our Danish translations, none that is English-only: skip (already translated text seen again)"""
    words = [w.lower() for w in WORD.findall(COLOR.sub(" ", text))]
    da_only = [w for w in words if w in DA_WORDS and w not in EN_WORDS]
    en_only = [w for w in words if w in EN_WORDS and w not in DA_WORDS]
    return len(da_only) >= 1 and not en_only

def is_player_name(text):
    """Who list / friends list / chat names: nothing to translate"""
    t = text.strip()
    if re.match(r"^[A-Za-z]+: \{1\} entries$", t) or re.match(r"^\|cff[0-9a-f]{6}(ok|FAIL)\|r ", t, re.I) or "DanishForever status" in t or "DanishUI status" in t:
        return True                                     # the addon's own /df status output
    if len(t) < 50 and re.search(r"\b[A-Za-z]{3,20}-[A-Z][a-z]{3,15}$", t):
        return True                                     # "Player-Realm" with a title in front
    if "|K" in t or "|Hplayer" in t or "Interface\\AddOns" in t:      # Battle.net strings, chat lines from players, other addons' icons
        return True
    if re.fullmatch(r"[A-Za-z]{2,20}-[A-Za-z]{2,20}", t):    # Name-Realm
        return True
    if re.fullmatch(r"[A-Z][a-z]{2,20}", t) and t.lower() not in EN_WORDS and t.lower() not in DA_WORDS:
        return True                                     # one capitalised word we have never seen in any table: a character name
    return False

COLORCODE = re.compile(r"\|c[0-9a-fA-F]{8}|\|r")
DROP_FAMILIES = re.compile(
    r"^(DoTs: |Loot: |Best (loot|drop)|Greens: |Per hour|Since your last|Lucky! |Kills: \d|Honor Kills|Cursor: |Player: |Crosshair|YOUR TOP|THIS SESSION|Top CPU|Worth per|"
    r"Detecting|Layer C|\d+ ?(kill|kills|gathers)\b|\[APR\]|\[\d+\. )|"
    r" is on your board now|moved up: |is your best farm now|\| \d+ kills$|has been added to your appearance|\|Hitem:|\|Htransmog|"
    r"^(LF |WTS |WTB |WTT |LFW|Enchanter |Enchanting (LFW|Service))|\bLFW\b|\bLF ?ENCH|^Resterende|^Hvad|^Hva\b|^Tal med|dage ago|min ago$|Creature #")
TRACKER = re.compile(r"^\s*(?:-\s+)?(?:\|c[0-9a-fA-F]{8})?\d+/\d+ (.+)$", re.S)
PARTY = re.compile(r" \(\|c[0-9a-fA-F]{8}.*?\|r\|c[0-9a-fA-F]{8}\)\|r$")
DROPTAIL = re.compile(r"\s*\|c[0-9a-fA-F]{8}\[[\d.]+%\]\|r$")

TRUSTED = set()          # inner texts taken from quest tracker / quest title / Farm lines: real game text, not player names

def explode(text):
    """Other addons' lines with a changing part (Core.lua translates the wrapper): returns the inner texts to translate instead,
    [] to drop the line, or None when the line is ordinary text"""
    if text.startswith("Threat: "):
        return [text[8:]]
    m = TRACKER.match(text)
    if m:
        body = DROPTAIL.sub("", m.group(1)); body = PARTY.sub("", body); body = re.sub(r"\|r$", "", body)
        body = re.sub(r" slain$", "", body).strip()
        if body:
            TRUSTED.add(body)
        return [body] if body else []
    m = re.match(r"^(?:\[\d[\d+A-Za-z]*\]\s+)+(.+)$", text, re.S)
    if m:
        TRUSTED.add(m.group(1).strip())
        return [m.group(1).strip()]
    m = re.match(r"^\d+\. (.+)$", text, re.S)                  # numbered quest list "12. Title"
    if m and not re.search(r"[.!?]$", m.group(1)) and len(m.group(1)) < 80:
        TRUSTED.add(m.group(1).strip())
        return [m.group(1).strip()]
    m = re.match(r"^(?:\|cffc8a44dFarm: \|r\|cffe6e8ec|Farm At: \|cffffffff)(.+)\|r$", text, re.S)
    if m:
        out = []
        for part in m.group(1).split(", "):
            part = re.sub(r" \(.*?\)$", "", part).strip()
            if part and part != "you are here" and not part.startswith("~") and not part.endswith("zones away"):
                out.append(part); TRUSTED.add(part)
        return out
    if DROP_FAMILIES.search(text):
        return []
    plain = COLORCODE.sub("", text)
    if ", " in plain and len(plain) < 200 and not re.search(r"[.!?\n]", plain):      # "Name, Zone (12, 34)", reagent lists, player lists
        head = re.sub(r" \(.*\)$", "", plain)
        parts = head.split(", ")
        if len(parts) >= 2 and all(re.match(r"[A-Z]", p) and len(p.split()) <= 6 for p in parts):
            return [re.sub(r" \(.*?\)$", "", p).strip() for p in parts]
        if re.search(r", and \d+ more$", plain):
            return []
    return None

def is_noise(text):
    """what is left after explode(): player names, trade/chat spam, text that is not English"""
    plain = COLORCODE.sub("", text).strip()
    if re.search(r"[Ѐ-ӿ぀-ヿ一-鿿]", plain):
        return True                                       # Cyrillic / CJK player names and chat
    words = re.findall(r"[A-Za-z']+", plain)
    if 1 <= len(words) <= 3 and all(w[0].isupper() for w in words) and not any(w.lower() in EN_WORDS for w in words):
        return True                                       # two or three capitalised words never seen in any table: a player name
    if len(words) >= 1 and len(plain.split()) <= 3 and re.fullmatch(r"[A-Za-z' ]+", plain) and plain[0].islower():
        return True                                       # lower-case chat
    if re.search(r"('s Pet|'s Totem|Forever)$", plain) or re.match(r"^(Lig af|Layer [A-Z]$)", plain):
        return True                                       # player pets / totems, names ending in "Forever", Danish/addon leftovers
    if "|c" not in text and len(plain.split()) <= 4 and all(w[:1].isupper() or w.lower() in ("of", "the", "and", "de", "la", "van", "von", "af", "-", "-") for w in plain.split()):
        return True                                       # short Title Case line: player, guild or pet name (real NPC/quest names are in the tables already)
    if re.fullmatch(r"[A-Za-z' ]{2,30} \[\d+\]", plain):
        return True                                       # "Bull [12]": a player name with a level
    if len(re.findall(r"\b(til|og|af|med|som|der|det|den|ikke|jeg)\b", plain)) >= 2:
        return True                                       # half-Danish leftovers of an earlier translation
    if "|c" not in text and len(plain.split()) <= 5 and re.fullmatch(r"[A-Z0-9 !?.,'-]{4,}", plain):
        return True                                       # ALL CAPS chat
    if "|c" not in text and len(plain.split()) >= 3 and not re.search(r"[a-z]", plain) and not re.search(r"[·{(:]| - ", plain):
        return True                                       # long ALL CAPS chat (addon labels with a dot, placeholder or colon are kept)
    if re.search(r"\b(des|les|et|est|pour|avec|und|nicht|ist|que|para|wir|ich)\b", plain, re.I) and not re.search(r"\b(the|of|you|your|to|and|a|is)\b", plain, re.I):
        return True                                       # French / German / Spanish chat and names
    if re.match(r"^\s*(WTS|WTB|WTT|LFM|LFG|LF\d?M?|Wts|Wtb|Lfm|Lfg)\b", plain) or (len(plain.split()) <= 8 and re.match(r"^(Any|Anyone|Anybody)\b", plain)):
        return True                                       # trade and group-search chat
    if re.fullmatch(r"[-\s]+[A-Z][a-z']+(?: [A-Z][a-z']+)?", plain):
        return True                                       # "- Demetria": a name behind a dash
    if "|c" not in text and plain[:1].islower():
        return True                                       # chat and sentence fragments
    return False

state_path = "capture_state.json"
state = json.load(open(state_path, encoding="utf-8")) if os.path.exists(state_path) else {"next": 0, "items": {}}
known = known_keys()
RECHECK = "--recheck" in sys.argv          # re-run the filters over every registered line that never got a translation (old rounds, new scope)
if RECHECK:
    translated = set()
    for f in glob.glob("capture_chunks_da/names_*.json"):
        translated.update(r["i"] for r in json.load(open(f, encoding="utf-8")))
    seen_in_game = {re.sub(r"\{\d+\}", "1", k) for k, v in state["items"].items() if v["i"] not in translated}
else:
    seen_in_game = captured()
new, skipped = [], {"danish": 0, "known": 0, "meaningless": 0, "old": 0}
expanded = set()
for text in set(seen_in_game):
    ex = explode(text)
    if ex is None:
        expanded.add(text)
    else:
        expanded.update(ex)
for text in sorted(expanded):
    if text not in TRUSTED and is_noise(text):
        skipped["meaningless"] += 1
        continue
    if re.search(r"[æøåÆØÅ]", text) or text.startswith(("DanishUI", "DanishForever", "Danish Forever")) or looks_danish(text):
        skipped["danish"] += 1
        continue
    if re.search(r"\|c(?![0-9a-fA-F]{8})", text) or re.search(r"\|c[0-9a-fA-F]{8}#", text):
        skipped["meaningless"] += 1           # broken colour code, or a Battle.net tag (name#1234): nothing to translate
        continue
    if is_player_name(text):
        skipped["meaningless"] += 1           # Who/friends list entries: "Name-Realm", "|Kj18|k", single unknown words
        continue
    if OTHER_ADDONS.search(text) or LOWER_CHAT.search(text):
        skipped["meaningless"] += 1           # other addons' own UI (Questie, Farmer, Prat chat copy, ...) and lower-case chat
        continue
    if "|Hchannel" in text or re.match(r"^\{?\d*\}?\.?(General|Trade|LocalDefense|LookingForGroup|world|WorldDefense|GuildRecruitment)", text):
        skipped["meaningless"] += 1           # chat channel names are matched by the game itself; translating them would break channels
        continue
    plain = NUM.sub("", COLOR.sub("", text))
    if not re.search(r"[A-Za-z]{3}", plain) or len(text) > 400:
        skipped["meaningless"] += 1
        continue
    if text in known:
        skipped["known"] += 1
        continue
    # numbers -> {k}
    k = 0
    def num(m):
        global k
        k += 1
        return "{%d}" % k
    # colour/link codes (|cffffd100 ...) are kept as they are; only numbers outside them become placeholders
    pieces = re.split("(" + COLOR.pattern + ")", text)
    tpl = "".join(p if n % 2 else NUM.sub(num, p) for n, p in enumerate(pieces))
    is_pat = k > 0
    key = tpl
    if key in state["items"]:
        if not RECHECK or state["items"][key]["i"] in translated or any(r["i"] == state["items"][key]["i"] for r in new):
            skipped["old"] += 1
            continue
        new.append({"i": state["items"][key]["i"], "en": tpl})          # recheck: keep the number it already has
        continue
    i = state["next"]
    state["next"] += 1
    state["items"][key] = {"i": i, "pat": is_pat}
    new.append({"i": i, "en": tpl})

os.makedirs("capture_chunks_en", exist_ok=True)
existing = 1 + max([int(re.search(r"names_(\d+)", p).group(1)) for p in glob.glob("capture_chunks_en/names_*.json") + glob.glob("capture_chunks_da/names_*.json")] or [-1])   # never overwrite an existing chunk
for n, start in enumerate(range(0, len(new), PER_CHUNK)):
    with open(f"capture_chunks_en/names_{existing + n:04d}.json", "w", encoding="utf-8") as f:
        json.dump(new[start:start + PER_CHUNK], f, ensure_ascii=False, indent=1)
json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("captured lines:", len(set(seen_in_game)), "| new:", len(new), "| skipped:", skipped,
      "| chunks written:", (len(new) + PER_CHUNK - 1) // PER_CHUNK)
for e in new[:15]:
    print("  ", e["en"][:120].replace("\n", "\\n"))
