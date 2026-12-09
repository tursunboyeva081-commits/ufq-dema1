# UFQ: 1-bosqich (Telegram orqali kirish)

Telegram Mini App + bot + FastAPI. Kirish kodi SMS bilan emas, Telegramdagi bot orqali keladi.

## Oqim
1. Foydalanuvchi botda /start bosadi va "Raqamni ulashish" tugmasini bosadi (raqam Telegram akkauntiga tegishliligi tekshiriladi).
2. Mini App'da shu raqamni kiritadi, server 6 xonali kodni botga yuboradi.
3. Kod kiritiladi, server sessiya tokenini beradi.

## Lokal ishga tushirish
    pip install -r requirements-dev.txt
    cp .env.example .env      # qiymatlarni to'ldiring
    pytest
    uvicorn ufq.main:app --reload

## Render (qo'lda)
1. Fayllarni GitHub reposiga yuklang.
2. Renderda Environment bo'limiga BOT_TOKEN, BOT_USERNAME, WEBHOOK_SECRET, SECRET_KEY qiymatlarini kiriting.
3. Deploy qiling: server ishga tushganda webhook o'zi o'rnatiladi.
4. BotFather'da bot menyu tugmasini PUBLIC_URL ga yo'naltiring.

## Muhim
- Renderning bepul rejasida disk vaqtinchalik: SQLite ma'lumotlari qayta deployda o'chadi. Demo uchun yetarli; keyingi bosqichda doimiy bazaga o'tamiz.
- Rollar: people (oddiy odam), shop (do'kon), admin. Hozir hamma "people" bo'lib ro'yxatdan o'tadi.
