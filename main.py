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
import random
import re

ASSETS_DIR = "assets"

# =========================================================
# STRICT USER-RECORDED CLIPS WHITELIST
# Only actual recorded video clips (>= 100 KB) are recognized as words.
# Everything else is dictated strictly letter-by-letter.
# =========================================================

AUTHENTIC_RECORDED_SIGNS = {}
if os.path.exists(ASSETS_DIR):
    for f in os.listdir(ASSETS_DIR):
        if f.lower().endswith(".gif") and "-DESKTOP-" not in f:
            full_path = os.path.join(ASSETS_DIR, f)
            if os.path.isfile(full_path) and os.path.getsize(full_path) >= 100_000:
                word_key = os.path.splitext(f)[0].upper().replace(" ", "").replace("_", "")
                AUTHENTIC_RECORDED_SIGNS[word_key] = f

PHRASE_MAPPINGS = {
    "HOW ARE YOU": "HOWAREYOU",
    "GOOD MORNING": "GOODMORNING",
    "GOOD AFTERNOON": "GOODAFTERNOON",
    "GOOD EVENING": "GOODEVENING",
    "I AM FINE": "IAMFINE",
    "DID NOT UNDERSTAND": "DIDNOTUNDERSTAND",
    "DO NOT UNDERSTAND": "IDONOTUNDERSTAND",
    "DON'T UNDERSTAND": "IDONOTUNDERSTAND",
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
TEXT_DARK = "#2B2B2B"
TEXT_LIGHT = "#FFFFFF"

ICON_BG_BLUE = "#4E9BC8"
ICON_BG_ORANGE = "#D9904A"
ICON_BG_PINK = "#C85C91"

NEON_CYAN = (255, 230, 0)
NEON_MAGENTA = (200, 0, 255)

LOADING_MESSAGES = [
    "Warming up the camera...",
    "Loading sentence sequencing engine...",
    "Getting Ishara ready...",
]

# =========================================================
# MEDIAPIPE SETUP
# =========================================================

mp_hands = mp.solutions.hands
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
    "E": ("👆 ➔ ☝️", "Dominant Index touches Base Index tip"),
    "I": ("👆 ➔ 🖕", "Dominant Index touches Base Middle tip"),
    "O": ("👆 ➔ 🫵", "Dominant Index touches Base Ring tip"),
    "U": ("👆 ➔ 🤙", "Dominant Index touches Base Pinky tip"),
    "B": ("👓", "Both hands form circles touching like glasses"),
    "C": ("🤏", "Single hand curved like an open 'C'"),
    "D": ("👌 ➔ 👆", "Index touching circle formed by thumb & index"),
    "L": ("👆 + 👉", "Index straight up, thumb at 90° ('L' shape)"),
    "V": ("✌️", "Single hand in a 'V' peace sign"),
    "W": ("🤟", "Three fingers extended spread in 'W'"),
    "HELP": ("✊ ➔ ✋", "Dominant fist rests flat on base palm"),
    "HELLO": ("🖐️ 🖐️", "Both hands open spread wide facing forward"),
    "THANK YOU": ("👊 👊", "Both fists held close together near chest"),
}

