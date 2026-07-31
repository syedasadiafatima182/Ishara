import flet as ft
import time
import threading
import cv2
import mediapipe as mp
import pyttsx3
import base64

# Brand colors from the Ishara logo
PRIMARY = "#C82878"
SECONDARY = "#288CC8"
ACCENT_GOLD = "#F0B43C"
ACCENT_ORANGE = "#F08C28"
BG = "#FFF8F0"
TEXT_DARK = "#2B2B2B"

LOADING_MESSAGES = [
    "Warming up the camera...",
    "Waking up the hands...",
    "Getting Ishara ready...",
]

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

SIGN_MAP = {
    (0, 0, 0, 0, 0): "I",
    (1, 1, 1, 1, 1): "HI",
    (0, 1, 0, 0, 0): "AM",
    (0, 1, 1, 0, 0): "HAPPY",
    (1, 0, 0, 0, 1): "SICK",
    (1, 0, 0, 0, 0): "FINE",
}
SPEAK_TRIGGER = (0, 1, 1, 1, 0)
TIP_IDS = [4, 8, 12, 16, 20]


def get_finger_states(landmarks, handedness):
    fingers = []
    if handedness == "Right":
        fingers.append(1 if landmarks[4].x < landmarks[3].x else 0)
    else:
        fingers.append(1 if landmarks[4].x > landmarks[3].x else 0)
    for tip_id in TIP_IDS[1:]:
        fingers.append(1 if landmarks[tip_id].y < landmarks[tip_id - 2].y else 0)
    return tuple(fingers)


def speak(text):
    def _speak():
        try:
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"TTS Error: {e}")

    threading.Thread(target=_speak, daemon=True).start()


