import flet as ft
import asyncio
import threading
import cv2
import mediapipe as mp
import pyttsx3
import base64
import time
import math
import os
import re
import random
from collections import deque

try:
    import pythoncom
except ImportError:
    pythoncom = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

CAMERA_LOCK = threading.Lock()
SPEECH_LOCK = threading.Lock()

# =========================================================
# DYNAMIC GIF ASSET LOADER (EXCLUDING STRAY FILES LIKE BACK)
# =========================================================

EXCLUDED_GIF_KEYS = {"BACK", "AGAIN"}

KNOWN_LABEL_FORMAT = {
    "HOWAREYOU": "How Are You",
    "GOODMORNING": "Good Morning",
    "GOODAFTERNOON": "Good Afternoon",
    "GOODEVENING": "Good Evening",
    "IAMFINE": "I Am Fine",
    "DIDNOTUNDERSTAND": "Did Not Understand",
    "IDONOTUNDERSTAND": "I Do Not Understand",
    "THANKYOU": "Thank You",
}

def format_sign_label(raw_key: str) -> str:
    clean = raw_key.upper().replace(" ", "").replace("_", "")
    if clean in KNOWN_LABEL_FORMAT:
        return KNOWN_LABEL_FORMAT[clean]
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw_key).replace("_", " ").strip()
    return spaced.title()

AUTHENTIC_RECORDED_SIGNS = {}
RECORDED_KEY_TO_LABEL = {}

if os.path.exists(ASSETS_DIR):
    for f in sorted(os.listdir(ASSETS_DIR)):
        if f.lower().endswith((".gif", ".webp")) and "-DESKTOP-" not in f:
            full_path = os.path.join(ASSETS_DIR, f)
            if os.path.isfile(full_path) and os.path.getsize(full_path) > 0:
                stem = re.sub(r"(\.(gif|webp|png|jpg|jpeg))+$", "", f, flags=re.IGNORECASE)
                word_key = stem.upper().replace(" ", "").replace("_", "")
                if word_key in EXCLUDED_GIF_KEYS:
                    continue
                AUTHENTIC_RECORDED_SIGNS[word_key] = f
                RECORDED_KEY_TO_LABEL[word_key] = format_sign_label(stem)

ALL_RECORDED_LABELS = [
    RECORDED_KEY_TO_LABEL[k]
    for k in sorted(AUTHENTIC_RECORDED_SIGNS.keys(), key=lambda k: RECORDED_KEY_TO_LABEL[k])
]

PHRASE_MAPPINGS = {
    "HOW ARE YOU": "HOWAREYOU",
    "GOOD MORNING": "GOODMORNING",
    "GOOD AFTERNOON": "GOODAFTERNOON",
    "GOOD EVENING": "GOODEVENING",
    "I AM FINE": "IAMFINE",
    "DID NOT UNDERSTAND": "DIDNOTUNDERSTAND",
    "DO NOT UNDERSTAND": "IDONOTUNDERSTAND",
    "DON'T UNDERSTAND": "IDONOTUNDERSTAND",
    "THANK YOU": "THANKYOU",
}

ISL_STOP_WORDS = set()

def parse_spoken_text_to_signs(text: str):
    clean = text.upper().replace("?", "").replace("!", "").replace(".", "").replace(",", "").strip()
    for phrase, token in PHRASE_MAPPINGS.items():
        if phrase in clean:
            clean = clean.replace(phrase, f" {token} ")
    words = clean.split()
    return [w for w in words if w not in ISL_STOP_WORDS]

# =========================================================
# THEME & CONSTANTS
# =========================================================

PRIMARY = "#C82878"
SECONDARY = "#288CC8"
ACCENT_GOLD = "#F0B43C"
ACCENT_ORANGE = "#D97824"

BG = "#FFF8F0"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#334155"
TEXT_LIGHT = "#FFFFFF"

ICON_BG_BLUE = "#4E9BC8"
ICON_BG_ORANGE = "#D9904A"
ICON_BG_PINK = "#C85C91"

NEON_CYAN = (255, 230, 0)
NEON_MAGENTA = (200, 0, 255)

LOADING_MESSAGES = [
    "Warming up the camera...",
    "Loading spatio-temporal gesture & nod engine...",
    "Getting Ishara ready...",
]

# =========================================================
# MEDIAPIPE SETUP (HANDS + FACE MESH FOR HEAD NOD)
# =========================================================

mp_hands = mp.solutions.hands
mp_face = mp.solutions.face_mesh
mp_draw = mp.solutions.drawing_utils

LANDMARK_STYLE = mp_draw.DrawingSpec(color=NEON_MAGENTA, thickness=2, circle_radius=3)
CONNECTION_STYLE = mp_draw.DrawingSpec(color=NEON_CYAN, thickness=2)

PLACEHOLDER_IMG = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)

VISUAL_DEMOS = {
    "A": ("👆 ➔ 👍", "Dominant Index touches Base Thumb tip"),
    "B": ("👓", "Both hands form circles touching like glasses"),
    "C": ("🤏", "Single hand curved like an open 'C'"),
    "D": ("👌 ➔ 👆", "Index touching circle formed by thumb & index"),
    "E": ("👆 ➔ ☝️", "Dominant Index touches Base Index tip"),
    "F": ("✌️ ➔ ✌️", "Index & middle fingers crossed over base fingers"),
    "G": ("✊ / ✊", "Dominant closed fist stacked above base fist"),
    "H": ("🖐️ ➔ ✋", "Dominant flat palm resting across base flat palm"),
    "I": ("👆 ➔ 🖕", "Dominant Index touches Base Middle tip"),
    "J": ("🪝", "Single pinky finger extended & curved like 'J'"),
    "K": ("✌️ ➔ 👆", "Index touches middle knuckle of base index"),
    "L": ("👆 + 👉", "Index straight up, thumb at 90° ('L' shape)"),
    "M": ("🤟 ➔ ✋", "Three fingers pressed flat onto base palm"),
    "N": ("✌️ ➔ ✋", "Two fingers pressed flat onto base palm"),
    "O": ("👆 ➔ 🫵", "Dominant Index touches Base Ring tip"),
    "P": ("👌", "Thumb & index pinched in 'P' loop, middle up"),
    "Q": ("👌 + 👆", "Thumb & index ring with pointer touching ring"),
    "R": ("🤞", "Single hand with index & middle fingers crossed"),
    "S": ("🤙 ➔ 🤙", "Both pinky fingers interlocked like hooks"),
    "T": ("👆 ➔ ✋", "Single index tip pressed onto center of base palm"),
    "U": ("👆 ➔ 🤙", "Dominant Index touches Base Pinky tip"),
    "V": ("✌️", "Single hand in a 'V' peace sign"),
    "W": ("🤟", "Three fingers extended spread in 'W'"),
    "X": ("🤞 ➔ 🤞", "Both index fingers crossed in an 'X'"),
    "Y": ("🤙", "Thumb & pinky extended wide ('Y' shaka sign)"),
    "Z": ("✋ ➔ ✋", "Both flat hands angled together forming 'Z'"),
    "HELP": ("✊ ➔ ✋", "Place one closed fist resting on top of your other open flat palm"),
    "HELLO": ("✋", "Hold ONE upright open palm still facing the camera"),
    "THANK YOU": ("👊 👊", "Hold both closed fists close together near your chest"),
    "GOOD": ("👍", "Thumbs-up extended clearly upward"),
    "BAD": ("👎", "Thumbs-down extended clearly downward"),
    "BYE": ("👋", "Open palm waving back-and-forth in place"),
    "YES": ("✊↕️", "Move closed fist up & down — OR hold fist steady and nod head"),
    "NO": ("✌️↔️", "Index & middle fingers sweeping side-to-side"),
    "WELCOME": ("🫲", "Open palm sweeping inward toward chest"),
    "ME": ("👈", "Point index finger inward toward yourself with other fingers curled"),
    "YOU": ("🫵", "Point index finger straight forward toward the camera"),
    "I AM FINE": ("✋ Chest", "Hold flat open hand horizontally across your upper chest"),
    "SORRY": ("✊🔄", "Rub closed fist in circles over your chest"),
    "WHAT": ("🤲", "Hold both open palms facing forward and sway side-to-side together"),
}

LIVE_DETECTABLE_WORDS = [
    "HELLO", "HELP", "THANK YOU", "GOOD", "BAD",
    "BYE", "YES", "NO", "WELCOME",
    "ME", "YOU", "I AM FINE", "SORRY", "WHAT",
]

DEFAULT_PREVIEW_SIGN = next(
    (w for w in LIVE_DETECTABLE_WORDS if w.replace(" ", "") in AUTHENTIC_RECORDED_SIGNS),
    "HELLO",
)

