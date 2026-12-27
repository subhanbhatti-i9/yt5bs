# YT5BS

Free website: YouTube link paste karo, video (best / 1080p / 720p / 480p / 360p) ya audio MP3 download karo. Sign-up nahi, code me koi download limit nahi.

Sirf apni ya permission wali videos download karen. Copyright aur YouTube Terms ka khayal rakhen.

## Apne computer par chalana
1. Python 3 aur ffmpeg install karen.
2. `pip install -r requirements.txt`
3. `python3 app.py`
4. Browser me kholen: http://localhost:8000

## Internet par live karna
Ye website sirf static hosting (Cloudflare Pages waghera) par nahi chalegi, kyun ke download server par hota hai. Docker wala server chahiye: Render, Railway, Fly.io ya apna VPS.
- Render: New Web Service -> ye folder/repo -> Docker -> deploy.
- VPS: `docker build -t yt5bs . && docker run -p 80:8000 yt5bs`

## Seedhi baat (limits)
- "Unlimited" code me hai, lekin asal limit server ki hai: bandwidth, disk aur ek waqt me downloads (default 2 parallel, `MAX_PARALLEL` se badal sakte hain).
- YouTube aksar server ki IP ko bot samajh kar rok deta hai ("Sign in to confirm you're not a bot"). Aisi surat me kuch dair baad ya doosre server/IP se try karna parta hai.
- Public website par copyright shikayat aaye to hosting band ho sakti hai.
- Age-restricted, private aur live videos download nahi hongi.