def main(page: ft.Page):
    page.title = "Ishara"
    page.bgcolor = BG
    page.window.width = 900
    page.window.height = 800
    page.padding = 0

    def show_home():
        page.controls.clear()
        page.add(build_home())
        page.update()

    def show_loading(next_screen_builder):
        page.controls.clear()
        msg_text = ft.Text(LOADING_MESSAGES[0], size=16, color=TEXT_DARK)
        page.add(
            ft.Container(
                content=ft.Column(
                    [
                        ft.ProgressRing(color=PRIMARY, width=50, height=50, stroke_width=5),
                        ft.Container(height=20),
                        msg_text,
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
            )
        )
        page.update()

        def loading_sequence():
            for msg in LOADING_MESSAGES:
                msg_text.value = msg
                try:
                    msg_text.update()
                except Exception:
                    pass
                time.sleep(0.5)
            page.controls.clear()
            page.add(next_screen_builder())
            page.update()

        threading.Thread(target=loading_sequence, daemon=True).start()

    def make_panel_card(title, subtitle, color, icon, on_click):
        return ft.Container(
            content=ft.Column(
                [
                    ft.Icon(icon=icon, size=48, color="white"),
                    ft.Text(title, size=18, weight=ft.FontWeight.BOLD, color="white", text_align=ft.TextAlign.CENTER),
                    ft.Text(subtitle, size=13, color="white", text_align=ft.TextAlign.CENTER),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
            ),
            width=240,
            height=220,
            bgcolor=color,
            border_radius=20,
            padding=20,
            alignment=ft.Alignment.CENTER,
            on_click=on_click,
            ink=True,
        )

    def build_home():
        header = ft.Column(
            [
                ft.Text("ISHARA", size=42, weight=ft.FontWeight.BOLD, color=PRIMARY),
                ft.Text("Sign Your Story", size=16, color=SECONDARY, italic=True),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
        )

        panels = ft.Row(
            [
                make_panel_card(
                    "Understand Them",
                    "Sign to Speech",
                    SECONDARY,
                    ft.Icons.RECORD_VOICE_OVER,
                    lambda e: show_loading(build_sign_to_speech_screen),
                ),
                make_panel_card(
                    "Help Them Understand You",
                    "Speech to Sign",
                    ACCENT_ORANGE,
                    ft.Icons.MIC,
                    lambda e: show_loading(build_placeholder_screen("Speech to Sign")),
                ),
                make_panel_card(
                    "Learn Sign Language",
                    "Practice & Progress",
                    PRIMARY,
                    ft.Icons.SCHOOL,
                    lambda e: show_loading(build_placeholder_screen("Learn Sign Language")),
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=25,
        )

        return ft.Container(
            content=ft.Column(
                [header, ft.Container(height=40), panels],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            padding=40,
            alignment=ft.Alignment.CENTER,
            expand=True,
        )


    def build_sign_to_speech_screen():
        img_control = ft.Image(src="", width=640, height=480, border_radius=15)
        sentence_text = ft.Text("Sentence: ...", size=18, weight=ft.FontWeight.BOLD, color=TEXT_DARK)
        running = {"active": True}

        def camera_loop():
            hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
            cap = cv2.VideoCapture(0)
            sentence = []
            last_sign = None
            hold_start = None
            added_this_hold = False
            HOLD_DURATION = 1.0
            frame_count = 0
            result = None

            while running["active"]:
                success, frame = cap.read()
                if not success:
                    time.sleep(0.03)
                    continue

                frame = cv2.flip(frame, 1)
                frame_count += 1

                if frame_count % 2 == 0:
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    result = hands.process(rgb_frame)

                detected_word = None
                is_trigger = False

                if result and result.multi_hand_landmarks and result.multi_handedness:
                    for hand_landmarks, hand_info in zip(result.multi_hand_landmarks, result.multi_handedness):
                        mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
                        handedness = hand_info.classification[0].label
                        finger_state = get_finger_states(hand_landmarks.landmark, handedness)

                        if finger_state == SPEAK_TRIGGER:
                            is_trigger = True
                        elif finger_state in SIGN_MAP:
                            detected_word = SIGN_MAP[finger_state]

                current_sign = "TRIGGER" if is_trigger else detected_word

                if current_sign is not None:
                    if current_sign == last_sign:
                        if hold_start and (time.time() - hold_start) >= HOLD_DURATION and not added_this_hold:
                            if is_trigger:
                                if sentence:
                                    full_text = " ".join(sentence)
                                    speak(full_text)
                                    sentence.clear()
                            else:
                                if detected_word:
                                    sentence.append(detected_word)
                            added_this_hold = True
                    else:
                        last_sign = current_sign
                        hold_start = time.time()
                        added_this_hold = False
                else:
                    last_sign = None
                    hold_start = None
                    added_this_hold = False

                display_text = " ".join(sentence) if sentence else "..."
                sentence_text.value = f"Sentence: {display_text}"

                _, buffer = cv2.imencode(".jpg", frame)
                b64_str = base64.b64encode(buffer).decode("utf-8")
                img_control.src = f"data:image/jpeg;base64,{b64_str}"

                try:
                    img_control.update()
                    sentence_text.update()
                except Exception:
                    break

                time.sleep(0.03)

            cap.release()
            hands.close()

        def go_back(e):
            running["active"] = False
            show_home()

        threading.Thread(target=camera_loop, daemon=True).start()

        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=go_back),
                            ft.Text("Understand Them", size=26, weight=ft.FontWeight.BOLD, color=SECONDARY),
                        ]
                    ),
                    ft.Container(height=15),
                    img_control,
                    ft.Container(height=15),
                    sentence_text,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=30,
            expand=True,
        )

    def build_placeholder_screen(name):
        def builder():
            return ft.Container(
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=lambda e: show_home()),
                                ft.Text(name, size=26, weight=ft.FontWeight.BOLD, color=PRIMARY),
                            ]
                        ),
                        ft.Container(height=20),
                        ft.Text("Coming soon!", size=16, color=TEXT_DARK),
                    ],
                ),
                padding=30,
                expand=True,
            )

        return builder

    show_home()


ft.run(main)
