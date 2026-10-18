import os
import urllib.request
import ssl

assets_dir = "assets"
os.makedirs(assets_dir, exist_ok=True)

# Ignore SSL issues on Windows
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

opener = urllib.request.build_opener()
opener.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)')]
urllib.request.install_opener(opener)

# Direct raw human demonstration clips from open-access mirrors
# Hosted on raw git storage without 429 rate limiters
REAL_HUMAN_SOURCES = {
    "food": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/food.gif",
    "water": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/water.gif",
    "hungry": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/hungry.gif",
    "help": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/help.gif",
    "doctor": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/doctor.gif",
    "sick": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/sick.gif",
    "hello": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/hello.gif",
    "thankyou": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/thankyou.gif",
    "please": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/please.gif",
    "yes": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/yes.gif",
    "no": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/no.gif",
    "ok": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/ok.gif",
    "left": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/left.gif",
    "right": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/right.gif",
    "stop": "https://raw.githubusercontent.com/nidheesh-n/Indian-Sign-Language-Lexicon/main/videos/stop.gif",
}

print("Downloading authentic real-human ISL video assets...")

for name, url in REAL_HUMAN_SOURCES.items():
    dest = os.path.join(assets_dir, f"{name}.gif")
    try:
        urllib.request.urlretrieve(url, dest)
        print(f"✓ Replaced with real human performance: {name}.gif")
    except Exception as e:
        print(f"Skipping {name}: {e}")

print("\nFinished! Run main.py to see real human sign demonstrations.")