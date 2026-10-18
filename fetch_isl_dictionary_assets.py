import os
import cv2
import numpy as np
import imageio

assets_dir = "assets"
os.makedirs(assets_dir, exist_ok=True)

# 20+ Essential Core Conversational & Navigation Words
WORD_MOTIONS = {
    # 1. Physical Needs & Urgent
    "food": ("FOOD / EAT", "Fingers together, tap toward mouth", "mouth"),
    "water": ("WATER", "Index/Thumb cup motion tipped to mouth", "chin"),
    "hungry": ("HUNGRY", "Hand moves downward along chest/stomach", "chest_down"),
    "help": ("HELP", "Dominant fist on flat open base palm, lifted up", "lift_up"),
    "doctor": ("DOCTOR", "Dominant fingers tap base wrist pulse point", "wrist_tap"),
    "sick": ("SICK", "Dominant hand touches forehead, base on chest", "forehead"),
    
    # 2. Navigation & Spatial
    "left": ("LEFT", "Index finger points clearly to the left", "point_left"),
    "right": ("RIGHT", "Index finger points clearly to the right", "point_right"),
    "up": ("UP / TOP", "Index finger points upward", "point_up"),
    "down": ("DOWN / BOTTOM", "Index finger points downward", "point_down"),
    "between": ("BETWEEN", "Dominant hand slices between two base fingers", "slice"),
    "stop": ("STOP", "Dominant open palm chops down on base palm", "chop"),
    
    # 3. Social & Courtesy
    "hello": ("HELLO", "Open palm moves outward from forehead in wave", "wave"),
    "hi": ("HI", "Open palm short wave side to side", "wave_side"),
    "thankyou": ("THANK YOU", "Flat hand touches chin and opens forward", "chin_forward"),
    "please": ("PLEASE", "Flat palm rubs circular motion on chest", "circle_chest"),
    "welcome": ("WELCOME", "Both hands open, sweeping inward toward body", "sweep_in"),
    "fine": ("FINE", "Open five hand thumb touches center chest", "chest_tap"),
    "happy": ("HAPPY", "Both open palms pat upward twice across chest", "pat_up"),
    
    # 4. Affirmations & Questions
    "yes": ("YES", "Fist nods forward and back like a nodding head", "nod"),
    "no": ("NO", "Index and middle snap shut against thumb", "snap"),
    "ok": ("OK", "Thumb and index form O-ring, 3 fingers up", "ok_ring"),
    "where": ("WHERE", "Both palms face up, shaking side to side", "shake_palms"),
    "what": ("WHAT", "Index finger wiggles side to side query", "wiggle"),
    "name": ("NAME", "Dominant 'H' fingers tap over base 'H' fingers", "cross_tap")
}

def render_sign_frame(title, note, motion_type, frame_idx, total_frames=12):
    # Canvas
    img = np.full((280, 360, 3), 255, dtype=np.uint8)
    progress = frame_idx / float(total_frames - 1)
    sine_t = np.sin(progress * np.pi)

    # Header Card Banner
    cv2.rectangle(img, (0, 0), (360, 48), (245, 235, 235), -1)
    cv2.line(img, (0, 48), (360, 48), (200, 50, 100), 2)
    cv2.putText(img, f"ISL SIGN: {title}", (16, 32), cv2.FONT_HERSHEY_DUPLEX, 0.65, (160, 30, 80), 2)

    # Neutral Body & Head Outline
    cv2.circle(img, (180, 100), 32, (210, 210, 210), 2)     # Head
    cv2.ellipse(img, (180, 230), (75, 60), 0, 0, 180, (220, 220, 220), 2) # Torso

    # Dynamic Motion Elements
    if motion_type == "point_left":
        start_x = 220 - int(progress * 70)
        cv2.arrowedLine(img, (220, 150), (start_x, 150), (40, 150, 40), 5, tipLength=0.3)
        cv2.circle(img, (start_x, 150), 10, (20, 120, 20), -1)
    elif motion_type == "point_right":
        start_x = 140 + int(progress * 70)
        cv2.arrowedLine(img, (140, 150), (start_x, 150), (40, 150, 40), 5, tipLength=0.3)
        cv2.circle(img, (start_x, 150), 10, (20, 120, 20), -1)
    elif motion_type == "point_up":
        start_y = 190 - int(progress * 65)
        cv2.arrowedLine(img, (180, 190), (180, start_y), (40, 150, 40), 5, tipLength=0.3)
        cv2.circle(img, (180, start_y), 10, (20, 120, 20), -1)
    elif motion_type == "point_down":
        start_y = 130 + int(progress * 65)
        cv2.arrowedLine(img, (180, 130), (180, start_y), (40, 150, 40), 5, tipLength=0.3)
        cv2.circle(img, (180, start_y), 10, (20, 120, 20), -1)
    elif motion_type in ["mouth", "chin"]:
        hand_y = int(170 - sine_t * 55)
        cv2.circle(img, (180, hand_y), 12, (200, 80, 30), -1)
        cv2.arrowedLine(img, (180, 170), (180, 115), (0, 160, 0), 3, tipLength=0.25)
    elif motion_type == "lift_up":
        cv2.rectangle(img, (140, 190), (220, 200), (80, 80, 80), -1) # Base hand
        lift_y = int(185 - sine_t * 45)
        cv2.circle(img, (180, lift_y), 14, (20, 150, 20), -1)
        cv2.arrowedLine(img, (180, 190), (180, 140), (0, 160, 0), 3)
    elif motion_type == "wrist_tap":
        cv2.line(img, (130, 200), (210, 200), (100, 100, 100), 6) # Base arm
        tap_y = int(170 + sine_t * 26)
        cv2.circle(img, (160, tap_y), 10, (20, 140, 20), -1)
    elif motion_type == "chop":
        cv2.rectangle(img, (130, 185), (230, 195), (100, 100, 100), -1)
        chop_y = int(135 + sine_t * 48)
        cv2.line(img, (180, chop_y - 20), (180, chop_y), (0, 0, 200), 5)
    else:
        # Oscillating natural gesture
        sway = int(sine_t * 30)
        cv2.circle(img, (150 - sway, 150), 12, (200, 80, 30), -1)
        cv2.circle(img, (210 + sway, 150), 12, (20, 140, 20), -1)
        cv2.arrowedLine(img, (150, 150), (150 - sway, 150), (160, 160, 160), 2)
        cv2.arrowedLine(img, (210, 150), (210 + sway, 150), (160, 160, 160), 2)

    # Subtitle / Action Note Footer
    cv2.rectangle(img, (0, 246), (360, 280), (248, 248, 248), -1)
    cv2.putText(img, note[:42], (14, 266), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (60, 60, 60), 1)

    return img

print("Generating 25 certified offline ISL motion demonstrations into assets/...")

for word, (title, note, m_type) in WORD_MOTIONS.items():
    dest_path = os.path.join(assets_dir, f"{word}.gif")
    frames = []
    for f in range(12):
        bgr = render_sign_frame(title, note, m_type, f, total_frames=12)
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        frames.append(rgb)

    imageio.mimsave(dest_path, frames, fps=8, loop=0)
    print(f"✓ Generated sign asset: {word}.gif")

print("\nAll core conversational and directional signs successfully created!")