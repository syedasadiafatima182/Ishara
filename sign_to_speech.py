import cv2
import mediapipe as mp
import pyttsx3
import time
import threading

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    max_num_hands=2, 
    min_detection_confidence=0.7,
    min_tracking_confidence=0.6
)

NEON_CYAN = (255, 230, 0)
NEON_MAGENTA = (200, 0, 255)
NEON_GREEN = (0, 255, 128)
HUD_BG = (20, 20, 25)
TEXT_WHITE = (245, 245, 245)

LANDMARK_STYLE = mp_draw.DrawingSpec(color=NEON_MAGENTA, thickness=3, circle_radius=4)
CONNECTION_STYLE = mp_draw.DrawingSpec(color=NEON_CYAN, thickness=2)

SIGN_MAP = {
    (0, 0, 0, 0, 0): "I",
    (1, 1, 1, 1, 1): "HI",
    (0, 1, 0, 0, 0): "AM",
    (0, 1, 1, 0, 0): "HAPPY",
    (1, 0, 0, 0, 1): "SICK",
    (1, 0, 0, 0, 0): "FINE",
}

SPEAK_TRIGGER = (0, 1, 1, 1, 0)  # index + middle + ring up
TIP_IDS = [4, 8, 12, 16, 20]

def async_speak(text):
    """Speaks clearly at a calm, reduced pace without freezing the camera."""
    def run_speech():
        try:
            engine = pyttsx3.init()
            engine.setProperty('rate', 125)  # Slower, clearer speech rate
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"Speech error: {e}")
            
    threading.Thread(target=run_speech, daemon=True).start()

def get_finger_states(landmarks, handedness):
    fingers = []
    if handedness == "Right":
        fingers.append(1 if landmarks[4].x < landmarks[3].x else 0)
    else:
        fingers.append(1 if landmarks[4].x > landmarks[3].x else 0)
    for tip_id in TIP_IDS[1:]:
        fingers.append(1 if landmarks[tip_id].y < landmarks[tip_id - 2].y else 0)
    return tuple(fingers)

def draw_hud(frame, sentence, active_sign, hold_ratio):
    h, w, _ = frame.shape
    
    # Top HUD Bar for Sentence Output
    cv2.rectangle(frame, (15, 15), (w - 15, 80), HUD_BG, -1)
    cv2.rectangle(frame, (15, 15), (w - 15, 80), NEON_CYAN, 1)
    
    display_text = " ".join(sentence) if sentence else "..."
    cv2.putText(frame, f"Sentence: {display_text}", (30, 55),
                cv2.FONT_HERSHEY_DUPLEX, 0.8, TEXT_WHITE, 1, cv2.LINE_AA)
    
    # Bottom Status Bar & Progress Meter
    cv2.rectangle(frame, (15, h - 75), (w - 15, h - 20), HUD_BG, -1)
    cv2.rectangle(frame, (15, h - 75), (w - 15, h - 20), (50, 50, 60), 1)

    if active_sign:
        label = "SPEAK TRIGGER" if active_sign == "TRIGGER" else f"Sign: {active_sign}"
        cv2.putText(frame, label, (30, h - 40),
                    cv2.FONT_HERSHEY_DUPLEX, 0.7, NEON_GREEN, 1, cv2.LINE_AA)
        
        # Hold Progress Bar
        bar_w = int(220 * min(hold_ratio, 1.0))
        cv2.rectangle(frame, (w - 260, h - 55), (w - 30, h - 35), (40, 40, 50), -1)
        cv2.rectangle(frame, (w - 260, h - 55), (w - 260 + bar_w, h - 35), NEON_GREEN, -1)
        cv2.rectangle(frame, (w - 260, h - 55), (w - 30, h - 35), NEON_CYAN, 1)
    else:
        cv2.putText(frame, "Waiting for hand sign...", (30, h - 40),
                    cv2.FONT_HERSHEY_DUPLEX, 0.6, (140, 140, 150), 1, cv2.LINE_AA)

def main():
    cap = cv2.VideoCapture(0)
    sentence = []
    last_sign = None
    hold_start = None
    added_this_hold = False
    HOLD_DURATION = 1.0

    while True:
        success, frame = cap.read()
        if not success:
            break

        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = hands.process(rgb_frame)

        detected_word = None
        is_trigger = False

        if result.multi_hand_landmarks and result.multi_handedness:
            for hand_landmarks, hand_info in zip(result.multi_hand_landmarks, result.multi_handedness):
                mp_draw.draw_landmarks(
                    frame, hand_landmarks, mp_hands.HAND_CONNECTIONS,
                    LANDMARK_STYLE, CONNECTION_STYLE
                )
                handedness = hand_info.classification[0].label
                finger_state = get_finger_states(hand_landmarks.landmark, handedness)

                if finger_state == SPEAK_TRIGGER:
                    is_trigger = True
                elif finger_state in SIGN_MAP:
                    detected_word = SIGN_MAP[finger_state]

        current_sign = "TRIGGER" if is_trigger else detected_word
        hold_ratio = 0.0

        if current_sign is not None:
            if current_sign == last_sign:
                elapsed = time.time() - hold_start
                hold_ratio = elapsed / HOLD_DURATION
                if elapsed >= HOLD_DURATION and not added_this_hold:
                    if is_trigger:
                        if sentence:
                            full_sentence = " ".join(sentence)
                            async_speak(full_sentence)  # Speaks full sentence slowly
                            sentence = []
                    else:
                        sentence.append(detected_word)  # Appends silently (NO duplicate speech)
                    added_this_hold = True
            else:
                last_sign = current_sign
                hold_start = time.time()
                added_this_hold = False
        else:
            last_sign = None
            hold_start = None
            added_this_hold = False

        draw_hud(frame, sentence, current_sign, hold_ratio)

        cv2.imshow("Ishara Engine - Standalone Stream", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    hands.close()

if __name__ == "__main__":
    main()