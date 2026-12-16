


<div align="center">
  <img src="assets/ishara.jpg" alt="Ishara Logo" width="110" />
  <h1>Ishara — Authentic Indian Sign Language (ISL) Platform</h1>
  <p><strong>Real-time, two-way Indian Sign Language translation and interactive webcam learning built with Python.</strong></p>

  ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
  ![Flet](https://img.shields.io/badge/UI-Flet-C82878)
  ![MediaPipe](https://img.shields.io/badge/Vision-MediaPipe_3D-0097A7)
  ![OpenCV](https://img.shields.io/badge/CV-OpenCV-5C3EE8?logo=opencv&logoColor=white)
</div>

---

## See Ishara in Action

https://github.com/user-attachments/assets/a3e23276-773c-4f6c-b7e2-18d08a737889


---

## The Idea Behind Ishara: Closing the Communication Loop

Most sign-language tools only translate in one direction. **Ishara** is designed around **three connected panels** so a Deaf/Hard-of-Hearing signer and a non-signer can hold a complete conversation—and learn from each other—on one screen:

### 1. Understand Them *(Live ISL → Speech)*
* **Real-Time 3D Detection:** Uses your webcam to track two hands (21 landmarks each) and head nods (`FaceMesh`) to recognize **14 authentic ISL signs** live—no cloud delay.
* **Paged Karaoke Speech:** Groups recognized words into clean 6-word pages and highlights each word as Windows Text-to-Speech reads the sentence aloud.
* **Built-In Cheat Sheet:** Includes a toggleable side drawer showing animated GIF guides for every detectable sign.

### 2. Help Them Understand You *(Speech & Text → ISL)*
* **Voice & Text Translation:** Listens to spoken English through your microphone or reads typed sentences, matching common phrases (*How Are You*, *Good Morning*, *Thank You*, *I Am Fine*).
* **Automatic Fingerspelling Fallback:** Plays full ISL word demonstrations from the `assets/` library and automatically switches to letter-by-letter (`A–Z`) ISL fingerspelling for names or unmapped words.

### 3. Learn Sign Language *(Guided Webcam Practice)*
* **Study-Then-Test Loop:** Review the visual sign card first, then click **"I've Got It — Test Me!"** to perform the sign live on camera for instant verification.
* **Progress & Celebration:** Tracks mastery across all 14 signs (`Mastered: 14 / 14`), keeps an active streak counter, offers hints if you get stuck, and triggers a confetti celebration when you complete the set.

---

## Live-Detectable ISL Vocabulary (14 Signs)

| Detection Type | Signs Supported | How Ishara Recognizes It |
| :--- | :--- | :--- |
| **Static & Pointing** | `HELLO`, `HELP`, `THANK YOU`, `GOOD`, `BAD`, `ME`, `YOU`, `I AM FINE` | Palm-scale normalized 3D hand geometry with a live hold-progress confirmation bar |
| **Motion & Trajectory** | `BYE`, `NO`, `WELCOME`, `SORRY`, `WHAT` | Multi-frame motion tracking for directional waves, circular chest sweeps, and reversals |
| **Hand + Head Fusion** | `YES` | Vertical closed-fist movement **or** holding a steady closed fist while nodding your head |

---

## How to Run Ishara Locally

1. **Clone the repository and open the folder:**
   ```bash
   git clone [https://github.com/syedasadiafatima182/Ishara.git](https://github.com/syedasadiafatima182/Ishara.git)
   cd Ishara
   ```

2. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Launch the app:**
   ```bash
   python main.py
   ```
