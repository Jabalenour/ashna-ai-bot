# 🤖 Ashna AI — Smart Telegram AI Bot

একটা পূর্ণাঙ্গ AI Telegram Bot — ChatGPT-এর মতো চ্যাট, ছবি বোঝা (vision), ছবি জেনারেশন, মেমোরি, মডেল/ব্যক্তিত্ব সিলেক্ট — সব একসাথে।

---

## ✨ ফিচার

| ফিচার | বর্ণনা |
|---|---|
| 💬 **স্মার্ট চ্যাট** | বাংলা / Banglish / English / Hindi — যেই ভাষায় লিখবেন সেই ভাষায় উত্তর। Markdown সাপোর্ট। |
| 🧠 **মডেল সিলেক্ট** | `/model` → Flash / Pro / Lite বাছাই, ইউজার-প্রতি সেভ হয় |
| 🎭 **ব্যক্তিত্ব (Style)** | `/style` → সাধারণ / কোডার / শিক্ষক / রাইটার / অ্যানালিস্ট |
| 🖼 **Vision** | যেকোনো ছবি পাঠান → বর্ণনা, লেখা পড়া, প্রশ্নের উত্তর (ক্যাপশন দিলে সেই অনুযায়ী) |
| 🎨 **ছবি জেনারেশন** | `/img সোনালি বিড়াল` বা `img সোনালি বিড়াল` — Gemini image + ফ্রি ফলব্যাক |
| 🧵 **মেমোরি** | শেষ ১৬টি মেসেজ মনে রাখে (SQLite-এ), `/clear` দিয়ে মুছে ফেলা যায় |
| 🔑 **মাল্টি API key** | একাধিক Gemini key দিলে লোড হলে অটো রোটেট — 429/503 এ কম downtime |
| 🚀 **Render-ready** | `render.yaml`, `Dockerfile`, `Procfile` সহ — এক ক্লিকে হোস্ট |

---

## 🧰 যা যা লাগবে

