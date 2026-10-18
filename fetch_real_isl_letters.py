import os
import cv2
import numpy as np

letters_dir = os.path.join("assets", "letters")
os.makedirs(letters_dir, exist_ok=True)

# Contact point definitions for standard 2-handed ISL manual alphabet
DESCRIPTIONS = {
    "A": ("Dominant Index touches Base Thumb tip", 1),
    "B": ("Both hands form overlapping circles", 0),
    "C": ("Dominant hand curved in a C-arc", 0),
    "D": ("Dominant Index touches Base Thumb+Index ring", 0),
    "E": ("Dominant Index touches Base Index tip", 2),
    "F": ("Dominant Index+Middle rest on Base Index+Middle", 0),
    "G": ("Both fists together, dominant on top", 0),
    "H": ("Dominant palm swipes Base flat palm", 0),
    "I": ("Dominant Index touches Base Middle tip", 3),
    "J": ("Dominant Index traces down Base Middle to palm", 3),
    "K": ("Dominant bent Index touches Base Index knuckle", 0),
    "L": ("Dominant Index rests across Base open palm", 0),
    "M": ("Dominant three fingers rest on Base palm", 0),
    "N": ("Dominant two fingers rest on Base palm", 0),
    "O": ("Dominant Index touches Base Ring tip", 4),
    "P": ("Dominant Index touches Base Index loop", 0),
    "Q": ("Dominant thumb+index ring hooks Base thumb", 0),
    "R": ("Dominant crossed fingers rest on Base palm", 0),
    "S": ("Dominant pinky hooks Base pinky", 5),
    "T": ("Dominant Index touches Base palm edge", 0),
    "U": ("Dominant Index touches Base Pinky tip", 5),
    "V": ("Dominant 'V' fingers rest on Base open palm", 0),
    "W": ("Both hands interlock fingers spread wide", 0),
    "X": ("Dominant Index crosses over Base Index", 0),
    "Y": ("Dominant thumb+index fork rests in Base V-cleft", 0),
    "Z": ("Dominant hand bent at angle against Base palm", 0),
}

def draw_hand_diagram(letter, desc, vowel_target=0):
    img = np.full((360, 420, 3), 255, dtype=np.uint8)

    # Frame & Title
    cv2.rectangle(img, (12, 12), (408, 348), (200, 40, 120), 3)
    cv2.putText(img, f"ISL MANUAL SIGN: {letter}", (30, 48), cv2.FONT_HERSHEY_DUPLEX, 0.85, (200, 40, 120), 2)
    cv2.putText(img, "Two-Handed Posture", (30, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)

    # Base Hand representation (Left hand with 5 digits)
    wrist = (140, 290)
    palm = (150, 220)
    cv2.circle(img, wrist, 8, (60, 60, 60), -1)
    cv2.circle(img, palm, 16, (200, 140, 40), -1)
    cv2.line(img, wrist, palm, (80, 80, 80), 4)

    # Base hand fingers (Thumb, Index, Middle, Ring, Pinky)
    tips = {
        1: (85, 185),   # Thumb
        2: (115, 130),  # Index
        3: (150, 115),  # Middle
        4: (185, 130),  # Ring
        5: (215, 155),  # Pinky
    }
    finger_labels = {1: "Th", 2: "Idx", 3: "Mid", 4: "Rng", 5: "Pnk"}

    for idx, tip in tips.items():
        is_target = (idx == vowel_target)
        color = (0, 0, 220) if is_target else (180, 100, 30)
        thick = 4 if is_target else 3
        cv2.line(img, palm, tip, color, thick)
        cv2.circle(img, tip, 9 if is_target else 6, color, -1)
        cv2.putText(img, finger_labels[idx], (tip[0] - 12, tip[1] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (80, 80, 80), 1)

    # Dominant Pointer Hand representation
    dom_wrist = (340, 290)
    dom_knuckle = (300, 220)
    cv2.circle(img, dom_wrist, 8, (60, 60, 60), -1)
    cv2.line(img, dom_wrist, dom_knuckle, (80, 80, 80), 4)

    if vowel_target in tips:
        target_tip = tips[vowel_target]
        cv2.line(img, dom_knuckle, target_tip, (20, 140, 20), 4)
        cv2.circle(img, target_tip, 12, (0, 180, 0), 2)
        cv2.putText(img, "CONTACT POINT", (target_tip[0] - 40, target_tip[1] - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 140, 0), 2)
    else:
        target_point = (210, 190)
        cv2.line(img, dom_knuckle, target_point, (20, 140, 20), 4)
        cv2.circle(img, target_point, 8, (20, 140, 20), -1)

    cv2.putText(img, "Base Hand", (95, 320), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 100, 30), 2)
    cv2.putText(img, "Active Pointer", (265, 320), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 140, 20), 2)

    cv2.rectangle(img, (20, 328), (400, 344), (245, 245, 245), -1)
    cv2.putText(img, desc[:45], (25, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 30), 1)

    return img

print("Generating 26 authentic two-handed ISL diagrams locally...")
for char, (desc, target) in DESCRIPTIONS.items():
    dest_path = os.path.join(letters_dir, f"{char}.png")
    diagram = draw_hand_diagram(char, desc, target)
    cv2.imwrite(dest_path, diagram)
    print(f"✓ Created: {char}.png")

print("\nAll 26 hand posture diagrams are generated in assets/letters/!")