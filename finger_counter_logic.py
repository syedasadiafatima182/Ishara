import cv2
import mediapipe as mp
import numpy as np


def count_fingers(hand_landmarks, hand_label="Right"):
    """
    Counts raised fingers for a single hand based on MediaPipe 2D landmark coordinates.
    q
    Landmark Indices:
      Thumb: 4 (Tip), 3 (IP), 2 (MCP)
      Index: 8 (Tip), 6 (PIP)
      Middle: 12 (Tip), 10 (PIP)
      Ring: 16 (Tip), 14 (PIP)
      Pinky: 20 (Tip), 18 (PIP)
    """
    landmarks = hand_landmarks.landmark
    finger_states = []  # 1 for extended/open, 0 for folded/closed

    # 1. Thumb logic
    # Depends on hand orientation (Right vs Left hand)
    # When webcam frame is mirrored horizontally (cv2.flip(frame, 1)):
    # For a Right Hand facing camera: Thumb tip X is less than Thumb IP X when extended out.
    # For a Left Hand facing camera: Thumb tip X is greater than Thumb IP X when extended out.
    if hand_label == "Right":
        thumb_open = landmarks[4].x < landmarks[3].x
    else:
        thumb_open = landmarks[4].x > landmarks[3].x
    
    finger_states.append(1 if thumb_open else 0)

    # 2. Four Fingers (Index, Middle, Ring, Pinky)
    # In OpenCV image space, Y coordinates increase downwards.
    # A finger is raised/open if its TIP Y-coordinate is higher (smaller Y value) than PIP Y-coordinate.
    finger_tip_ids = [8, 12, 16, 20]
    finger_pip_ids = [6, 10, 14, 18]

    for tip_id, pip_id in zip(finger_tip_ids, finger_pip_ids):
        if landmarks[tip_id].y < landmarks[pip_id].y:
            finger_states.append(1)
        else:
            finger_states.append(0)

    return sum(finger_states), finger_states


def draw_green_screen_overlay(frame, total_count, hand_info_list):
    """
    Renders a dynamic green screen text overlay card on the frame displaying live finger count.
    """
    h, w, _ = frame.shape
    
    # Overlay Card Dimensions
    box_w, box_h = 320, 130
    box_x, box_y = 20, 20

    # Draw Green Screen Overlay Background (Chroma Green: BGR = (0, 255, 0))
    cv2.rectangle(frame, (box_x, box_y), (box_x + box_w, box_y + box_h), (0, 255, 0), cv2.FILLED)
    
    # Outer Border for Green Screen Card
    cv2.rectangle(frame, (box_x, box_y), (box_x + box_w, box_y + box_h), (0, 180, 0), 3)

    # Inner Green Screen Header Bar
    cv2.rectangle(frame, (box_x, box_y), (box_x + box_w, box_y + 30), (0, 200, 0), cv2.FILLED)
    cv2.putText(
        frame,
        "GREEN SCREEN HUD - LIVE COUNT",
        (box_x + 10, box_y + 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (0, 50, 0),
        1,
        cv2.LINE_AA
    )

    # Main Dynamic Finger Count Text
    count_text = f"FINGERS: {total_count}"
    cv2.putText(
        frame,
        count_text,
        (box_x + 15, box_y + 75),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.1,
        (0, 0, 0),
        3,
        cv2.LINE_AA
    )

    # Secondary Hand Status Text
    if hand_info_list:
        hands_str = ", ".join([f"{label} ({cnt})" for label, cnt in hand_info_list])
        status_text = f"Detected: {hands_str}"
    else:
        status_text = "Status: No Hand Detected"

    cv2.putText(
        frame,
        status_text,
        (box_x + 15, box_y + 110),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 80, 0),
        1,
        cv2.LINE_AA
    )


def main():
    # Initialize MediaPipe Hands solution (MediaPipe 0.10.14)
    mp_hands = mp.solutions.hands
    mp_drawing = mp.solutions.drawing_utils
    mp_drawing_styles = mp.solutions.drawing_styles

    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=2,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.5
    )

    # Open Default Webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam.")
        return

    print("Finger Counter initialized with MediaPipe 0.10.14.")
    print("Press 'q' or ESC to exit.")

    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            print("Warning: Empty frame received from webcam. Retrying...")
            continue

        # Flip horizontally for natural mirror display
        frame = cv2.flip(frame, 1)

        # Convert image color space from BGR to RGB for MediaPipe
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb_frame)

        total_finger_count = 0
        hand_info_list = []

        if results.multi_hand_landmarks:
            for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                # Retrieve handedness classification (Right or Left)
                hand_label = "Right"
                if results.multi_handedness:
                    hand_label = results.multi_handedness[idx].classification[0].label

                # Calculate raised fingers
                count, states = count_fingers(hand_landmarks, hand_label)
                total_finger_count += count
                hand_info_list.append((hand_label, count))

                # Draw Hand Skeleton with Custom Green Styling
                mp_drawing.draw_landmarks(
                    frame,
                    hand_landmarks,
                    mp_hands.HAND_CONNECTIONS,
                    mp_drawing_styles.get_default_hand_landmarks_style(),
                    mp_drawing_styles.get_default_hand_connections_style()
                )

        # Draw Dynamic Green Screen Text Overlay Card
        draw_green_screen_overlay(frame, total_finger_count, hand_info_list)

        # Display Window
        cv2.imshow("MediaPipe 0.10.14 - Live Finger Counter", frame)

        # Exit conditions: 'q' key or ESC key
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == 27:
            break

    cap.release()
    cv2.destroyAllWindows()
    hands.close()


if __name__ == "__main__":
    main()
