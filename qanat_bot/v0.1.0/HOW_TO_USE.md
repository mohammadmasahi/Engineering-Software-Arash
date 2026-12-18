# How to use — Qanat Bot v0.1.0

## Setup
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Configuration
Set the following environment variables in your shell before running (do not commit credentials):
- `TOKEN`

Inspect source for additional service configuration. The .env.example is a reference, not automatically loaded.

## Start
```text
python qanat_bot_v0_1_0.py
```

## فارسی
محیط مجازی بسازید، وابستگی‌ها را نصب کنید و متغیرهای محیطی را با مقادیر شخصی تنظیم کنید. ابتدا در محیط آزمایشی اجرا کنید.

## Windows CMD configuration / تنظیمات ویندوز
Set variables in the same CMD window before running. فایل نمونه به صورت خودکار بارگذاری نمی‌شود.
```cmd
set "TOKEN=YOUR_VALUE_HERE"
set "chat_id=YOUR_VALUE_HERE"
python "qanat_bot_v0_1_0.py"
```
For numeric IDs replace YOUR_VALUE_HERE with digits (including minus sign if required). Never commit real credentials.