1. **Telegram Bot Token** — [@BotFather](https://t.me/BotFather) → `/newbot` → নাম দিন → টোকেন কপি করুন
2. **Gemini API Key (ফ্রি)** — [aistudio.google.com/apikey](https://aistudio.google.com/apikey) → Create API key
3. একটা GitHub অ্যাকাউন্ট + Render অ্যাকাউন্ট (হোস্টের জন্য)

---

## 💻 রান করার আগে: `.env` তৈরি

`.env.example` ফাইলটার নাম বদলে `.env` করুন এবং ভেতরে বসান:

```env
TELEGRAM_BOT_TOKEN=আপনার_বট_টোকেন
GEMINI_API_KEY=আপনার_জেমিনি_কি
```

> ⚠️ `.env` ফাইলটা কোথাও পাবলিশ/শেয়ার করবেন না — এতে আপনার key থাকে।

---

## 🖥️ ধাপ ১: নিজের PC-তে চালানো (টেস্ট)

```bash
# ১) ফোল্ডারে ঢুকুন
cd telegram-ai-bot

# ২) ভার্চুয়াল এনভায়রনমেন্ট
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# ৩) লাইব্রেরি ইনস্টল
pip install -r requirements.txt

# ৪) .env বানান (উপরের ধাপ)

# ৫) চালু করুন
python main.py
```

টার্মিনালে `Bot @your_bot ready ✅` দেখলেই টেলিগ্রামে গিয়ে `/start` দিন — বট চলবে।

---

## ☁️ ধাপ ২: Render-এ হোস্ট (24/7 চালু থাকবে)

### পদ্ধতি A — Blueprint (সবচেয়ে সহজ)

1. পুরো `telegram-ai-bot` ফোল্ডারটা GitHub-এ পুশ করুন
2. Render → **New** → **Blueprint** → আপনার repo সিলেক্ট করুন
3. Render `render.yaml` পড়ে নিজেই সেটআপ করবে
4. **Environment** ট্যাবে `TELEGRAM_BOT_TOKEN` ও `GEMINI_API_KEY` বসান → Deploy

### পদ্ধতি B — ম্যানুয়াল

1. Render → **New** → **Background Worker** (polling-এর জন্য এটাই সেরা)
2. Repo কানেক্ট করুন
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python main.py`
3. **Environment Variables** যোগ করুন:
   - `TELEGRAM_BOT_TOKEN`
   - `GEMINI_API_KEY`
   - `DB_PATH` = `/var/data/bot.db`
4. **Disks** → Add Disk → Mount Path `/var/data`, Size 1 GB (মেমোরি সেভ থাকবে)
5. Deploy 🚀

> 💡 **Web Service** চাইলে start command একই রাখুন — `WEBHOOK_URL` না দিলে বট polling-এ চলবে (Render-এ এটাই সবচেয়ে নির্ভরযোগ্য)।
> ⚠️ ফ্রি প্ল্যানে সার্ভিস ঘুমিয়ে পড়ে ও disk থাকে না। ২৪/৭ + মেমোরির জন্য **Starter** প্ল্যান নিন।

---

## 📱 ব্যবহার

| আপনি লিখবেন | বট করবে |
|---|---|
| `ভালোবাসা নিয়ে একটা কবিতা লেখো` | সুন্দর কবিতা লিখবে |
| `img একটি ভবিষ্যতের নিওন শহর` | ছবি বানিয়ে পাঠাবে |
| `/img সোনালি রঙের বিড়াল` | ছবি বানাবে |
| ছবি পাঠান (ক্যাপশন ছাড়া) | ছবি বিশ্লেষণ করবে |
| ছবি + ক্যাপশন "এতে কী লেখা আছে?" | ছবির লেখা পড়ে উত্তর দেবে |
| `/model` | মডেল বদলানোর মেনু |
| `/style` | ব্যক্তিত্ব বদলানোর মেনু |
| `/clear` | মেমোরি রিসেট |
| `/id` | আপনার Telegram ID |

---

## 📂 ফাইল স্ট্রাকচার

```
telegram-ai-bot/
├── main.py           # বটের মূল লজিক (হ্যান্ডলার, কমান্ড)
├── ai.py             # Gemini client: chat / vision / image + key rotation
├── config.py         # সেটিংস, মডেল ও স্টাইল তালিকা, system prompt
├── storage.py        # SQLite: ইউজার প্রেফারেন্স + চ্যাট মেমোরি
├── requirements.txt
├── .env.example
├── render.yaml       # Render blueprint
├── Dockerfile        # VPS / Docker হোস্টের জন্য
├── Procfile
├── runtime.txt
└── README.md
```

---

## ❗ সমস্যা হলে

| সমস্যা | সমাধান |
|---|---|
| `TELEGRAM_BOT_TOKEN ... সেট করুন` | `.env` ফাইলে টোকেন আছে কিনা দেখুন, ফোল্ডারের রুটে থাকতে হবে |
| `Gemini 400` | মডেলের নাম ভুল — `gemini-2.5-flash` ব্যবহার করুন |
| `Gemini 429` | ফ্রি কোটা শেষ — `.env`-এ আরেকটা key দিন (কমা দিয়ে একাধিক) |
| বট উত্তর দেয় না | টার্মিনাল লগ দেখুন; অন্য জায়গায় একই টোকেনে বট চলছে কিনা (একসাথে দুটো নয়) |
| ছবি তৈরি হয় না | `IMAGE_MODEL` ফ্রি টিয়ারে নাও থাকতে পারে — বট নিজেই ফ্রি ফলব্যাকে চলে যায় |
| Render-এ মেমোরি হারায় | Persistent Disk `/var/data` + `DB_PATH=/var/data/bot.db` |

---

## 🔒 নিরাপত্তা

- `.env` কখনো GitHub-এ পুশ করবেন না (`.gitignore`-এ আছে)
- টোকেন লিক হলে BotFather-এ `/revoke` দিন
- পাবলিক বট বানালে `ALLOW_GROUPS=false` করে গ্রুপ স্প্যাম আটকাতে পারেন

---

Made with ❤️ by **Ashna AI**
