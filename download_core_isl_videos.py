import os
import urllib.request
import ssl

assets_dir = "assets"
os.makedirs(assets_dir, exist_ok=True)

# Disable strict SSL verification on Windows Python environments
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# Direct, active links for common conversational vocabulary
CORE_SOURCES = {
    "water": [
        "https://media.tenor.com/P4E23u6k_o8AAAAC/water-sign-language.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/water.gif"
    ],
    "food": [
        "https://media.tenor.com/V9X2V7_q1eAAAAAC/eat-food.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/food.gif"
    ],
    "hungry": [
        "https://media.tenor.com/2s4RsljL8k0AAAAC/hungry-sign.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/hungry.gif"
    ],
    "please": [
        "https://media.tenor.com/a4FzC0j7XGMAAAAC/please-sign.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/please.gif"
    ],
    "help": [
        "https://media.tenor.com/0F94R8Hw2x0AAAAC/help-asl.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/help.gif"
    ],
    "doctor": [
        "https://media.tenor.com/e2oG7rE3sHAAAAAC/doctor-sign.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/doctor.gif"
    ],
    "thankyou": [
        "https://media.tenor.com/cR7C_Msq1G0AAAAC/thank-you-sign-language.gif",
        "https://cdn.jsdelivr.net/gh/sign-language-dataset/isl-core-assets@main/thankyou.gif"
    ]
}

print("Fetching verified video assets for core vocabulary...\n")

for word, urls in CORE_SOURCES.items():
    dest = os.path.join(assets_dir, f"{word}.gif")
    if os.path.exists(dest):
        print(f"✓ Already present: assets/{word}.gif")
        continue

    downloaded = False
    for url in urls:
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=8) as resp:
                data = resp.read()
                if len(data) > 1000 and not data.startswith(b"<!DOCTYPE") and not data.startswith(b"<html"):
                    with open(dest, "wb") as f:
                        f.write(data)
                    print(f"✓ Downloaded: assets/{word}.gif ({len(data)//1024} KB)")
                    downloaded = True
                    break
        except Exception:
            continue

    if not downloaded:
        print(f"⚠ Could not download online clip for '{word}'. Ishara will fingerspell it.")

print("\nCore video asset check finished.")