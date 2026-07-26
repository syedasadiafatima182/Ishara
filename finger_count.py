import cv2
import mediapipe as mp

# Access the standard hand tracking tools safely
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

# Spin up the tracker configuration
hands = mp_hands.Hands(
    max_num_hands=1, 
    min_detection_confidence=0.7,
    min_tracking_confidence=0.5
)

# Open your computer's built-in webcam system
cap = cv2.VideoCapture(0)

while True:
    success, frame = cap.read()
    if not success:
        print("Waiting for webcam stream...")
        continue

    # Mirror your camera frame horizontally
    frame = cv2.flip(frame, 1)
    
    # Translate BGR colors to standard RGB colors for the AI
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = hands.process(rgb_frame)

    # Draw the structural joint vectors if a hand matches our confidence threshold
    if result.multi_hand_landmarks:
        for hand_landmarks in result.multi_hand_landmarks:
            mp_draw.draw_landmarks(
                frame, 
                hand_landmarks, 
                mp_hands.HAND_CONNECTIONS
            )

    # Open the dedicated user interface rendering window
    cv2.imshow("Finger Counter", frame)

    # Tap the 'q' key on your laptop keyboard anytime to quit smoothly
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
