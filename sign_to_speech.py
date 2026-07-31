import cv2
import mediapipe as mp
import pyttsx3
import time

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.7)

# each sign now maps to a WORD, not a full sentence
SIGN_MAP = {
    (0, 0, 0, 0, 0): "I",
    (1, 1, 1, 1, 1): "HI",
    (0, 1, 0, 0, 0): "AM",
    (0, 1, 1, 0, 0): "HAPPY",
    (1, 0, 0, 0, 1): "SICK",     # thumb + pinky up
    (1, 0, 0, 0, 0): "fine",
}

SPEAK_TRIGGER = (0, 1, 1, 1, 0)  # index+middle+ring up = "speak sentence now"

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
    local_engine = pyttsx3.init()
    local_engine.say(text)
    local_engine.runAndWait()
    local_engine.stop()

def main():
    cap = cv2.VideoCapture(0)
    sentence = []
    last_sign = None
    hold_start = None
    added_this_hold = False
    HOLD_DURATION = 1.0

    print("Sign to Sentence running. Press 'q' to quit.")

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
                            full_sentence = " ".join(sentence)
                            speak(full_sentence)
                            sentence = []
                    else:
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

        cv2.rectangle(frame, (20, 20), (1000, 90), (0, 200, 0), -1)
        display_text = " ".join(sentence) if sentence else "..."
        cv2.putText(frame, f"Sentence: {display_text}", (30, 65),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)

        cv2.imshow("Sign to Sentence", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    hands.close()

if __name__ == "__main__":
    main()