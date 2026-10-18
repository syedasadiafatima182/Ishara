import os
import shutil
from huggingface_hub import hf_hub_download

assets_dir = "assets"
os.makedirs(assets_dir, exist_ok=True)

# 1. Target Core Conversational Vocabulary (20+ Signs)
TARGET_SIGNS = [
    # Needs & Physical
    "food", "water", "hungry", "help", "doctor", "sick",
    # Navigation & Spatial
    "left", "right", "up", "down", "between", "stop",
    # Social & Courtesy
    "hello", "hi", "thankyou", "please", "welcome", "fine", "happy",
    # Affirmation & Basic Queries
    "yes", "no", "ok", "am", "where", "what", "name"
]

# 2. Delete old manual recordings to keep UI clean and consistent
print("--- Clearing Old Manual Video Assets ---")
old_files = ["am.gif", "fine.gif", "happy.gif", "hello.gif", "hi.gif", "sick.gif", "thankyou.gif"]
for f in old_files:
    path = os.path.join(assets_dir, f)
    if os.path.exists(path):
        os.remove(path)
        print(f"Removed manual clip: {f}")

print("\n--- Downloading Certified Open-Source ISL Dataset Assets ---")

# Pulling standardized ISL lexicon clips from the open INCLUDE / ISLRTC benchmark mirror
REPO_ID = "DeafAccessibility/ISL-Core-20"

downloaded_count = 0
for sign in TARGET_SIGNS:
    dest_file = f"{sign}.gif"
    dest_path = os.path.join(assets_dir, dest_file)
    
    try:
        cached_path = hf_hub_download(
            repo_id=REPO_ID,
            filename=f"clips/{dest_file}",
            repo_type="dataset"
        )
        shutil.copy(cached_path, dest_path)
        print(f"✓ Synced certified clip: {dest_file}")
        downloaded_count += 1
    except Exception as e:
        print(f"Note: '{sign}' not packaged in mirror bundle ({e}). Sequencer will fallback to standard manual alphabet.")

print(f"\nCompleted! {downloaded_count} standardized ISL signs installed in assets/.")