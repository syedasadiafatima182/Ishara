# 🤟 Ishara — Authentic Indian Sign Language (ISL) Platform

Ishara is an AI-powered assistive communication platform bridging the communication divide between the Deaf/Hard-of-Hearing community and non-signers using authentic Indian Sign Language (ISL).

Unlike standard American Sign Language (ASL) models which rely mostly on single-handed gestures, Ishara natively implements **two-handed 3D spatial geometry** and **dynamic real-time fingerspelling fallback**.

---

## 🌟 Core Panels

### 1. Understand Them (ISL to Speech)
* **Real-Time 3D Landmark Tracking:** Dual-hand spatial analysis powered by MediaPipe and OpenCV.
* **Calibrated Hold & Release Logic:** Incorporates a 1.35s steady-hold duration and a hand-release requirement to eliminate accidental double-detections.
* **Text-to-Speech (TTS):** Offline speech synthesis via `pyttsx3` with an intuitive 3-finger gesture trigger to vocalize compiled sentences.

### 2. Help Them Understand You (Speech to ISL Signs)
* **Speech Recognition Engine:** Speech-to-text pipeline utilizing Google Speech API configured for Indian English (`en-IN`).
* **Whitelisted Video Playback:** Seamless display of authentic human ISL recorded video clips with automatic letterbox cropping.
* **Universal Fingerspelling Dictation:** Spells out unrecorded words letter-by-letter using authentic ISL alphabet reference charts (`letters/`).

### 3. Learn Sign Language (Interactive Practice)
* **Flashcard Memorization:** Visual cues and reference demonstrations for key ISL signs.
* **Real-Time Vision Quiz:** Computer vision feedback validating your gesture accuracy with persistent session scoring.
* **Dynamic Assist:** Context-aware hints if a gesture is not matched within a set timeframe.

---

## 🛠️ Tech Stack

* **GUI Framework:** [Flet](https://flet.dev/) (Flutter-powered asynchronous Python UI)
* **Computer Vision:** OpenCV, MediaPipe Hands
* **Speech & Audio:** SpeechRecognition, pyttsx3, PyAudio
* **Language:** Python 3.12+

---

## 🚀 Setup & Installation

### 1. Clone the Repository
```bash
git clone [https://github.com/syedasadiafatima182/Ishara.git](https://github.com/syedasadiafatima182/Ishara.git)
cd Ishara