def get_demo_card(sign_name, width=340, height=220):
    letter_path = os.path.join("assets", "letters", f"{sign_name}.png")
    if os.path.exists(letter_path):
        return ft.Container(
            content=ft.Image(
                src=f"letters/{sign_name}.png",
                width=width,
                height=height,
                fit=ft.BoxFit.CONTAIN,
                border_radius=14,
            ),
            width=width,
            height=height,
            alignment=ft.Alignment.CENTER,
        )

    emoji, desc = VISUAL_DEMOS.get(sign_name, ("🤟", "Follow standard hand gesture"))
    return ft.Container(
        content=ft.Column(
            [
                ft.Text(emoji, size=46, text_align=ft.TextAlign.CENTER),
                ft.Text(f"ISL Sign: {sign_name}", size=17, weight=ft.FontWeight.BOLD, color=PRIMARY),
                ft.Text(desc, size=12, color=TEXT_DARK, text_align=ft.TextAlign.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=4,
        ),
        width=width,
        height=height,
        bgcolor="#FFF0F5",
        border_radius=16,
        padding=10,
        alignment=ft.Alignment.CENTER,
        shadow=ft.BoxShadow(spread_radius=1, blur_radius=8, color="#12000000"),
    )

# =========================================================
# ISL 3D GEOMETRY CLASSIFIER
# =========================================================

def dist3d(p1, p2):
    return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2 + (p1.z - p2.z)**2)

def get_extended_list(landmarks):
    thumb_ext = abs(landmarks[4].x - landmarks[2].x) > 0.045
    index_ext = landmarks[8].y < landmarks[6].y
    mid_ext   = landmarks[12].y < landmarks[10].y
    ring_ext  = landmarks[16].y < landmarks[14].y
    pinky_ext = landmarks[20].y < landmarks[18].y
    return [thumb_ext, index_ext, mid_ext, ring_ext, pinky_ext]

def classify_isl_sign(left_hand, right_hand):
    CONTACT_THRESH = 0.095

    if left_hand is not None and right_hand is not None:
        if left_hand[0].y > 0.90 and right_hand[0].y > 0.90:
            return None

        l_ext = get_extended_list(left_hand)
        r_ext = get_extended_list(right_hand)
        wrist_dist = dist3d(left_hand[0], right_hand[0])

        r_is_pointer = r_ext[1] and not r_ext[2] and not r_ext[3] and not r_ext[4]
        l_is_pointer = l_ext[1] and not l_ext[2] and not l_ext[3] and not l_ext[4]

        pointer = None
        base = None

        if r_is_pointer and (sum(l_ext) >= 3):
            pointer = right_hand
            base = left_hand
        elif l_is_pointer and (sum(r_ext) >= 3):
            pointer = left_hand
            base = right_hand

        if pointer is not None and base is not None:
            p_tip = pointer[8]
            d_thumb  = dist3d(p_tip, base[4])
            d_index  = dist3d(p_tip, base[8])
            d_middle = dist3d(p_tip, base[12])
            d_ring   = dist3d(p_tip, base[16])
            d_pinky  = dist3d(p_tip, base[20])

            min_d = min(d_thumb, d_index, d_middle, d_ring, d_pinky)
            if min_d < CONTACT_THRESH:
                if min_d == d_thumb: return "A"
                elif min_d == d_index: return "E"
                elif min_d == d_middle: return "I"
                elif min_d == d_ring: return "O"
                elif min_d == d_pinky: return "U"

            if dist3d(p_tip, base[4]) < 0.11 and dist3d(base[8], base[4]) < 0.09:
                return "D"

        if dist3d(left_hand[4], right_hand[4]) < 0.10 and dist3d(left_hand[8], right_hand[8]) < 0.10:
            return "B"

        l_flat = l_ext[1] and l_ext[2] and l_ext[3] and l_ext[4]
        r_fist = not r_ext[1] and not r_ext[2] and not r_ext[3] and not r_ext[4]
        r_flat = r_ext[1] and r_ext[2] and r_ext[3] and r_ext[4]
        l_fist = not l_ext[1] and not l_ext[2] and not l_ext[3] and not l_ext[4]

        if (l_flat and r_fist and dist3d(right_hand[0], left_hand[9]) < 0.20) or \
           (r_flat and l_fist and dist3d(left_hand[0], right_hand[9]) < 0.20):
            return "HELP"

        if all(l_ext) and all(r_ext) and (left_hand[0].y < 0.85) and (right_hand[0].y < 0.85):
            return "HELLO"

        if (not any(l_ext[1:]) and not any(r_ext[1:])) and (wrist_dist < 0.22) and (left_hand[0].y < 0.75):
            return "THANK YOU"

        return None

    single = right_hand if right_hand is not None else left_hand
    if single is not None:
        if single[0].y > 0.85:
            return None

        ext = get_extended_list(single)
        if ext[0] and ext[1] and not ext[2] and not ext[3] and not ext[4]:
            return "L"
        if ext[1] and ext[2] and not ext[3] and not ext[4]:
            return "V"
        if ext[1] and ext[2] and ext[3] and not ext[4]:
            return "W"

        d_thumb_index = dist3d(single[4], single[8])
        if 0.08 < d_thumb_index < 0.14 and not ext[2] and not ext[3] and not ext[4] and single[8].y < single[6].y:
            return "C"

        if ext[1] and ext[2] and ext[3] and not ext[0] and not ext[4]:
            return "SPEAK_TRIGGER"

    return None

ISL_VOCABULARY = ["A", "E", "I", "O", "U", "B", "C", "D", "L", "V", "W", "HELP", "HELLO", "THANK YOU"]

def async_speak(text):
    def run_speech():
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 125)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"Speech error: {e}")
    threading.Thread(target=run_speech, daemon=True).start()