def get_demo_card(sign_name, width=290, height=195, dark_stage=False):
    upper_name = sign_name.upper().strip()
    clean_key = upper_name.replace(" ", "").replace("_", "")
    display_title = RECORDED_KEY_TO_LABEL.get(clean_key, upper_name)

    gif_file = AUTHENTIC_RECORDED_SIGNS.get(clean_key)
    if gif_file:
        _, desc = VISUAL_DEMOS.get(upper_name, ("🤟", "Authentic ISL Video Demonstration"))
        img_box = ft.Container(
            content=ft.Image(
                src=gif_file,
                width=width - 16,
                height=height - 46,
                fit=ft.BoxFit.CONTAIN,
                border_radius=10,
            ),
            bgcolor="#1E293B" if dark_stage else "#F8FAFC",
            border_radius=12,
            padding=4,
            alignment=ft.Alignment.CENTER,
        )
        return ft.Container(
            content=ft.Column(
                [
                    img_box,
                    ft.Text(
                        f"{display_title}: {desc}",
                        size=10.5,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_DARK,
                        text_align=ft.TextAlign.CENTER,
                        max_lines=2,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=3,
            ),
            width=width,
            height=height,
            bgcolor="white",
            border_radius=14,
            padding=5,
            alignment=ft.Alignment.CENTER,
        )

    letter_path = os.path.join(ASSETS_DIR, "letters", f"{upper_name}.png")
    if os.path.exists(letter_path):
        _, desc = VISUAL_DEMOS.get(upper_name, ("🤟", "Follow ISL hand shape"))
        return ft.Container(
            content=ft.Column(
                [
                    ft.Image(
                        src=f"letters/{upper_name}.png",
                        width=width - 16,
                        height=height - 44,
                        fit=ft.BoxFit.CONTAIN,
                        border_radius=10,
                    ),
                    ft.Text(
                        f"Letter {upper_name}: {desc}",
                        size=11,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_DARK,
                        text_align=ft.TextAlign.CENTER,
                        max_lines=2,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=3,
            ),
            width=width,
            height=height,
            bgcolor="white",
            border_radius=14,
            padding=5,
            alignment=ft.Alignment.CENTER,
        )

    emoji, desc = VISUAL_DEMOS.get(upper_name, ("🤟", "Perform this authentic ISL sign clearly"))
    return ft.Container(
        content=ft.Column(
            [
                ft.Text(emoji, size=42, text_align=ft.TextAlign.CENTER),
                ft.Text(f"ISL Sign: {display_title}", size=15.5, weight=ft.FontWeight.BOLD, color=PRIMARY),
                ft.Text(desc, size=11.5, weight=ft.FontWeight.W_600, color=TEXT_DARK, text_align=ft.TextAlign.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=5,
        ),
        width=width,
        height=height,
        bgcolor="#FFF0F5",
        border=ft.Border.all(1.5, PRIMARY),
        border_radius=14,
        padding=10,
        alignment=ft.Alignment.CENTER,
    )

# =========================================================
# SPATIO-TEMPORAL ISL 3D CLASSIFIER (14 LIVE WORDS)
# =========================================================

DYNAMIC_SIGNS = {"BYE", "YES", "NO", "WELCOME", "SORRY", "WHAT"}

def dist3d(p1, p2):
    return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2 + (p1.z - p2.z)**2)

def get_palm_scale(landmarks):
    return max(dist3d(landmarks[0], landmarks[9]), 0.05)

def get_extended_list(landmarks):
    palm = get_palm_scale(landmarks)
    thumb_ext = dist3d(landmarks[4], landmarks[5]) > (0.55 * palm) and abs(landmarks[4].x - landmarks[2].x) > (0.22 * palm)
    index_ext = landmarks[8].y < landmarks[6].y
    mid_ext   = landmarks[12].y < landmarks[10].y
    ring_ext  = landmarks[16].y < landmarks[14].y
    pinky_ext = landmarks[20].y < landmarks[18].y
    return [thumb_ext, index_ext, mid_ext, ring_ext, pinky_ext]

def is_fist_3d(landmarks):
    wrist = landmarks[0]
    palm = get_palm_scale(landmarks)
    curled = sum(1 for tip in (8, 12, 16, 20) if dist3d(landmarks[tip], wrist) < (1.32 * palm))
    return curled >= 3

def is_flat_palm_3d(landmarks):
    wrist = landmarks[0]
    extended = sum(1 for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)) if dist3d(landmarks[tip], wrist) > dist3d(landmarks[pip], wrist) * 1.10)
    return extended >= 3

def analyze_motion(motion_history, head_y_history=None):
    if len(motion_history) < 8:
        return None

    recent = list(motion_history)[-14:]
    xs = [item[1] for item in recent]
    ys = [item[2] for item in recent]
    avg_palm = sum(item[3] for item in recent) / len(recent)
    poses = [item[4] for item in recent]
    handedness = recent[-1][5]

    x_span = max(xs) - min(xs)
    y_span = max(ys) - min(ys)
    net_dx = xs[-1] - xs[0]

    x_reversals = 0
    last_dx = 0
    for i in range(1, len(xs)):
        dx = xs[i] - xs[i - 1]
        if abs(dx) > (0.085 * avg_palm):
            if last_dx != 0 and (dx * last_dx < 0):
                x_reversals += 1
            last_dx = dx

    y_reversals = 0
    last_dy = 0
    for i in range(1, len(ys)):
        dy = ys[i] - ys[i - 1]
        if abs(dy) > (0.040 * avg_palm):
            if last_dy != 0 and (dy * last_dy < 0):
                y_reversals += 1
            last_dy = dy

    open_ratio = poses.count("OPEN") / len(poses)
    fist_ratio = poses.count("FIST") / len(poses)
    two_ratio  = poses.count("TWO_FINGERS") / len(poses)

    # 1. WELCOME: Directional inward sweep toward center of body with open palm
    if open_ratio >= 0.55 and x_span > (0.68 * avg_palm):
        if (handedness == "Right" and net_dx < -(0.62 * avg_palm)) or \
           (handedness == "Left" and net_dx > (0.62 * avg_palm)):
            return "WELCOME"

    # 2. BYE: True back-and-forth wave in place
    if open_ratio >= 0.65 and x_span > (0.65 * avg_palm) and x_reversals >= 2 and abs(net_dx) < (0.55 * avg_palm):
        return "BYE"

    # 3. SORRY: Closed fist circular rubbing motion on chest (simultaneous X and Y oscillation)
    if fist_ratio >= 0.70 and x_span > (0.35 * avg_palm) and y_span > (0.35 * avg_palm) and (x_reversals >= 1 and y_reversals >= 1) and 0.32 < xs[-1] < 0.68 and 0.45 < ys[-1] < 0.85:
        return "SORRY"

    # 4. YES (Dual-Path):
    # Path A: Closed fist moving vertically up and down
    if fist_ratio >= 0.65 and y_span > (0.40 * avg_palm) and y_reversals >= 2 and y_span > (x_span * 1.15) and ys[-1] < 0.78:
        return "YES"

    # Path B: Closed fist held steady while nodding head vertically up and down
    if fist_ratio >= 0.70 and ys[-1] < 0.78 and head_y_history is not None and len(head_y_history) >= 8:
        hy = list(head_y_history)[-14:]
        h_span = max(hy) - min(hy)
        h_rev = 0
        last_hdy = 0
        for i in range(1, len(hy)):
            hdy = hy[i] - hy[i - 1]
            if abs(hdy) > 0.005:
                if last_hdy != 0 and (hdy * last_hdy < 0):
                    h_rev += 1
                last_hdy = hdy
        if h_span > 0.022 and h_rev >= 2:
            return "YES"

    # 5. NO: Index + middle fingers sweeping side-to-side horizontally
    if two_ratio >= 0.60 and x_span > (0.48 * avg_palm) and x_span > y_span:
        return "NO"

    return None

def classify_isl_sign(left_hand, right_hand, mode="WORDS", motion_history=None, head_y_history=None, two_hand_history=None):
    # --- TWO-HANDED SIGNS ---
    if left_hand is not None and right_hand is not None:
        if motion_history is not None:
            motion_history.clear()

        if left_hand[0].y > 0.92 and right_hand[0].y > 0.92:
            return None

        avg_palm = (get_palm_scale(left_hand) + get_palm_scale(right_hand)) / 2.0
        wrist_dist = dist3d(left_hand[0], right_hand[0])
        knuckle_dist = dist3d(left_hand[9], right_hand[9])

        l_flat = is_flat_palm_3d(left_hand)
        r_fist = is_fist_3d(right_hand)
        r_flat = is_flat_palm_3d(right_hand)
        l_fist = is_fist_3d(left_hand)

        # 1. WHAT: Both flat palms open & apart, swaying horizontally side-to-side together
        if l_flat and r_flat and wrist_dist > (1.30 * avg_palm):
            if two_hand_history is not None:
                mid_x = (left_hand[0].x + right_hand[0].x) / 2.0
                two_hand_history.append(mid_x)
                if len(two_hand_history) >= 8:
                    tx = list(two_hand_history)[-12:]
                    t_span = max(tx) - min(tx)
                    t_rev = 0
                    last_tdx = 0
                    for i in range(1, len(tx)):
                        tdx = tx[i] - tx[i - 1]
                        if abs(tdx) > (0.045 * avg_palm):
                            if last_tdx != 0 and (tdx * last_tdx < 0):
                                t_rev += 1
                            last_tdx = tdx
                    if t_span > (0.35 * avg_palm) and t_rev >= 2:
                        two_hand_history.clear()
                        return "WHAT"

        # 2. HELP: One fist resting on top of the other flat palm
        if (l_flat and r_fist and dist3d(right_hand[9], left_hand[9]) < (1.40 * avg_palm)) or \
           (r_flat and l_fist and dist3d(left_hand[9], right_hand[9]) < (1.40 * avg_palm)):
            return "HELP"

        # 3. THANK YOU: Both closed fists held near each other in front of chest
        if l_fist and r_fist and (wrist_dist < (2.10 * avg_palm) or knuckle_dist < (1.75 * avg_palm)) and (left_hand[0].y < 0.88):
            return "THANK YOU"

        return None

    if two_hand_history is not None:
        two_hand_history.clear()

    # --- SINGLE HAND SIGNS ---
    single = right_hand if right_hand is not None else left_hand
    handedness = "Right" if right_hand is not None else "Left"

    if single is not None:
        if single[0].y > 0.90:
            if motion_history is not None:
                motion_history.clear()
            return None

        ext = get_extended_list(single)
        palm = get_palm_scale(single)
        wrist = single[0]
        thumb_tip = single[4]
        index_mcp = single[5]
        index_tip = single[8]
        middle_tip = single[12]
        pinky_mcp = single[17]

        # 1. GOOD / BAD (Thumbs Up / Thumbs Down)
        thumb_extended_out = dist3d(thumb_tip, index_mcp) > (0.72 * palm)
        if is_fist_3d(single) and thumb_extended_out:
            if thumb_tip.y < (index_mcp.y - 0.30 * palm) and thumb_tip.y < (wrist.y - 0.42 * palm):
                if motion_history is not None:
                    motion_history.clear()
                return "GOOD"
            if thumb_tip.y > (wrist.y + 0.18 * palm) and thumb_tip.y > (pinky_mcp.y + 0.25 * palm):
                if motion_history is not None:
                    motion_history.clear()
                return "BAD"

        # 2. ME vs YOU (Single Index Finger Extended, Middle/Ring/Pinky Curled)
        only_index_extended = (
            dist3d(index_tip, wrist) > (1.35 * palm)
            and dist3d(middle_tip, wrist) < (1.20 * palm)
            and dist3d(single[16], wrist) < (1.20 * palm)
            and dist3d(single[20], wrist) < (1.20 * palm)
        )
        if only_index_extended:
            # ME: Index tip pointing inward toward chest center
            pointing_inward_x = (handedness == "Right" and index_tip.x < (wrist.x - 0.25 * palm)) or \
                                (handedness == "Left" and index_tip.x > (wrist.x + 0.25 * palm))
            if pointing_inward_x and 0.32 < index_tip.x < 0.68 and 0.45 < index_tip.y < 0.85:
                if motion_history is not None:
                    motion_history.clear()
                return "ME"

            # YOU: Index tip pointing straight forward toward the camera
            if index_tip.z < (wrist.z - 0.35 * palm) and abs(index_tip.x - wrist.x) < (0.45 * palm):
                if motion_history is not None:
                    motion_history.clear()
                return "YOU"

        if is_flat_palm_3d(single):
            pose_tag = "OPEN"
        elif is_fist_3d(single):
            pose_tag = "FIST"
        elif ext[1] and ext[2] and not ext[3] and not ext[4]:
            pose_tag = "TWO_FINGERS"
        else:
            pose_tag = "OTHER"

        if motion_history is not None:
            motion_history.append((time.time(), wrist.x, wrist.y, palm, pose_tag, handedness))
            motion_word = analyze_motion(motion_history, head_y_history=head_y_history)
            if motion_word is not None:
                return motion_word

        # 3. I AM FINE: Flat open hand held horizontally across the upper chest
        is_horizontal_chest_palm = (
            is_flat_palm_3d(single)
            and abs(middle_tip.y - wrist.y) < (0.48 * palm)
            and abs(middle_tip.x - wrist.x) > (0.65 * palm)
            and 0.34 < middle_tip.x < 0.66
            and 0.48 < wrist.y < 0.84
        )
        if is_horizontal_chest_palm:
            if motion_history is not None and len(motion_history) >= 7:
                recent_xs = [item[1] for item in list(motion_history)[-7:]]
                if (max(recent_xs) - min(recent_xs)) <= (0.25 * palm):
                    return "I AM FINE"

        # 4. HELLO: Upright open palm held still facing the camera (natural thumb or spread thumb)
        four_fingers_up = ext[1] and ext[2] and ext[3] and ext[4]
        is_upright_palm = (
            four_fingers_up
            and middle_tip.y < (wrist.y - 0.45 * palm)
            and abs(middle_tip.y - wrist.y) > abs(middle_tip.x - wrist.x)
            and wrist.y < 0.86
        )
        if is_upright_palm:
            if motion_history is not None and len(motion_history) >= 4:
                recent_items = list(motion_history)[-4:]
                recent_xs = [item[1] for item in recent_items]
                recent_ys = [item[2] for item in recent_items]
                if (max(recent_xs) - min(recent_xs)) <= (0.18 * palm) and (max(recent_ys) - min(recent_ys)) <= (0.18 * palm):
                    return "HELLO"
    else:
        if motion_history is not None:
            motion_history.clear()

    return None

# =========================================================
# APPLICATION CORE
# =========================================================

async def main(page: ft.Page):
    page.title = "Ishara — Authentic ISL Platform"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = BG
    page.window.width = 1040
    page.window.height = 780
    page.padding = 0
    page.assets_dir = ASSETS_DIR
    page.scroll = None

    def show_home():
        page.scroll = None
        page.controls.clear()
        page.add(
            ft.Container(
                content=build_home(),
                expand=True,
                gradient=ft.LinearGradient(
                    begin=ft.Alignment.TOP_LEFT,
                    end=ft.Alignment.BOTTOM_RIGHT,
                    colors=[SECONDARY, ACCENT_ORANGE, PRIMARY],
                ),
            )
        )
        page.update()

    async def show_splash():
        page.scroll = None
        logo_img = ft.Image(
            src="ishara.jpg",
            width=140,
            height=140,
            fit=ft.BoxFit.CONTAIN,
            border_radius=20,
            opacity=0,
            animate_opacity=400,
        )

        title_text = ft.Text(
            "ISHARA",
            size=44,
            weight=ft.FontWeight.BOLD,
            color=PRIMARY,
            opacity=0,
            animate_opacity=400,
        )

        subtitle_text = ft.Text(
            "Authentic Indian Sign Language (ISL) Platform",
            size=15,
            color=SECONDARY,
            italic=True,
            opacity=0,
            animate_opacity=400,
        )

        page.controls.clear()
        page.add(
            ft.Container(
                content=ft.Column(
                    [logo_img, ft.Container(height=8), title_text, subtitle_text],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
                bgcolor=BG,
            )
        )
        page.update()

        await asyncio.sleep(0.1)
        logo_img.opacity = 1
        page.update()

        await asyncio.sleep(0.35)
        title_text.opacity = 1
        page.update()

        await asyncio.sleep(0.25)
        subtitle_text.opacity = 1
        page.update()

        await asyncio.sleep(1.0)
        show_home()

    async def show_loading(build_and_start_fn):
        page.scroll = None
        msg_text = ft.Text(
            LOADING_MESSAGES[0],
            size=16,
            color="white",
            text_align=ft.TextAlign.CENTER,
        )

        page.controls.clear()
        page.add(
            ft.Container(
                content=ft.Column(
                    [
                        ft.ProgressRing(color="white", width=46, height=46, stroke_width=4),
                        ft.Container(height=16),
                        msg_text,
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
                gradient=ft.LinearGradient(
                    begin=ft.Alignment.TOP_LEFT,
                    end=ft.Alignment.BOTTOM_RIGHT,
                    colors=[SECONDARY, ACCENT_ORANGE, PRIMARY],
                ),
            )
        )
        page.update()

        for msg in LOADING_MESSAGES:
            msg_text.value = msg
            page.update()
            await asyncio.sleep(0.25)

        screen, start_fn = build_and_start_fn()
        page.controls.clear()
        page.add(screen)
        page.update()

        if start_fn:
            start_fn()

    def make_panel_card(title, subtitle, color, icon, icon_bg, on_click):
        return ft.Container(
            content=ft.Column(
                [
                    ft.Container(
                        content=ft.Icon(icon, size=36, color="white"),
                        width=68,
                        height=68,
                        bgcolor=icon_bg,
                        border_radius=34,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(title, size=19, weight=ft.FontWeight.BOLD, color="white", text_align=ft.TextAlign.CENTER),
                    ft.Text(subtitle, size=13, color="white", text_align=ft.TextAlign.CENTER),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
            ),
            width=250,
            height=210,
            bgcolor=color,
            border_radius=20,
            padding=16,
            alignment=ft.Alignment.CENTER,
            on_click=on_click,
            ink=True,
        )

    def build_home():
        header = ft.Column(
            [
                ft.Image(src="ishara.jpg", width=80, height=80, fit=ft.BoxFit.CONTAIN, border_radius=15),
                ft.Text("ISHARA", size=40, weight=ft.FontWeight.BOLD, color="white"),
                ft.Text("Authentic Indian Sign Language (ISL)", size=15, color="white", italic=True),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
        )

        panels = ft.Row(
            [
                make_panel_card("Understand Them", "ISL to Speech", SECONDARY, ft.Icons.RECORD_VOICE_OVER, ICON_BG_BLUE, lambda e: asyncio.create_task(show_loading(build_sign_to_speech_screen))),
                make_panel_card("Help Them Understand You", "Speech to ISL Signs", ACCENT_ORANGE, ft.Icons.MIC, ICON_BG_ORANGE, lambda e: asyncio.create_task(show_loading(build_speech_to_sign_screen))),
                make_panel_card("Learn Sign Language", "Practice Authentic ISL", PRIMARY, ft.Icons.SCHOOL, ICON_BG_PINK, lambda e: asyncio.create_task(show_loading(build_practice_screen))),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=20,
            wrap=True,
        )

        return ft.Container(
            content=ft.Column(
                [header, ft.Container(height=25), panels],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            padding=25,
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

    # =====================================================
    # PANEL 1: ISL TO SPEECH (14 LIVE-DETECTABLE WORDS)
    # =====================================================

    def build_sign_to_speech_screen():
        CAM_W, CAM_H = 445, 265
        WORDS_PER_SECTION = 6
        img_control = ft.Image(width=CAM_W, height=CAM_H, border_radius=12, src=PLACEHOLDER_IMG, fit=ft.BoxFit.CONTAIN, gapless_playback=True)
        hold_progress = ft.ProgressBar(width=CAM_W, value=0.0, color=SECONDARY, bgcolor="#ECEFF1", height=5)
        detected_badge = ft.Text("—", size=18, weight=ft.FontWeight.BOLD, color=SECONDARY, text_align=ft.TextAlign.CENTER)
        hint_caption = ft.Text("Hold one upright open palm still facing the camera for HELLO", size=12, weight=ft.FontWeight.W_600, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER)

        sentence_chips_row = ft.Row(
            controls=[ft.Text("...", size=15, weight=ft.FontWeight.BOLD, color=PRIMARY)],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        section_badge = ft.Text("1 / 1", size=11.5, weight=ft.FontWeight.BOLD, color=TEXT_DARK)
        sentence_buffer = []

        shared = {
            "running": True,
            "guide_open": True,
            "selected_guide_sign": DEFAULT_PREVIEW_SIGN,
            "latest_src": None,
            "buffer_dirty": False,
            "speaking_idx": -1,
            "current_section": 0,
            "detected_label": "—",
            "detected_color": SECONDARY,
            "hint_str": "Hold one upright open palm still facing the camera for HELLO",
            "hold_ratio": 0.0,
        }

        p1_help_dialog = ft.AlertDialog(
            modal=False,
            bgcolor="white",
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.LIGHTBULB_OUTLINE, color=SECONDARY, size=22),
                    ft.Text(f"How to Use ISL to Speech ({len(LIVE_DETECTABLE_WORDS)} Live Words)", size=17, weight=ft.FontWeight.BOLD, color=SECONDARY),
                ],
                spacing=8,
            ),
            content=ft.Column(
                [
                    ft.Text("1. Static & Pointing Signs (HELLO, HELP, THANK YOU, GOOD, BAD, ME, YOU, I AM FINE):", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Hold the gesture steady facing the camera until the progress bar fills.", size=12.5, color=TEXT_MUTED),
                    ft.Text("2. Two Ways to Sign YES:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Move a closed fist up & down — OR hold a closed fist steady and nod your head up & down.", size=12.5, color=TEXT_MUTED),
                    ft.Text("3. Other Motion Signs (BYE, NO, WELCOME, SORRY, WHAT):", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Wave open palm for BYE, sweep two fingers for NO, sweep palm inward for WELCOME, rub fist on chest for SORRY, or sway both open palms side-to-side for WHAT.", size=12.5, color=TEXT_MUTED),
                    ft.Text("4. Paged Output & Audio Playback:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Use < / > to browse sections. Click '🔊 Speak' to hear every word read aloud while advancing sections automatically.", size=12.5, color=TEXT_MUTED),
                ],
                tight=True,
                spacing=6,
                width=450,
            ),
            actions=[
                ft.Button("Got It", bgcolor=SECONDARY, color="white", on_click=lambda e: page.pop_dialog()),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        p1_help_btn = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.HELP_OUTLINE, size=14, color=SECONDARY),
                    ft.Text("Instructions", size=12, weight=ft.FontWeight.BOLD, color=SECONDARY),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=4,
            ),
            bgcolor="#E0F2FE",
            border=ft.Border.all(1, SECONDARY),
            padding=ft.Padding.symmetric(horizontal=10, vertical=5),
            border_radius=16,
            ink=True,
            on_click=lambda e: page.show_dialog(p1_help_dialog),
        )

        def get_total_sections():
            if not sentence_buffer:
                return 1
            return (len(sentence_buffer) - 1) // WORDS_PER_SECTION + 1

        def refresh_output_bar():
            total_sec = get_total_sections()
            if shared["current_section"] >= total_sec:
                shared["current_section"] = max(0, total_sec - 1)
            sec = shared["current_section"]
            section_badge.value = f"{sec + 1} / {total_sec}"

            if not sentence_buffer:
                sentence_chips_row.controls = [ft.Text("...", size=15, weight=ft.FontWeight.BOLD, color=PRIMARY)]
                return

            start_i = sec * WORDS_PER_SECTION
            end_i = min(start_i + WORDS_PER_SECTION, len(sentence_buffer))
            speaking_idx = shared["speaking_idx"]

            chips = []
            for idx in range(start_i, end_i):
                tok = sentence_buffer[idx]
                is_speaking = (idx == speaking_idx)
                is_latest = (speaking_idx == -1 and idx == len(sentence_buffer) - 1)

                if is_speaking:
                    bg_col = ACCENT_GOLD
                    txt_col = TEXT_DARK
                    border_col = ACCENT_ORANGE
                elif is_latest:
                    bg_col = PRIMARY
                    txt_col = "white"
                    border_col = PRIMARY
                else:
                    bg_col = "white"
                    txt_col = PRIMARY
                    border_col = PRIMARY

                chips.append(
                    ft.Container(
                        content=ft.Text(
                            tok,
                            size=13.5,
                            weight=ft.FontWeight.BOLD,
                            color=txt_col,
                        ),
                        bgcolor=bg_col,
                        padding=ft.Padding.symmetric(horizontal=11, vertical=4),
                        border_radius=10,
                        border=ft.Border.all(2 if is_speaking else 1, border_col),
                    )
                )
            sentence_chips_row.controls = chips

        def change_section(delta):
            if shared["speaking_idx"] != -1 or not sentence_buffer:
                return
            total_sec = get_total_sections()
            shared["current_section"] = max(0, min(total_sec - 1, shared["current_section"] + delta))
            refresh_output_bar()
            page.update()

        guide_preview_box = ft.Container(
            content=get_demo_card(DEFAULT_PREVIEW_SIGN, width=320, height=195, dark_stage=True),
            alignment=ft.Alignment.CENTER,
        )
        guide_chips_row = ft.Row(wrap=True, spacing=4, run_spacing=4, alignment=ft.MainAxisAlignment.CENTER)

        def select_guide_sign(sign_name):
            shared["selected_guide_sign"] = sign_name
            guide_preview_box.content = get_demo_card(sign_name, width=320, height=195, dark_stage=True)
            rebuild_guide_chips()
            page.update()

        def rebuild_guide_chips():
            chips = []
            for s in LIVE_DETECTABLE_WORDS:
                is_selected = (s == shared["selected_guide_sign"])
                chips.append(
                    ft.Container(
                        content=ft.Text(
                            s,
                            size=10,
                            weight=ft.FontWeight.BOLD,
                            color="white" if is_selected else TEXT_DARK,
                        ),
                        bgcolor=SECONDARY if is_selected else "#E2E8F0",
                        padding=ft.Padding.symmetric(horizontal=7, vertical=3),
                        border_radius=8,
                        ink=True,
                        on_click=lambda e, val=s: select_guide_sign(val),
                    )
                )
            guide_chips_row.controls = chips

        rebuild_guide_chips()

        guide_toggle_btn = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.VISIBILITY_OFF, size=14, color="white"),
                    ft.Text("Hide Guide", size=12, weight=ft.FontWeight.BOLD, color="white"),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=5,
            ),
            bgcolor="#334155",
            padding=ft.Padding.symmetric(horizontal=11, vertical=6),
            border_radius=16,
            ink=True,
        )

        guide_drawer = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.HELP_OUTLINE, size=14, color=SECONDARY),
                            ft.Text(f"HOW TO SIGN ({len(LIVE_DETECTABLE_WORDS)} LIVE WORDS)", size=11, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                            ft.Container(expand=True),
                            ft.IconButton(ft.Icons.CLOSE, icon_size=14, on_click=lambda e: toggle_guide(False), tooltip="Minimize Guide", padding=0),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    guide_chips_row,
                    guide_preview_box,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
            ),
            width=340,
            bgcolor="white",
            padding=8,
            border_radius=14,
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#12000000"),
            visible=True,
        )

        def toggle_guide(force_state=None):
            shared["guide_open"] = not shared["guide_open"] if force_state is None else force_state
            guide_drawer.visible = shared["guide_open"]
            guide_toggle_btn.content.controls[0].name = ft.Icons.VISIBILITY_OFF if shared["guide_open"] else ft.Icons.MENU_BOOK
            guide_toggle_btn.content.controls[1].value = "Hide Guide" if shared["guide_open"] else "Show Guide"
            page.update()

        guide_toggle_btn.on_click = lambda e: toggle_guide()

        def speak_tokens_karaoke(tokens):
            def run_karaoke():
                with SPEECH_LOCK:
                    if pythoncom is not None:
                        try:
                            pythoncom.CoInitialize()
                        except Exception:
                            pass
                    try:
                        import win32com.client
                        speaker = win32com.client.Dispatch("SAPI.SpVoice")
                        speaker.Rate = 0
                        speaker.Volume = 100

                        for idx, token in enumerate(tokens):
                            if not shared["running"]:
                                break
                            shared["speaking_idx"] = idx
                            shared["current_section"] = idx // WORDS_PER_SECTION
                            shared["buffer_dirty"] = True
                            shared["detected_label"] = f'🔊 Reading ({idx + 1}/{len(tokens)}): "{token}"'
                            shared["detected_color"] = ACCENT_ORANGE
                            speaker.Speak(token)
                            time.sleep(0.08)
                    except Exception:
                        for idx, token in enumerate(tokens):
                            if not shared["running"]:
                                break
                            shared["speaking_idx"] = idx
                            shared["current_section"] = idx // WORDS_PER_SECTION
                            shared["buffer_dirty"] = True
                            shared["detected_label"] = f'🔊 Reading ({idx + 1}/{len(tokens)}): "{token}"'
                            shared["detected_color"] = ACCENT_ORANGE
                            try:
                                eng = pyttsx3.init("sapi5")
                                eng.setProperty("rate", 140)
                                eng.say(token)
                                eng.runAndWait()
                                eng.stop()
                            except Exception as e:
                                print(f"Speech error: {e}")
                    finally:
                        shared["speaking_idx"] = -1
                        shared["current_section"] = max(0, get_total_sections() - 1)
                        shared["buffer_dirty"] = True
                        if pythoncom is not None:
                            try:
                                pythoncom.CoUninitialize()
                            except Exception:
                                pass
            threading.Thread(target=run_karaoke, daemon=True).start()

        def on_speak_click(e):
            if sentence_buffer and shared["speaking_idx"] == -1:
                speak_tokens_karaoke(list(sentence_buffer))

        def on_undo_click(e):
            if sentence_buffer and shared["speaking_idx"] == -1:
                sentence_buffer.pop()
                shared["current_section"] = max(0, get_total_sections() - 1)
                refresh_output_bar()
                page.update()

        def on_clear_click(e):
            if shared["speaking_idx"] == -1:
                sentence_buffer.clear()
                shared["current_section"] = 0
                refresh_output_bar()
                page.update()

        def cv_worker():
            with CAMERA_LOCK:
                hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.65, min_tracking_confidence=0.6)
                face_mesh = mp_face.FaceMesh(max_num_faces=1, refine_landmarks=False, min_detection_confidence=0.5, min_tracking_confidence=0.5)
                cap = cv2.VideoCapture(0)
                if not cap.isOpened():
                    shared["detected_label"] = "⚠️ Camera Not Detected"
                    shared["detected_color"] = "#D32F2F"
                    shared["hint_str"] = "Check webcam permissions or close other video apps"
                    hands.close()
                    face_mesh.close()
                    return

                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

                motion_history = deque(maxlen=15)
                head_y_history = deque(maxlen=15)
                two_hand_history = deque(maxlen=12)
                last_sign = None
                hold_start = None
                added_this_hold = False
                cooldown_until = 0.0
                last_added_sign = None
                wait_for_drop_after_motion = False
                none_streak = 0

                HOLD_DURATION = 0.70
                COOLDOWN_DELAY = 0.95

                while shared["running"]:
                    success, frame = cap.read()
                    if not success:
                        time.sleep(0.03)
                        continue

                    frame = cv2.flip(frame, 1)
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    result = hands.process(rgb_frame)
                    face_res = face_mesh.process(rgb_frame)

                    if face_res.multi_face_landmarks:
                        nose_y = face_res.multi_face_landmarks[0].landmark[1].y
                        head_y_history.append(nose_y)

                    left_hand = None
                    right_hand = None

                    if result.multi_hand_landmarks and result.multi_handedness:
                        for hand_landmarks, hand_info in zip(result.multi_hand_landmarks, result.multi_handedness):
                            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS, LANDMARK_STYLE, CONNECTION_STYLE)
                            if hand_info.classification[0].label == "Left":
                                left_hand = hand_landmarks.landmark
                            else:
                                right_hand = hand_landmarks.landmark

                    now = time.time()

                    if left_hand is None and right_hand is None:
                        none_streak += 1
                        if none_streak >= 10:
                            last_added_sign = None
                            wait_for_drop_after_motion = False
                            motion_history.clear()
                            two_hand_history.clear()
                    else:
                        none_streak = 0

                    if wait_for_drop_after_motion:
                        if now >= cooldown_until and shared["speaking_idx"] == -1:
                            shared["detected_label"] = "Lower hand briefly before next sign"
                            shared["detected_color"] = TEXT_MUTED
                            shared["hint_str"] = "Drop hand out of frame to reset"
                        detected_word = None
                    else:
                        detected_word = None if now < cooldown_until else classify_isl_sign(
                            left_hand, right_hand, mode="WORDS", motion_history=motion_history, head_y_history=head_y_history, two_hand_history=two_hand_history
                        )

                    if detected_word is not None:
                        none_streak = 0
                        if detected_word == last_added_sign:
                            if shared["speaking_idx"] == -1:
                                shared["detected_label"] = f'✓ "{detected_word}" logged — drop hands'
                                shared["detected_color"] = "#2E7D32"
                                shared["hint_str"] = "Lower hands briefly before signing again"
                            shared["hold_ratio"] = 0.0
                            last_sign = None
                            hold_start = None
                        elif detected_word in DYNAMIC_SIGNS:
                            sentence_buffer.append(detected_word)
                            shared["current_section"] = (len(sentence_buffer) - 1) // WORDS_PER_SECTION
                            shared["buffer_dirty"] = True
                            shared["detected_label"] = f'✓ MOTION SIGN: "{detected_word}"'
                            shared["detected_color"] = "#2E7D32"
                            shared["hint_str"] = "Lower hand briefly before next sign"
                            last_added_sign = detected_word
                            wait_for_drop_after_motion = True
                            cooldown_until = now + COOLDOWN_DELAY
                            motion_history.clear()
                            two_hand_history.clear()
                            shared["hold_ratio"] = 1.0
                        else:
                            if shared["speaking_idx"] == -1:
                                shared["detected_label"] = f'WORD: "{detected_word}"'
                                shared["detected_color"] = SECONDARY
                                shared["hint_str"] = "Hold steady..."

                            if detected_word == last_sign:
                                target_hold = 0.35 if detected_word == "HELLO" else HOLD_DURATION
                                elapsed = now - hold_start
                                shared["hold_ratio"] = min(elapsed / target_hold, 1.0)
                                if elapsed >= target_hold and not added_this_hold:
                                    sentence_buffer.append(detected_word)
                                    shared["current_section"] = (len(sentence_buffer) - 1) // WORDS_PER_SECTION
                                    shared["buffer_dirty"] = True
                                    shared["detected_label"] = f'✓ ADDED "{detected_word}"'
                                    shared["detected_color"] = "#2E7D32"
                                    added_this_hold = True
                                    last_added_sign = detected_word
                                    cooldown_until = now + COOLDOWN_DELAY
                                    shared["hold_ratio"] = 0.0
                            else:
                                last_sign = detected_word
                                hold_start = now
                                added_this_hold = False
                                shared["hold_ratio"] = 0.0
                    elif not wait_for_drop_after_motion:
                        last_sign = None
                        hold_start = None
                        added_this_hold = False
                        shared["hold_ratio"] = 0.0
                        if now >= cooldown_until and shared["speaking_idx"] == -1:
                            shared["detected_label"] = "Ready — Show ISL Word Sign"
                            shared["detected_color"] = TEXT_MUTED
                            shared["hint_str"] = "Hold one upright open palm still facing the camera for HELLO"

                    small_frame = cv2.resize(frame, (CAM_W, CAM_H))
                    _, buffer = cv2.imencode(".jpg", small_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    shared["latest_src"] = f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"
                    time.sleep(0.03)

                cap.release()
                hands.close()
                face_mesh.close()

        async def ui_updater():
            while shared["running"]:
                if shared["latest_src"]:
                    img_control.src = shared["latest_src"]
                hold_progress.value = shared["hold_ratio"]
                detected_badge.value = shared["detected_label"]
                detected_badge.color = shared["detected_color"]
                hint_caption.value = shared["hint_str"]

                if shared["buffer_dirty"]:
                    shared["buffer_dirty"] = False
                    refresh_output_bar()

                page.update()
                await asyncio.sleep(0.03)

        def go_back(e):
            shared["running"] = False
            show_home()

        def start_camera():
            threading.Thread(target=cv_worker, daemon=True).start()
            asyncio.create_task(ui_updater())

        camera_card = ft.Container(
            content=ft.Column([img_control, hold_progress, ft.Container(height=1), detected_badge, hint_caption], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=1),
            bgcolor="white", padding=8, border_radius=14, shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#12000000"),
        )

        top_prompt_banner = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.PAN_TOOL_ALT, size=15, color=SECONDARY),
                    ft.Text(
                        "Show a sign to the camera — e.g., hold one upright open palm still for HELLO",
                        size=12.5,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_DARK,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
            ),
            bgcolor="#E0F2FE",
            padding=ft.Padding.symmetric(horizontal=14, vertical=5),
            border_radius=10,
        )

        screen = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, icon_size=20),
                            ft.Text("Understand Them — Authentic ISL", size=19, weight=ft.FontWeight.BOLD, color=SECONDARY),
                            ft.Container(expand=True),
                            p1_help_btn,
                            guide_toggle_btn,
                        ],
                        spacing=6,
                    ),
                    top_prompt_banner,
                    ft.Row(
                        [camera_card, guide_drawer],
                        alignment=ft.MainAxisAlignment.CENTER,
                        vertical_alignment=ft.CrossAxisAlignment.START,
                        spacing=14,
                        wrap=False,
                    ),
                    ft.Container(
                        content=ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text("Output:", size=14, weight=ft.FontWeight.BOLD, color=TEXT_DARK),
                                        ft.IconButton(
                                            ft.Icons.CHEVRON_LEFT,
                                            icon_size=20,
                                            tooltip="Previous Section",
                                            padding=0,
                                            on_click=lambda e: change_section(-1),
                                        ),
                                        ft.Container(
                                            content=sentence_chips_row,
                                            width=590,
                                            height=42,
                                            bgcolor="white",
                                            border_radius=10,
                                            border=ft.Border.all(1.2, "#94A3B8"),
                                            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                                            alignment=ft.Alignment.CENTER_LEFT,
                                        ),
                                        ft.IconButton(
                                            ft.Icons.CHEVRON_RIGHT,
                                            icon_size=20,
                                            tooltip="Next Section",
                                            padding=0,
                                            on_click=lambda e: change_section(1),
                                        ),
                                        ft.Container(
                                            content=section_badge,
                                            bgcolor="#DBEAFE",
                                            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                                            border_radius=8,
                                        ),
                                    ],
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    spacing=4,
                                ),
                                ft.Row([
                                    ft.Button("🔊 Speak", bgcolor=SECONDARY, color="white", on_click=on_speak_click),
                                    ft.Button("⌫ Undo Last", bgcolor=ACCENT_ORANGE, color="white", on_click=on_undo_click),
                                    ft.Button("✕ Clear All", bgcolor=PRIMARY, color="white", on_click=on_clear_click),
                                ], alignment=ft.MainAxisAlignment.CENTER, spacing=12),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6,
                        ),
                        bgcolor="#EBF5FB", padding=10, border_radius=12, width=815,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=12, expand=True, bgcolor=BG,
        )

        return screen, start_camera

    # =====================================================
    # PANEL 2: SPEECH TO ISL
    # =====================================================

    def build_speech_to_sign_screen():
        import speech_recognition as sr

        heard_text = ft.Text("", size=14, weight=ft.FontWeight.BOLD, color=TEXT_DARK, text_align=ft.TextAlign.CENTER, visible=False)
        active_badge = ft.Text("", size=14.5, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER)

        sign_display_area = ft.Container(
            content=get_demo_card(DEFAULT_PREVIEW_SIGN, width=440, height=275, dark_stage=True),
            width=440,
            height=275,
            alignment=ft.Alignment.CENTER,
            bgcolor="white",
            border_radius=18,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=12, color="#15000000"),
        )

        replay_button = ft.Button(
            content=ft.Text("↺ Replay Sequence", color="white", weight=ft.FontWeight.BOLD),
            bgcolor=SECONDARY,
            visible=False,
        )

        mic_button = ft.Container(
            content=ft.Icon(ft.Icons.MIC, size=30, color="white"),
            width=58, height=58, bgcolor=ACCENT_ORANGE, border_radius=29,
            alignment=ft.Alignment.CENTER, ink=True, tooltip="Speak via Microphone",
        )

        text_input = ft.TextField(
            hint_text="Type a sentence (e.g. Hello how are you)...",
            hint_style=ft.TextStyle(color="#64748B", weight=ft.FontWeight.W_500),
            text_style=ft.TextStyle(color=TEXT_DARK, weight=ft.FontWeight.BOLD, size=14.5),
            color=TEXT_DARK,
            width=340,
            height=44,
            border_radius=12,
            border_color=PRIMARY,
            bgcolor="white",
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
        )

        state = {"running": True, "listening": False, "last_words": [], "play_id": 0, "selected_chip": ""}
        recognizer = sr.Recognizer()
        recognizer.dynamic_energy_threshold = True
        recognizer.pause_threshold = 0.55
        recognizer.phrase_threshold = 0.15
        recognizer.non_speaking_duration = 0.25

        p2_help_dialog = ft.AlertDialog(
            modal=False,
            bgcolor="white",
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.LIGHTBULB_OUTLINE, color=ACCENT_ORANGE, size=22),
                    ft.Text("How Speech & Text to ISL Works", size=17, weight=ft.FontWeight.BOLD, color=ACCENT_ORANGE),
                ],
                spacing=8,
            ),
            content=ft.Column(
                [
                    ft.Text("1. Speak or Type Above:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Tap the orange microphone button to speak a sentence, or type directly into the text box and press Enter or 'Sign It'.", size=12.5, color=TEXT_MUTED),
                    ft.Text("2. Full ISL Video Signs + Letter-by-Letter Fingerspelling:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Words and phrases in our recorded ISL video library play as full video clips. Words without a full video clip automatically demonstrate letter-by-letter in ISL.", size=12.5, color=TEXT_MUTED),
                    ft.Text("3. Browse All Signs ('More ▾'):", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Tap 'More (All Signs) ▾' to browse every available ISL sign and play any word with one tap.", size=12.5, color=TEXT_MUTED),
                ],
                tight=True,
                spacing=6,
                width=430,
            ),
            actions=[
                ft.Button("Got It", bgcolor=ACCENT_ORANGE, color="white", on_click=lambda e: page.pop_dialog()),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        p2_help_btn = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.HELP_OUTLINE, size=14, color=ACCENT_ORANGE),
                    ft.Text("Instructions", size=12, weight=ft.FontWeight.BOLD, color=ACCENT_ORANGE),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=4,
            ),
            bgcolor="#FFF3E0",
            border=ft.Border.all(1, ACCENT_ORANGE),
            padding=ft.Padding.symmetric(horizontal=10, vertical=5),
            border_radius=16,
            ink=True,
            on_click=lambda e: page.show_dialog(p2_help_dialog),
        )

        def recognize_from_microphone():
            try:
                with sr.Microphone() as source:
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=5)
                text = recognizer.recognize_google(audio, language="en-IN")
                return {"type": "success", "text": text}
            except Exception as ex:
                return {"type": "error", "text": str(ex)}

        async def play_sentence(words):
            state["play_id"] += 1
            current_play_id = state["play_id"]
            replay_button.visible = False
            page.update()

            total_words = len(words)
            for w_idx, word in enumerate(words):
                if not state["running"] or state["play_id"] != current_play_id:
                    return

                clean_lookup = word.upper().replace(" ", "").replace("_", "")
                display_word = RECORDED_KEY_TO_LABEL.get(clean_lookup, word).upper()
                video_filename = AUTHENTIC_RECORDED_SIGNS.get(clean_lookup)

                if video_filename:
                    active_badge.value = f'Word {w_idx + 1} of {total_words}: "{display_word}" (Full Video Sign)'
                    sign_display_area.content = ft.Container(
                        content=ft.Column(
                            [
                                ft.Container(
                                    content=ft.Image(
                                        src=video_filename,
                                        width=424,
                                        height=225,
                                        fit=ft.BoxFit.CONTAIN,
                                        border_radius=12,
                                    ),
                                    bgcolor="#1E293B",
                                    border_radius=14,
                                    padding=4,
                                    alignment=ft.Alignment.CENTER,
                                ),
                                ft.Text(
                                    f'ISL Sign: "{display_word}"',
                                    size=12.5,
                                    weight=ft.FontWeight.BOLD,
                                    color=TEXT_DARK,
                                    text_align=ft.TextAlign.CENTER,
                                ),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            alignment=ft.MainAxisAlignment.CENTER,
                            spacing=4,
                        ),
                        width=440,
                        height=275,
                        bgcolor="white",
                        padding=6,
                        alignment=ft.Alignment.CENTER,
                    )
                    page.update()
                    await asyncio.sleep(2.3)
                else:
                    letters = [c for c in display_word if c.isalpha()]
                    char_delay = 1.2 if len(letters) == 1 else 0.85

                    for l_idx, char in enumerate(letters):
                        if not state["running"] or state["play_id"] != current_play_id:
                            return
                        active_badge.value = f'Word {w_idx + 1} of {total_words}: "{display_word}" ➔ [{char}] ({l_idx + 1}/{len(letters)})'
                        sign_display_area.content = get_demo_card(char, width=440, height=275, dark_stage=True)
                        page.update()
                        await asyncio.sleep(char_delay)

                await asyncio.sleep(0.30)

            if state["play_id"] == current_play_id:
                active_badge.value = "✓ Demonstration Complete"
                replay_button.visible = True
                page.update()

        QUICK_PHRASES = [
            p for p in ["Hello", "How Are You", "Good Morning", "Good Evening", "Welcome", "Bye", "Yes"]
            if p.upper().replace(" ", "") in AUTHENTIC_RECORDED_SIGNS
        ] or ALL_RECORDED_LABELS[:6]

        quick_chip_containers = {}

        def update_chip_highlights():
            sel = state["selected_chip"].upper()
            for phrase, chip_box in quick_chip_containers.items():
                is_active = (phrase.upper() == sel)
                chip_box.bgcolor = ACCENT_ORANGE if is_active else "#FFF3E0"
                chip_box.content.color = "white" if is_active else ACCENT_ORANGE

        def trigger_text_demonstration(raw_text, selected_label=None):
            spoken_text = raw_text.upper().strip()
            if not spoken_text:
                return
            state["selected_chip"] = selected_label if selected_label is not None else spoken_text
            update_chip_highlights()

            text_input.value = spoken_text
            heard_text.value = f'Demonstrating: "{spoken_text}"'
            heard_text.color = "#166534"
            heard_text.visible = True
            active_badge.value = f'Loading: "{spoken_text}"...'
            clean_words = parse_spoken_text_to_signs(spoken_text)
            state["last_words"] = clean_words
            page.update()
            if clean_words:
                asyncio.create_task(play_sentence(clean_words))

        def pick_from_catalog(phrase):
            page.pop_dialog()
            trigger_text_demonstration(phrase, selected_label=phrase)

        FALLBACK_EXTRAS = [w for w in ["Help", "Thank You"] if w.upper().replace(" ", "") not in AUTHENTIC_RECORDED_SIGNS]
        catalog_ordered = ALL_RECORDED_LABELS + FALLBACK_EXTRAS

        def build_catalog_dialog():
            sel = state["selected_chip"].upper()
            return ft.AlertDialog(
                modal=False,
                bgcolor="white",
                title=ft.Row(
                    [
                        ft.Icon(ft.Icons.VIDEO_LIBRARY, color=PRIMARY, size=20),
                        ft.Text(f"All ISL Signs ({len(catalog_ordered)})", size=16, weight=ft.FontWeight.BOLD, color=PRIMARY),
                    ],
                    spacing=8,
                ),
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Container(
                                        content=ft.Text(
                                            item,
                                            size=12,
                                            weight=ft.FontWeight.BOLD if item.upper() == sel else ft.FontWeight.W_600,
                                            color="white" if item.upper() == sel else TEXT_DARK,
                                        ),
                                        bgcolor=PRIMARY if item.upper() == sel else "#FFF0F5",
                                        border=ft.Border.all(1.2, PRIMARY),
                                        padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                                        border_radius=12,
                                        ink=True,
                                        on_click=lambda e, p=item: pick_from_catalog(p),
                                    )
                                    for item in catalog_ordered
                                ],
                                wrap=True,
                                spacing=6,
                                run_spacing=6,
                            )
                        ],
                        scroll=ft.ScrollMode.AUTO,
                    ),
                    width=480,
                    height=260,
                ),
                actions=[
                    ft.Button("Close", bgcolor="#475569", color="white", on_click=lambda e: page.pop_dialog()),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )

        text_input.on_submit = lambda e: trigger_text_demonstration(text_input.value)
        send_text_btn = ft.Button(
            "Sign It",
            bgcolor=PRIMARY,
            color="white",
            on_click=lambda e: trigger_text_demonstration(text_input.value),
        )

        quick_chip_controls = []
        for p in QUICK_PHRASES:
            box = ft.Container(
                content=ft.Text(p, size=11.5, weight=ft.FontWeight.W_600, color=ACCENT_ORANGE),
                bgcolor="#FFF3E0",
                border=ft.Border.all(1, ACCENT_ORANGE),
                padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                border_radius=12,
                ink=True,
                on_click=lambda e, phrase=p: trigger_text_demonstration(phrase, selected_label=phrase),
            )
            quick_chip_containers[p] = box
            quick_chip_controls.append(box)

        quick_chip_controls.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Text(f"More ({len(catalog_ordered)} Signs)", size=11.5, weight=ft.FontWeight.BOLD, color="white"),
                        ft.Icon(ft.Icons.EXPAND_MORE, size=14, color="white"),
                    ],
                    spacing=2,
                    tight=True,
                ),
                bgcolor=PRIMARY,
                padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                border_radius=12,
                ink=True,
                on_click=lambda e: page.show_dialog(build_catalog_dialog()),
            )
        )

        quick_chips = ft.Row(
            quick_chip_controls,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
            wrap=True,
        )

        async def listen_once():
            if state["listening"]:
                return
            state["listening"] = True
            mic_button.bgcolor = SECONDARY
            heard_text.value = "● Listening... speak into your microphone now"
            heard_text.color = SECONDARY
            heard_text.visible = True
            active_badge.value = ""
            replay_button.visible = False
            page.update()

            result = await asyncio.to_thread(recognize_from_microphone)
            if not state["running"]:
                return

            if result["type"] == "success":
                spoken_text = result["text"].upper().strip()
                trigger_text_demonstration(spoken_text)
            else:
                heard_text.value = "Didn't catch that — speak closer to mic or type above."
                heard_text.color = "#D32F2F"
                heard_text.visible = True
                page.update()

            state["listening"] = False
            mic_button.bgcolor = ACCENT_ORANGE
            page.update()

        mic_button.on_click = lambda e: asyncio.create_task(listen_once())
        replay_button.on_click = lambda e: asyncio.create_task(play_sentence(state["last_words"]))

        def go_back(e):
            state["running"] = False
            show_home()

        screen = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, icon_size=20),
                            ft.Text("Help Them Understand You", size=21, weight=ft.FontWeight.BOLD, color=ACCENT_ORANGE),
                            ft.Container(expand=True),
                            p2_help_btn,
                        ],
                        spacing=4,
                    ),
                    ft.Text("Speech & Text to ISL Demonstration", size=23, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER),
                    ft.Text("Speak into the mic or type a sentence above to see its ISL demonstration", size=13, weight=ft.FontWeight.W_600, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER),
                    ft.Row([mic_button, text_input, send_text_btn], alignment=ft.MainAxisAlignment.CENTER, spacing=10),
                    quick_chips,
                    heard_text,
                    active_badge,
                    sign_display_area,
                    replay_button,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=14, expand=True, bgcolor=BG,
        )

        return screen, None

    # =====================================================
    # PANEL 3: LEARN ISL (14 LIVE-VERIFIED SIGNS + CONFETTI CELEBRATION)
    # =====================================================

    def build_practice_screen():
        CAM_W, CAM_H = 480, 290
        img_control = ft.Image(width=CAM_W, height=CAM_H, border_radius=14, src=PLACEHOLDER_IMG, fit=ft.BoxFit.CONTAIN, gapless_playback=True)
        hold_progress = ft.ProgressBar(width=CAM_W, value=0.0, color=PRIMARY, bgcolor="#ECEFF1", height=6)
        target_text = ft.Text("", size=25, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER)
        coach_banner = ft.Text("", size=13, weight=ft.FontWeight.W_600, color=TEXT_MUTED, text_align=ft.TextAlign.CENTER)
        feedback_text = ft.Text("", size=17, weight=ft.FontWeight.BOLD, opacity=0, animate_opacity=300, text_align=ft.TextAlign.CENTER)
        hint_text = ft.Text("", size=13, weight=ft.FontWeight.W_600, color=SECONDARY, opacity=0, animate_opacity=300, text_align=ft.TextAlign.CENTER)

        mastery_progress = ft.ProgressBar(width=200, value=0.0, color=PRIMARY, bgcolor="#CBD5E1", height=8)
        score_text = ft.Text(f"Mastered: 0 / {len(LIVE_DETECTABLE_WORDS)}", size=13, color=TEXT_DARK, weight=ft.FontWeight.BOLD)
        streak_badge = ft.Container(
            content=ft.Text("🔥 Streak: 0", size=12.5, weight=ft.FontWeight.BOLD, color=ACCENT_ORANGE),
            bgcolor="#FFF3E0",
            border=ft.Border.all(1.2, ACCENT_ORANGE),
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            border_radius=12,
        )

        state = {
            "running": True,
            "camera_active": False,
            "index": 0,
            "completed": set(),
            "streak": 0,
            "celebrated": False,
            "latest_src": None,
            "awaiting_next": False,
            "feedback": None,
            "hold_ratio": 0.0,
            "quiz_start_time": 0.0,
        }

        CONFETTI_COLORS = [
            PRIMARY, SECONDARY, ACCENT_GOLD, ACCENT_ORANGE,
            "#22C55E", "#A855F7", "#EC4899", "#38BDF8",
        ]
        confetti_layer = ft.Stack(controls=[], expand=True, visible=False)

        async def trigger_confetti_burst():
            particles = []
            for i in range(44):
                is_circle = (i % 3 == 0)
                is_diamond = (i % 4 == 1)
                w = 8 if is_circle else (9 if is_diamond else random.choice([7, 10, 12]))
                h = 8 if is_circle else (9 if is_diamond else random.choice([5, 6, 8]))
                p = ft.Container(
                    width=w,
                    height=h,
                    bgcolor=random.choice(CONFETTI_COLORS),
                    border_radius=4 if is_circle else 2,
                    left=480 + random.uniform(-35, 35),
                    top=210 + random.uniform(-20, 20),
                    opacity=1.0,
                    rotate=0.78 if is_diamond else 0.0,
                    animate_position=1100,
                    animate_opacity=600,
                    animate_rotation=1100,
                )
                particles.append(p)

            confetti_layer.controls = particles
            confetti_layer.visible = True
            page.update()
            await asyncio.sleep(0.05)

            for p in particles:
                p.left = random.uniform(70, 930)
                p.top = random.uniform(45, 650)
                p.rotate = random.uniform(-6.28, 6.28)
            page.update()

            await asyncio.sleep(0.95)
            for p in particles:
                p.opacity = 0.0
            page.update()

            await asyncio.sleep(0.65)
            confetti_layer.visible = False
            confetti_layer.controls = []
            page.update()

        celebration_stats_text = ft.Text(
            f"You mastered all {len(LIVE_DETECTABLE_WORDS)} ISL signs!",
            size=14,
            weight=ft.FontWeight.BOLD,
            color="#92400E",
            text_align=ft.TextAlign.CENTER,
        )

        celebration_dialog = ft.AlertDialog(
            modal=False,
            bgcolor="white",
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.EMOJI_EVENTS, color=ACCENT_GOLD, size=28),
                    ft.Text("All Signs Mastered! 🎉", size=19, weight=ft.FontWeight.BOLD, color=PRIMARY),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
            ),
            content=ft.Column(
                [
                    ft.Text("✨ 🏆 ✨", size=34, text_align=ft.TextAlign.CENTER),
                    ft.Container(
                        content=celebration_stats_text,
                        bgcolor="#FEF3C7",
                        border=ft.Border.all(1.2, ACCENT_GOLD),
                        border_radius=12,
                        padding=ft.Padding.symmetric(horizontal=14, vertical=8),
                    ),
                    ft.Text(
                        "Tap any sign at the top to keep practicing, or reset to run through the full set again.",
                        size=12.5,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_MUTED,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
                spacing=10,
                width=380,
            ),
            actions=[
                ft.Button(
                    "Keep Reviewing",
                    bgcolor=SECONDARY,
                    color="white",
                    on_click=lambda e: page.pop_dialog(),
                ),
                ft.Button(
                    "Reset & Replay All",
                    bgcolor=PRIMARY,
                    color="white",
                    on_click=lambda e: (page.pop_dialog(), on_reset_progress(e)),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.CENTER,
        )

        celebration_banner = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.EMOJI_EVENTS, color=ACCENT_ORANGE, size=18),
                    ft.Text(
                        f"🎉 Amazing! All {len(LIVE_DETECTABLE_WORDS)} / {len(LIVE_DETECTABLE_WORDS)} ISL Signs Mastered! (Tap for confetti)",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color="#92400E",
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
            ),
            bgcolor="#FEF3C7",
            border=ft.Border.all(1.5, ACCENT_GOLD),
            padding=ft.Padding.symmetric(horizontal=14, vertical=5),
            border_radius=12,
            visible=False,
            ink=True,
            on_click=lambda e: asyncio.create_task(trigger_confetti_burst()),
        )

        p3_help_dialog = ft.AlertDialog(
            modal=False,
            bgcolor="white",
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.LIGHTBULB_OUTLINE, color=PRIMARY, size=22),
                    ft.Text(f"How to Practice & Learn ISL ({len(LIVE_DETECTABLE_WORDS)} Signs)", size=17, weight=ft.FontWeight.BOLD, color=PRIMARY),
                ],
                spacing=8,
            ),
            content=ft.Column(
                [
                    ft.Text(f"1. Pick Any of the {len(LIVE_DETECTABLE_WORDS)} ISL Signs:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text(f"   All {len(LIVE_DETECTABLE_WORDS)} camera-verified signs are displayed at the top—tap any sign to jump directly to it or practice in order.", size=12.5, color=TEXT_MUTED),
                    ft.Text("2. Study & Test Yourself on Camera:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Watch the sign guide first, then click 'I've Got It — Test Me!' to perform it live on your webcam and build your streak.", size=12.5, color=TEXT_MUTED),
                    ft.Text("3. Automatic Progression:", weight=ft.FontWeight.BOLD, size=13, color=TEXT_DARK),
                    ft.Text("   Once you nail a sign, Ishara marks it with a ✓ and automatically advances you to the next sign.", size=12.5, color=TEXT_MUTED),
                ],
                tight=True,
                spacing=6,
                width=430,
            ),
            actions=[
                ft.Button("Got It", bgcolor=PRIMARY, color="white", on_click=lambda e: page.pop_dialog()),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )

        p3_help_btn = ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.HELP_OUTLINE, size=14, color=PRIMARY),
                    ft.Text("Instructions", size=12, weight=ft.FontWeight.BOLD, color=PRIMARY),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=4,
            ),
            bgcolor="#FCE7F3",
            border=ft.Border.all(1, PRIMARY),
            padding=ft.Padding.symmetric(horizontal=10, vertical=5),
            border_radius=16,
            ink=True,
            on_click=lambda e: page.show_dialog(p3_help_dialog),
        )

        study_demo_container = ft.Container()
        all_signs_row = ft.Row(wrap=True, spacing=5, run_spacing=5, alignment=ft.MainAxisAlignment.CENTER)

        def jump_to_sign(idx):
            if state["awaiting_next"]:
                return
            state["index"] = idx % len(LIVE_DETECTABLE_WORDS)
            state["camera_active"] = False
            study_card.visible = True
            camera_container.visible = False
            feedback_text.opacity = 0
            hint_text.opacity = 0
            state["hold_ratio"] = 0.0
            set_target()
            page.update()

        def rebuild_all_signs_bar():
            chips = []
            for idx, word in enumerate(LIVE_DETECTABLE_WORDS):
                is_current = (idx == state["index"])
                is_done = (word in state["completed"])
                label_txt = f"✓ {word}" if is_done else word

                if is_current:
                    bg_c = PRIMARY
                    fg_c = "white"
                    bd_c = PRIMARY
                elif is_done:
                    bg_c = "#DCFCE7"
                    fg_c = "#166534"
                    bd_c = "#22C55E"
                else:
                    bg_c = "white"
                    fg_c = TEXT_DARK
                    bd_c = "#94A3B8"

                chips.append(
                    ft.Container(
                        content=ft.Text(label_txt, size=11, weight=ft.FontWeight.BOLD, color=fg_c),
                        bgcolor=bg_c,
                        border=ft.Border.all(1.3, bd_c),
                        padding=ft.Padding.symmetric(horizontal=9, vertical=4),
                        border_radius=12,
                        ink=True,
                        on_click=lambda e, i=idx: jump_to_sign(i),
                    )
                )
            all_signs_row.controls = chips

        def update_mastery_ui():
            done_count = len(state["completed"])
            total_count = len(LIVE_DETECTABLE_WORDS)
            score_text.value = f"Mastered: {done_count} / {total_count}"
            mastery_progress.value = min(done_count / max(total_count, 1), 1.0)
            streak_badge.content.value = f"🔥 Streak: {state['streak']}"
            celebration_banner.visible = (done_count >= total_count)

        def set_target():
            state["index"] = state["index"] % len(LIVE_DETECTABLE_WORDS)
            word = LIVE_DETECTABLE_WORDS[state["index"]]
            target_text.value = word
            study_demo_container.content = get_demo_card(word, width=440, height=195, dark_stage=True)

            is_already_mastered = word in state["completed"]
            skip_study_btn.content.controls[0].value = "Next ➔" if is_already_mastered else "Skip ⏭"
            coach_banner.value = f"Watch how '{word}' is performed, then test yourself live on camera!"
            rebuild_all_signs_bar()
            update_mastery_ui()

        def on_skip_sign(e):
            if state["awaiting_next"]:
                return
            state["index"] = (state["index"] + 1) % len(LIVE_DETECTABLE_WORDS)
            feedback_text.opacity = 0
            hint_text.opacity = 0
            state["hold_ratio"] = 0.0
            state["quiz_start_time"] = time.time()
            set_target()
            page.update()

        def on_reset_progress(e):
            state["completed"].clear()
            state["streak"] = 0
            state["celebrated"] = False
            state["index"] = 0
            state["camera_active"] = False
            study_card.visible = True
            camera_container.visible = False
            set_target()
            page.update()

        camera_container = ft.Container(
            content=ft.Column(
                [
                    img_control,
                    hold_progress,
                    ft.Container(height=6),
                    ft.Row(
                        [
                            ft.Button("📖 View Sign Guide", bgcolor=SECONDARY, color="white", on_click=lambda e: back_to_study()),
                            ft.Button("⏭ Next Sign", bgcolor="#475569", color="white", on_click=on_skip_sign),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=10,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=2,
            ),
            bgcolor="white", padding=8, border_radius=16, shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#12000000"), visible=False,
        )

        def back_to_study():
            state["camera_active"] = False
            study_card.visible = True
            camera_container.visible = False
            feedback_text.opacity = 0
            hint_text.opacity = 0
            page.update()

        def on_ready_to_practice(e):
            study_card.visible = False
            camera_container.visible = True
            feedback_text.opacity = 0
            hint_text.opacity = 0
            state["camera_active"] = True
            state["quiz_start_time"] = time.time()
            page.update()

        hover_btn = ft.Container(
            content=ft.Row([ft.Icon(ft.Icons.VIDEOCAM, color="white", size=19), ft.Text("I've Got It — Test Me!", color="white", size=14.5, weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.CENTER, spacing=8),
            width=250, height=42, bgcolor=PRIMARY, border_radius=21, alignment=ft.Alignment.CENTER,
            on_click=on_ready_to_practice, ink=True,
        )

        skip_study_btn = ft.Container(
            content=ft.Row([ft.Text("Skip ⏭", color=TEXT_DARK, size=13, weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.CENTER),
            width=105, height=42, bgcolor="#E2E8F0", border_radius=21, alignment=ft.Alignment.CENTER,
            on_click=on_skip_sign, ink=True,
        )

        set_target()

        study_card = ft.Container(
            content=ft.Column(
                [
                    ft.Text("STUDY & PRACTICE AUTHENTIC ISL SIGN", size=13, weight=ft.FontWeight.BOLD, color=SECONDARY),
                    ft.Container(height=4),
                    study_demo_container,
                    ft.Container(height=10),
                    ft.Row([hover_btn, skip_study_btn], alignment=ft.MainAxisAlignment.CENTER, spacing=10),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=2,
            ),
            bgcolor="white", padding=16, border_radius=18, width=510, shadow=ft.BoxShadow(spread_radius=1, blur_radius=12, color="#15000000"), visible=True,
        )

        def cv_worker():
            with CAMERA_LOCK:
                hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.65, min_tracking_confidence=0.6)
                face_mesh = mp_face.FaceMesh(max_num_faces=1, refine_landmarks=False, min_detection_confidence=0.5, min_tracking_confidence=0.5)
                cap = cv2.VideoCapture(0)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

                motion_history = deque(maxlen=15)
                head_y_history = deque(maxlen=15)
                two_hand_history = deque(maxlen=12)
                last_sign = None
                hold_start = None
                HOLD_DURATION = 0.85

                while state["running"]:
                    if not state["camera_active"]:
                        time.sleep(0.05)
                        motion_history.clear()
                        two_hand_history.clear()
                        continue

                    success, frame = cap.read()
                    if not success:
                        time.sleep(0.03)
                        continue

                    frame = cv2.flip(frame, 1)
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    result = hands.process(rgb_frame)
                    face_res = face_mesh.process(rgb_frame)

                    if face_res.multi_face_landmarks:
                        head_y_history.append(face_res.multi_face_landmarks[0].landmark[1].y)

                    left_hand = None
                    right_hand = None

                    if result.multi_hand_landmarks and result.multi_handedness:
                        for hand_landmarks, hand_info in zip(result.multi_hand_landmarks, result.multi_handedness):
                            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS, LANDMARK_STYLE, CONNECTION_STYLE)
                            if hand_info.classification[0].label == "Left":
                                left_hand = hand_landmarks.landmark
                            else:
                                right_hand = hand_landmarks.landmark

                    target = LIVE_DETECTABLE_WORDS[state["index"] % len(LIVE_DETECTABLE_WORDS)]
                    detected_word = classify_isl_sign(
                        left_hand, right_hand, mode="WORDS", motion_history=motion_history, head_y_history=head_y_history, two_hand_history=two_hand_history
                    )

                    if not state["awaiting_next"]:
                        if detected_word is not None:
                            if detected_word in DYNAMIC_SIGNS and detected_word == target:
                                state["completed"].add(target)
                                state["streak"] += 1
                                state["feedback"] = "correct"
                                state["awaiting_next"] = True
                                state["hold_ratio"] = 1.0
                                motion_history.clear()
                                two_hand_history.clear()
                            elif detected_word == last_sign:
                                target_hold = 0.35 if detected_word == "HELLO" else HOLD_DURATION
                                elapsed = time.time() - hold_start
                                state["hold_ratio"] = min(elapsed / target_hold, 1.0)
                                if elapsed >= target_hold:
                                    if detected_word == target:
                                        state["completed"].add(target)
                                        state["streak"] += 1
                                        state["feedback"] = "correct"
                                    else:
                                        state["streak"] = 0
                                        state["feedback"] = "wrong"
                                    state["awaiting_next"] = True
                                    state["hold_ratio"] = 0.0
                            else:
                                last_sign = detected_word
                                hold_start = time.time()
                                state["hold_ratio"] = 0.0
                        else:
                            last_sign = None
                            hold_start = None
                            state["hold_ratio"] = 0.0

                    small_frame = cv2.resize(frame, (CAM_W, CAM_H))
                    _, buffer = cv2.imencode(".jpg", small_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    state["latest_src"] = f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"
                    time.sleep(0.03)

                cap.release()
                hands.close()
                face_mesh.close()

        async def ui_updater():
            while state["running"]:
                target_word = LIVE_DETECTABLE_WORDS[state["index"] % len(LIVE_DETECTABLE_WORDS)]

                if state["camera_active"]:
                    if state["latest_src"]:
                        img_control.src = state["latest_src"]

                    if not state["awaiting_next"] and (time.time() - state["quiz_start_time"] > 3.5):
                        _, desc = VISUAL_DEMOS.get(target_word, ("", "Follow the authentic reference gesture"))
                        hint_text.value = f"💡 Tip: {desc}"
                        hint_text.opacity = 1

                hold_progress.value = state["hold_ratio"]
                update_mastery_ui()

                if state["awaiting_next"] and state["feedback"]:
                    was_correct = state["feedback"] == "correct"
                    all_done_now = was_correct and (len(state["completed"]) == len(LIVE_DETECTABLE_WORDS)) and not state["celebrated"]

                    if was_correct:
                        if all_done_now:
                            asyncio.create_task(trigger_confetti_burst())
                            feedback_text.value = f"🏆 INCREDIBLE! You mastered all {len(LIVE_DETECTABLE_WORDS)} ISL signs! 🎉"
                        else:
                            streak_msg = f" ({state['streak']} in a row!)" if state["streak"] >= 2 else ""
                            feedback_text.value = f"Nailed '{target_word}'!{streak_msg} 🎉"
                        feedback_text.color = "#166534"
                    else:
                        feedback_text.value = f"Almost! Check the gesture for '{target_word}' and try again"
                        feedback_text.color = PRIMARY

                    feedback_text.opacity = 1
                    page.update()
                    await asyncio.sleep(1.3)

                    feedback_text.opacity = 0
                    hint_text.opacity = 0
                    state["feedback"] = None

                    if was_correct:
                        state["index"] = (state["index"] + 1) % len(LIVE_DETECTABLE_WORDS)
                        set_target()
                        state["camera_active"] = False
                        study_card.visible = True
                        camera_container.visible = False

                        if all_done_now:
                            state["celebrated"] = True
                            celebration_stats_text.value = (
                                f"You completed all {len(LIVE_DETECTABLE_WORDS)} / {len(LIVE_DETECTABLE_WORDS)} signs "
                                f"with a 🔥 {state['streak']}-sign streak!"
                            )
                            page.show_dialog(celebration_dialog)

                    state["awaiting_next"] = False

                page.update()
                await asyncio.sleep(0.03)

        def go_back(e):
            state["running"] = False
            show_home()

        def start_practice():
            threading.Thread(target=cv_worker, daemon=True).start()
            asyncio.create_task(ui_updater())

        practice_body = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, icon_size=20),
                            ft.Text("Learn Authentic ISL", size=20, weight=ft.FontWeight.BOLD, color=PRIMARY),
                            ft.Container(expand=True),
                            streak_badge,
                            ft.Column([score_text, mastery_progress], spacing=2, alignment=ft.MainAxisAlignment.CENTER),
                            ft.IconButton(ft.Icons.REFRESH, icon_size=18, tooltip="Reset Progress", on_click=on_reset_progress),
                            p3_help_btn,
                        ],
                        spacing=8,
                    ),
                    all_signs_row,
                    celebration_banner,
                    ft.Row([ft.Text("Target ISL Sign: ", size=14.5, weight=ft.FontWeight.BOLD, color=TEXT_DARK), target_text], alignment=ft.MainAxisAlignment.CENTER, spacing=6),
                    coach_banner,
                    study_card,
                    camera_container,
                    feedback_text,
                    hint_text,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
                scroll=ft.ScrollMode.AUTO,
            ),
            padding=14, expand=True, bgcolor=BG,
        )

        screen = ft.Stack(
            [practice_body, confetti_layer],
            expand=True,
        )

        return screen, start_practice

    await show_splash()

# =========================================================
# APPLICATION EXECUTION
# =========================================================
if __name__ == "__main__":
    ft.run(main)