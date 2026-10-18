import os
import re
import time
import threading
import cv2
import imageio

INPUT_FOLDER = r"C:\Users\Dell\Downloads\WhatsApp Unknown 2026-10-13 at 2.00.11 PM"
ASSETS_DIR = r"assets"
LOG_FILE = "labeled_log.txt"
os.makedirs(ASSETS_DIR, exist_ok=True)

class VideoPlayerThread(threading.Thread):
    def __init__(self, frames, fps):
        super().__init__()
        self.frames = frames
        self.fps = fps
        self.running = True
        self.daemon = True

    def run(self):
        cv2.namedWindow("ISL Clip Preview (Looping)", cv2.WINDOW_AUTOSIZE)
        delay = max(1, int(1000 / self.fps))
        idx = 0
        total = len(self.frames)

        while self.running and total > 0:
            bgr = cv2.cvtColor(self.frames[idx], cv2.COLOR_RGB2BGR)
            cv2.imshow("ISL Clip Preview (Looping)", bgr)
            key = cv2.waitKey(delay) & 0xFF
            if key == 27:  # Esc
                break
            idx = (idx + 1) % total

        cv2.destroyAllWindows()

    def stop(self):
        self.running = False
        time.sleep(0.05)
        cv2.destroyAllWindows()

def sanitize_word(name: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]', '', name).lower()

def load_log():
    history = {}
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            for line in f:
                parts = line.strip().split(":::")
                if len(parts) == 2:
                    history[parts[0]] = parts[1]
    return history

def save_log_entry(fname, word):
    with open(LOG_FILE, "a") as f:
        f.write(f"{fname}:::{word}\n")

def label_and_convert():
    if not os.path.exists(INPUT_FOLDER):
        print(f"Error: Folder not found: {INPUT_FOLDER}")
        return

    video_files = sorted([f for f in os.listdir(INPUT_FOLDER) if f.lower().endswith((".mp4", ".mov", ".mkv"))])
    total = len(video_files)
    
    if total == 0:
        print("No videos found in that folder.")
        return

    history = load_log()
    current_idx = 0

    print(f"\nLoaded {total} clips.")
    print("---------------------------------------------------------")
    print("Commands:")
    print(" - Type word name (e.g. food, water) and press ENTER.")
    print(" - Type 'b' or 'back' to return to the PREVIOUS clip.")
    print(" - Type 's' or 'skip' to skip current clip.")
    print(" - Type 'quit' to save and exit.")
    print("---------------------------------------------------------\n")

    while 0 <= current_idx < total:
        fname = video_files[current_idx]
        full_path = os.path.join(INPUT_FOLDER, fname)
        
        cap = cv2.VideoCapture(full_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        
        frames = []
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            resized = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            frames.append(rgb)
        cap.release()

        if not frames:
            print(f"Skipping unreadable clip: {fname}")
            current_idx += 1
            continue

        player = VideoPlayerThread(frames, fps)
        player.start()

        prev_label = history.get(fname, "")
        prompt = f"[{current_idx + 1}/{total}] Sign name"
        if prev_label:
            prompt += f" (current: '{prev_label}')"
        prompt += " ['b'=back, 's'=skip]: "

        user_input = input(prompt).strip()
        player.stop()

        cmd = user_input.lower()

        if cmd in ["quit", "exit"]:
            print("Progress saved. Exiting.")
            break

        if cmd in ["b", "back"]:
            if current_idx > 0:
                current_idx -= 1
                print("<< Moved back one clip.\n")
            else:
                print("Already at the first clip.\n")
            continue

        if cmd in ["s", "skip"]:
            print("Skipped.\n")
            current_idx += 1
            continue

        # If user pressed enter on an already-labeled video, keep existing
        if not user_input and prev_label:
            clean_word = prev_label
        else:
            clean_word = sanitize_word(user_input)

        if not clean_word:
            print("No label entered. Skipped.\n")
            current_idx += 1
            continue

        dest_gif = os.path.join(ASSETS_DIR, f"{clean_word}.gif")
        step = 2 if fps >= 24 else 1
        gif_frames = frames[::step]
        gif_fps = max(10, int(fps / step))

        try:
            imageio.mimsave(dest_gif, gif_frames, fps=gif_fps, loop=0)
            history[fname] = clean_word
            save_log_entry(fname, clean_word)
            print(f"✓ Saved: assets/{clean_word}.gif\n")
        except Exception as e:
            print(f"Error saving: {e}\n")

        current_idx += 1

    print("\nBatch labeling session finished.")

if __name__ == "__main__":
    label_and_convert()