# =========================================================
# APPLICATION CORE
# =========================================================

async def main(page: ft.Page):
    page.title = "Ishara — Authentic ISL Platform"
    page.bgcolor = BG
    page.window.width = 960
    page.window.height = 760
    page.padding = 0
    page.assets_dir = "assets"

    def show_home():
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
            await asyncio.sleep(0.3)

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
            content=ft.Column([header, ft.Container(height=25), panels], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            padding=25,
            alignment=ft.Alignment.CENTER,
            expand=True,
        )

    # =====================================================
    # PANEL 1: ISL TO SPEECH (CALIBRATED & ZERO-DOUBLE TRIGGERS)
    # =====================================================

    def build_sign_to_speech_screen():
        CAM_W, CAM_H = 500, 350
        img_control = ft.Image(width=CAM_W, height=CAM_H, border_radius=14, src=PLACEHOLDER_IMG, fit=ft.BoxFit.CONTAIN, gapless_playback=True)
        hold_progress = ft.ProgressBar(width=CAM_W, value=0.0, color=SECONDARY, bgcolor="#ECEFF1", height=6)
        detected_badge = ft.Text("—", size=22, weight=ft.FontWeight.BOLD, color=SECONDARY, text_align=ft.TextAlign.CENTER)
        hint_caption = ft.Text("Show authentic 2-handed ISL gestures", size=12, color="#666666", text_align=ft.TextAlign.CENTER)
        sentence_value = ft.Text("...", size=18, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER)
        sentence_buffer = []

        shared = {
            "running": True, "latest_src": None, "sentence_str": "...",
            "detected_label": "—", "detected_color": SECONDARY, "hint_str": "Show authentic 2-handed ISL gestures", "hold_ratio": 0.0
        }

        def on_speak_click(e):
            if sentence_buffer:
                async_speak(" ".join(sentence_buffer))
                sentence_buffer.clear()
                shared["sentence_str"] = "..."
                sentence_value.value = "..."
                page.update()

        def on_clear_click(e):
            sentence_buffer.clear()
            shared["sentence_str"] = "..."
            sentence_value.value = "..."
            page.update()

        def on_space_click(e):
            sentence_buffer.append(" ")
            shared["sentence_str"] = "".join(sentence_buffer)
            sentence_value.value = shared["sentence_str"]
            page.update()

        def cv_worker():
            hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.65, min_tracking_confidence=0.6)
            cap = cv2.VideoCapture(0)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

            last_sign = None
            hold_start = None
            added_this_hold = False
            cooldown_until = 0.0
            
            # --- CALIBRATION ---
            HOLD_DURATION = 1.35     # Steady hold threshold to avoid unintentional glitches
            COOLDOWN_DELAY = 1.8    # Inter-word cooldown
            last_added_sign = None  # Release lock: must drop/change hands before re-logging same sign

            while shared["running"]:
                success, frame = cap.read()
                if not success:
                    time.sleep(0.03)
                    continue

                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = hands.process(rgb_frame)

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
                detected_word = None if now < cooldown_until else classify_isl_sign(left_hand, right_hand)
                is_trigger = (detected_word == "SPEAK_TRIGGER")

                if detected_word is None:
                    last_added_sign = None  # Reset lock when user lowers hands

                if detected_word is not None and not is_trigger:
                    if detected_word == last_added_sign:
                        shared["detected_label"] = f'"{detected_word}" logged — release hands'
                        shared["detected_color"] = "#888888"
                        shared["hint_str"] = "Drop or reposition hands before signing again"
                        shared["hold_ratio"] = 0.0
                        last_sign = None
                        hold_start = None
                    else:
                        shared["detected_label"] = f'ISL SIGN: "{detected_word}"'
                        shared["detected_color"] = SECONDARY
                        shared["hint_str"] = "Hold steady to add to sentence"

                        if detected_word == last_sign:
                            elapsed = now - hold_start
                            shared["hold_ratio"] = min(elapsed / HOLD_DURATION, 1.0)
                            if elapsed >= HOLD_DURATION and not added_this_hold:
                                sentence_buffer.append(detected_word)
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

                elif is_trigger:
                    shared["detected_label"] = "SPEAK TRIGGER (3 Fingers)"
                    shared["detected_color"] = ACCENT_ORANGE
                    shared["hint_str"] = "Hold steady to speak sentence aloud"

                    if last_sign == "SPEAK_TRIGGER":
                        elapsed = now - hold_start
                        shared["hold_ratio"] = min(elapsed / HOLD_DURATION, 1.0)
                        if elapsed >= HOLD_DURATION and not added_this_hold:
                            if sentence_buffer:
                                async_speak(" ".join(sentence_buffer))
                                sentence_buffer.clear()
                                shared["detected_label"] = "✓ SPOKEN!"
                                shared["detected_color"] = "#2E7D32"
                            added_this_hold = True
                            cooldown_until = now + COOLDOWN_DELAY
                            shared["hold_ratio"] = 0.0
                    else:
                        last_sign = "SPEAK_TRIGGER"
                        hold_start = now
                        added_this_hold = False
                        shared["hold_ratio"] = 0.0
                else:
                    last_sign = None
                    hold_start = None
                    added_this_hold = False
                    shared["hold_ratio"] = 0.0
                    shared["detected_label"] = "Waiting for ISL hand sign..."
                    shared["detected_color"] = "#888888"
                    shared["hint_str"] = "Place one or both hands in frame"

                small_frame = cv2.resize(frame, (CAM_W, CAM_H))
                _, buffer = cv2.imencode(".jpg", small_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                shared["latest_src"] = f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"
                shared["sentence_str"] = " ".join(sentence_buffer) if sentence_buffer else "..."
                time.sleep(0.03)

            cap.release()
            hands.close()

        async def ui_updater():
            while shared["running"]:
                if shared["latest_src"]:
                    img_control.src = shared["latest_src"]
                hold_progress.value = shared["hold_ratio"]
                detected_badge.value = shared["detected_label"]
                detected_badge.color = shared["detected_color"]
                hint_caption.value = shared["hint_str"]
                sentence_value.value = shared["sentence_str"]
                page.update()
                await asyncio.sleep(0.03)

        def go_back(e):
            shared["running"] = False
            show_home()

        def start_camera():
            threading.Thread(target=cv_worker, daemon=True).start()
            asyncio.create_task(ui_updater())

        screen = ft.Container(
            content=ft.Column(
                [
                    ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, icon_size=20), ft.Text("Understand Them — Authentic ISL", size=21, weight=ft.FontWeight.BOLD, color=SECONDARY)], spacing=4),
                    ft.Container(
                        content=ft.Column([img_control, hold_progress, ft.Container(height=4), detected_badge, hint_caption], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=1),
                        bgcolor="white", padding=10, border_radius=16, shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#12000000"),
                    ),
                    ft.Container(height=6),
                    ft.Container(
                        content=ft.Column(
                            [
                                ft.Row([ft.Text("Sentence: ", size=15, weight=ft.FontWeight.BOLD, color=TEXT_DARK), sentence_value], alignment=ft.MainAxisAlignment.CENTER),
                                ft.Row([
                                    ft.ElevatedButton("🔊 Speak", bgcolor=SECONDARY, color="white", on_click=on_speak_click),
                                    ft.ElevatedButton("␣ Space", bgcolor=TEXT_DARK, color="white", on_click=on_space_click),
                                    ft.ElevatedButton("⌫ Clear", bgcolor=PRIMARY, color="white", on_click=on_clear_click),
                                ], alignment=ft.MainAxisAlignment.CENTER, spacing=8),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
                        ),
                        bgcolor="#EBF5FB", padding=8, border_radius=12, width=520,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0,
            ),
            padding=15, expand=True, bgcolor=BG,
        )

        return screen, start_camera

    # =====================================================
    # PANEL 3: LEARN ISL (ENHANCED QUIZ + HINTS + PROGRESSION)
    # =====================================================

    def build_practice_screen():
        CAM_W, CAM_H = 500, 330
        img_control = ft.Image(width=CAM_W, height=CAM_H, border_radius=14, src=PLACEHOLDER_IMG, fit=ft.BoxFit.CONTAIN, gapless_playback=True)
        hold_progress = ft.ProgressBar(width=CAM_W, value=0.0, color=PRIMARY, bgcolor="#ECEFF1", height=6)
        target_text = ft.Text("", size=28, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER)
        feedback_text = ft.Text("", size=18, weight=ft.FontWeight.BOLD, opacity=0, animate_opacity=300, text_align=ft.TextAlign.CENTER)
        hint_text = ft.Text("", size=13, color=SECONDARY, italic=True, opacity=0, animate_opacity=300, text_align=ft.TextAlign.CENTER)
        score_text = ft.Text(f"Learned: 0 / {len(ISL_VOCABULARY)}", size=14, color=TEXT_DARK, weight=ft.FontWeight.BOLD)

        state = {
            "running": True, "camera_active": False, "index": 0, "score": 0,
            "latest_src": None, "awaiting_next": False, "feedback": None, "hold_ratio": 0.0,
            "quiz_start_time": 0.0
        }

        study_demo_container = ft.Container()

        def set_target():
            state["index"] = state["index"] % len(ISL_VOCABULARY)
            word = ISL_VOCABULARY[state["index"]]
            target_text.value = word
            study_demo_container.content = get_demo_card(word, width=440, height=190)

        set_target()

        camera_container = ft.Container(
            content=ft.Column([img_control, hold_progress], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0),
            bgcolor="white", padding=8, border_radius=16, shadow=ft.BoxShadow(spread_radius=1, blur_radius=10, color="#12000000"), visible=False,
        )

        def on_ready_to_practice(e):
            study_card.visible = False
            camera_container.visible = True
            feedback_text.opacity = 0
            hint_text.opacity = 0
            state["camera_active"] = True
            state["quiz_start_time"] = time.time()
            page.update()

        hover_btn = ft.Container(
            content=ft.Row([ft.Icon(ft.Icons.CHECK_CIRCLE, color="white", size=20), ft.Text("I've Got It — Test Me!", color="white", size=15, weight=ft.FontWeight.BOLD)], alignment=ft.MainAxisAlignment.CENTER, spacing=8),
            width=260, height=46, bgcolor=PRIMARY, border_radius=23, alignment=ft.Alignment.CENTER,
            on_click=on_ready_to_practice,
        )

        study_card = ft.Container(
            content=ft.Column([ft.Text("STUDY & MEMORIZE AUTHENTIC ISL SIGN", size=13, weight=ft.FontWeight.BOLD, color=SECONDARY), ft.Container(height=4), study_demo_container, ft.Container(height=12), hover_btn], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),
            bgcolor="white", padding=20, border_radius=18, width=500, shadow=ft.BoxShadow(spread_radius=1, blur_radius=12, color="#15000000"), visible=True,
        )

        def cv_worker():
            hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.65, min_tracking_confidence=0.6)
            cap = cv2.VideoCapture(0)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

            last_sign = None
            hold_start = None
            HOLD_DURATION = 1.3

            while state["running"]:
                if not state["camera_active"]:
                    time.sleep(0.05)
                    continue

                success, frame = cap.read()
                if not success:
                    time.sleep(0.03)
                    continue

                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = hands.process(rgb_frame)

                left_hand = None
                right_hand = None

                if result.multi_hand_landmarks and result.multi_handedness:
                    for hand_landmarks, hand_info in zip(result.multi_hand_landmarks, result.multi_handedness):
                        mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS, LANDMARK_STYLE, CONNECTION_STYLE)
                        if hand_info.classification[0].label == "Left":
                            left_hand = hand_landmarks.landmark
                        else:
                            right_hand = hand_landmarks.landmark

                detected_word = classify_isl_sign(left_hand, right_hand)

                if not state["awaiting_next"]:
                    if detected_word is not None and detected_word != "SPEAK_TRIGGER":
                        if detected_word == last_sign:
                            elapsed = time.time() - hold_start
                            state["hold_ratio"] = min(elapsed / HOLD_DURATION, 1.0)
                            if elapsed >= HOLD_DURATION:
                                target = ISL_VOCABULARY[state["index"]]
                                if detected_word == target:
                                    state["score"] += 1
                                    state["feedback"] = "correct"
                                else:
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

        async def ui_updater():
            while state["running"]:
                if state["camera_active"]:
                    if state["latest_src"]:
                        img_control.src = state["latest_src"]

                    # Display helpful hint if user has struggled for more than 4.5 seconds
                    if not state["awaiting_next"] and (time.time() - state["quiz_start_time"] > 4.5):
                        target_word = ISL_VOCABULARY[state["index"]]
                        _, desc = VISUAL_DEMOS.get(target_word, ("", "Follow the authentic reference gesture"))
                        hint_text.value = f"💡 Hint: {desc}"
                        hint_text.opacity = 1

                hold_progress.value = state["hold_ratio"]
                score_text.value = f"Learned: {min(state['score'], len(ISL_VOCABULARY))} / {len(ISL_VOCABULARY)}"

                if state["awaiting_next"] and state["feedback"]:
                    target_word = ISL_VOCABULARY[state["index"]]
                    was_correct = state["feedback"] == "correct"

                    if was_correct:
                        feedback_text.value = f"Correct ISL Sign for '{target_word}'! 🎉"
                        feedback_text.color = SECONDARY
                    else:
                        feedback_text.value = f"Not quite — try ISL sign '{target_word}' again"
                        feedback_text.color = PRIMARY

                    feedback_text.opacity = 1
                    page.update()
                    await asyncio.sleep(1.4)

                    feedback_text.opacity = 0
                    hint_text.opacity = 0
                    state["feedback"] = None

                    if was_correct:
                        state["index"] = (state["index"] + 1) % len(ISL_VOCABULARY)
                        set_target()
                        state["camera_active"] = False
                        study_card.visible = True
                        camera_container.visible = False

                    state["awaiting_next"] = False

                page.update()
                await asyncio.sleep(0.03)

        def go_back(e):
            state["running"] = False
            show_home()

        def start_practice():
            threading.Thread(target=cv_worker, daemon=True).start()
            asyncio.create_task(ui_updater())

        screen = ft.Container(
            content=ft.Column(
                [
                    ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, icon_size=20), ft.Text("Learn Authentic ISL", size=20, weight=ft.FontWeight.BOLD, color=PRIMARY), ft.Container(expand=True), score_text], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.Row([ft.Text("Target ISL Sign: ", size=14, color=TEXT_DARK), target_text], alignment=ft.MainAxisAlignment.CENTER, spacing=6),
                    ft.Container(height=4),
                    study_card, camera_container,
                    ft.Container(height=4), feedback_text, hint_text,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2,
            ),
            padding=15, expand=True, bgcolor=BG,
        )

        return screen, start_practice

    # =====================================================
    # PANEL 2: SPEECH TO ISL
    # =====================================================

    def build_speech_to_sign_screen():
        import speech_recognition as sr

        heard_text = ft.Text("Press microphone and speak a full sentence.", size=15, weight=ft.FontWeight.BOLD, color=TEXT_DARK, text_align=ft.TextAlign.CENTER)
        status_text = ft.Text("● Ready", size=14, weight=ft.FontWeight.BOLD, color=SECONDARY, text_align=ft.TextAlign.CENTER)
        active_badge = ft.Text("", size=14, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER)

        sign_display_area = ft.Container(
            content=get_demo_card("HELLO", width=340, height=220),
            width=340,
            height=220,
            alignment=ft.Alignment.CENTER,
            bgcolor="white",
            border_radius=18,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            shadow=ft.BoxShadow(spread_radius=1, blur_radius=12, color="#15000000"),
        )

        replay_button = ft.FilledButton(
            content=ft.Text("↺ Replay Sequence", color="white", weight=ft.FontWeight.BOLD),
            bgcolor=SECONDARY,
            visible=False,
        )

        mic_button = ft.Container(
            content=ft.Icon(ft.Icons.MIC, size=38, color="white"),
            width=76, height=76, bgcolor=ACCENT_ORANGE, border_radius=38,
            alignment=ft.Alignment.CENTER, ink=True,
        )

        state = {"running": True, "listening": False, "last_words": []}
        recognizer = sr.Recognizer()
        recognizer.dynamic_energy_threshold = True
        recognizer.pause_threshold = 0.55
        recognizer.phrase_threshold = 0.15
        recognizer.non_speaking_duration = 0.25

        def recognize_from_microphone():
            try:
                with sr.Microphone() as source:
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=5)
                text = recognizer.recognize_google(audio, language="en-IN")
                return {"type": "success", "text": text}
            except Exception as ex:
                return {"type": "error", "text": str(ex)}

        async def play_sentence(words):
            replay_button.visible = False
            page.update()

            total_words = len(words)
            for w_idx, word in enumerate(words):
                if not state["running"]:
                    break

                clean_lookup = word.upper().replace(" ", "").replace("_", "")
                video_filename = AUTHENTIC_RECORDED_SIGNS.get(clean_lookup)

                # 1. Authentic recorded human video clip
                if video_filename:
                    active_badge.value = f'Word {w_idx + 1} of {total_words}: "{word}" (Full Video Sign)'
                    sign_display_area.content = ft.Image(
                        src=video_filename,
                        width=340,
                        height=220,
                        fit=ft.BoxFit.FIT_WIDTH,
                    )
                    page.update()
                    await asyncio.sleep(2.4)

                # 2. Universal dictation fallback
                else:
                    letters = [c for c in word if c.isalpha()]
                    char_delay = 1.3 if len(letters) == 1 else 0.85

                    for l_idx, char in enumerate(letters):
                        if not state["running"]:
                            break
                        active_badge.value = f'Word {w_idx + 1} of {total_words}: "{word}" ➔ [{char}] ({l_idx + 1}/{len(letters)})'
                        sign_display_area.content = get_demo_card(char, width=340, height=220)
                        page.update()
                        await asyncio.sleep(char_delay)

                await asyncio.sleep(0.35)

            active_badge.value = "✓ Demonstration Complete"
            replay_button.visible = True
            page.update()

        async def listen_once():
            if state["listening"]:
                return
            state["listening"] = True
            mic_button.bgcolor = SECONDARY
            status_text.value = "● Listening... speak now"
            status_text.color = SECONDARY
            heard_text.value = "I'm listening..."
            active_badge.value = ""
            replay_button.visible = False
            page.update()

            result = await asyncio.to_thread(recognize_from_microphone)
            if not state["running"]:
                return

            if result["type"] == "success":
                spoken_text = result["text"].upper().strip()
                heard_text.value = f'You said: "{spoken_text}"'
                status_text.value = "✓ Sentence detected — demonstrating..."
                status_text.color = "#2E7D32"
                page.update()

                clean_words = parse_spoken_text_to_signs(spoken_text)
                state["last_words"] = clean_words

                if clean_words:
                    asyncio.create_task(play_sentence(clean_words))
            else:
                heard_text.value = "Didn't catch that. Please speak closer to mic."
                status_text.value = "● Ready"
                status_text.color = SECONDARY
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
                    ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, on_click=go_back, icon_size=20), ft.Text("Help Them Understand You", size=22, weight=ft.FontWeight.BOLD, color=ACCENT_ORANGE)], spacing=4),
                    ft.Text("Speech to ISL Demonstration", size=26, weight=ft.FontWeight.BOLD, color=PRIMARY, text_align=ft.TextAlign.CENTER),
                    ft.Text("Speak any sentence — Ishara demonstrates every word in authentic ISL", size=14, color=TEXT_DARK, text_align=ft.TextAlign.CENTER),
                    ft.Container(height=4),
                    mic_button, status_text, heard_text, active_badge,
                    ft.Container(height=6),
                    sign_display_area,
                    ft.Container(height=4),
                    replay_button,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
            ),
            padding=15, expand=True, bgcolor=BG,
        )

        return screen, None

    await show_splash()

# =========================================================
# APPLICATION EXECUTION
# =========================================================
if __name__ == "__main__":
    ft.run(main)