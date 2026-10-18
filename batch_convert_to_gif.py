import os
import glob
import cv2
import imageio

# 1. Folder where your 40 downloaded/cropped videos are located
# If they are in Downloads or a subfolder, update this path.
SOURCE_DIR = r"assets"  # or r"C:\Users\Dell\Downloads" if they are in Downloads

# 2. Destination folder for Ishara app
DEST_DIR = r"assets"
os.makedirs(DEST_DIR, exist_ok=True)

# Supported video extensions
VALID_EXTENSIONS = (".mp4", ".mov", ".avi", ".mkv", ".webm")

def convert_all_videos():
    # Find all video files in SOURCE_DIR
    files = [f for f in os.listdir(SOURCE_DIR) if f.lower().endswith(VALID_EXTENSIONS)]
    
    if not files:
        print(f"No video files found in '{SOURCE_DIR}'!")
        print("Make sure SOURCE_DIR points to the folder containing your 40 video clips.")
        return

    print(f"Found {len(files)} video clips. Starting automatic batch conversion to GIF...\n")

    success_count = 0
    for filename in files:
        input_path = os.path.join(SOURCE_DIR, filename)
        
        # Clean base name: e.g. "Water_bottle.mp4" -> "water.gif", "food_crop.mp4" -> "food.gif"
        raw_name = os.path.splitext(filename)[0].lower()
        # Clean out common clutter words from downloaders
        clean_name = raw_name.replace(" ", "").replace("-", "").replace("_gif", "").replace("crop", "")
        # Handle specific common names
        if "water" in clean_name: clean_name = "water"
        elif "food" in clean_name or "eat" in clean_name: clean_name = "food"
        elif "thank" in clean_name: clean_name = "thankyou"
        elif "doc" in clean_name: clean_name = "doctor"
        
        output_gif = os.path.join(DEST_DIR, f"{clean_name}.gif")

        try:
            cap = cv2.VideoCapture(input_path)
            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            
            # Step every 2nd frame if fps is high (keeps GIF lightweight and fast)
            step = 2 if fps >= 24 else 1
            gif_fps = max(10, int(fps / step))

            frames = []
            frame_idx = 0
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                if frame_idx % step == 0:
                    # Resize to clean app card aspect ratio (320x240)
                    h, w = frame.shape[:2]
                    resized = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)
                    rgb_frame = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
                    frames.append(rgb_frame)
                    
                frame_idx += 1
            
            cap.release()

            if frames:
                # Save as infinite looping GIF
                imageio.mimsave(output_gif, frames, fps=gif_fps, loop=0)
                print(f"[{success_count + 1}/{len(files)}] Done: {filename} -> {clean_name}.gif")
                success_count += 1
            else:
                print(f"Warning: Could not read frames from {filename}")

        except Exception as e:
            print(f"Error converting {filename}: {e}")

    print(f"\nFinished! Converted {success_count} clips into '{DEST_DIR}/' with zero manual effort.")

if __name__ == "__main__":
    convert_all_videos()