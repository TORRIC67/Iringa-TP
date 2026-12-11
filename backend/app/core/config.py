"""All settings come from the .env file (or real environment variables)."""
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///./smarttaka.db"
    # ---- Supabase (Postgres) ----
    # The API keeps using SQLAlchemy; SUPABASE_DB_URL is the Supabase connection string
    # (Dashboard -> Project Settings -> Database -> Connection string). When it is set it
    # takes priority over DATABASE_URL above, so a Supabase deployment needs no code change.
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""  # server-side only; bypasses RLS. Never expose it to the frontend.
    SUPABASE_DB_URL: str = ""
    SECRET_KEY: str  # required: the app will not start without it
    ACCESS_TOKEN_MINUTES: int = 60 * 8
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]  # your React dev server
    # Optional pattern for origins allowed in addition to CORS_ORIGINS. For testing from a phone on your Wi-Fi
    # (the phone's address changes with every network) - see phone_mode.py. Leave empty on a hosted server.
    CORS_ORIGIN_REGEX: str = ""
    APP_URL: str = "http://localhost:5173"  # link customers get in the billing SMS

    # ---- payments ----
    # "harakapay", "snippe", or "mock" (fake, development only).
    # With "snippe", amounts below the Snippe minimum (TZS 500) automatically use HarakaPay.
    PAYMENT_PROVIDER: str = "harakapay"
    HARAKAPAY_API_KEY: str = ""
    HARAKAPAY_BASE_URL: str = "https://harakapay.net"
    HARAKAPAY_WEBHOOK_TOKEN: str = ""
    HARAKAPAY_WEBHOOK_URL: str = ""
    SNIPPE_API_KEY: str = ""
    SNIPPE_BASE_URL: str = "https://api.snippe.sh"
    # Optional: Payment Sessions (used for QR) are documented as JWT-authenticated. Set this
    # only if Snippe gives you a separate token; otherwise the API key above is used.
    SNIPPE_SESSION_TOKEN: str = ""
    SNIPPE_WEBHOOK_SECRET: str = ""  # Snippe dashboard -> Settings -> Webhook Secret
    SNIPPE_WEBHOOK_URL: str = ""     # e.g. https://iringatp-api.onrender.com/payments/webhooks/snippe
    MONTHLY_FEE_TZS: int = 500  # TZS 500 = Snippe minimum, so every monthly bill can use Snippe
    # Master switch for the PHONE payments (Mobile Money push, QR, wallet top-up). false = the customer can
    # only pay into the bank account and upload the receipt. Nothing is deleted: set PUSH_ENABLED=true
    # (Render dashboard -> Environment) to bring them back, no code change needed.
    PUSH_ENABLED: bool = False

    # ---- branding: the ONE place the system name lives. Change it here (or APP_NAME in .env / Render)
    # and it changes everywhere: login page, headers, browser tab, SMS texts, PDFs, payment descriptions.
    # The logo is the file backend/brand/logo.png (+ brand/favicon.png for the browser-tab icon).
    APP_NAME: str = "Iringa TP"
    SHOW_NAME_BESIDE_LOGO: bool = True  # set false when the logo image already contains the name

    # ---- customer support ("Huduma kwa Wateja") ----
    # Shown on the customer dashboard. WhatsApp is derived from it (0... -> 255...) unless
    # SUPPORT_WHATSAPP is set explicitly. Set these in .env / Render; no code change needed.
    SUPPORT_PHONE: str = "0746293922"
    SUPPORT_WHATSAPP: str = ""  # e.g. 255746293922; empty = derive from SUPPORT_PHONE

    # A customer only sees their payments from the last N months (a rolling window).
    # Older rows stay in the database for admins and reports; they are just not shown to the customer.
    CUSTOMER_HISTORY_MONTHS: int = 12

    # ---- bank transfer (customer pays into the company account, then uploads the receipt) ----
    BANK_ACCOUNT_NUMBER: str = "31410034454"  # empty = hide the bank option from customers
    BANK_NAME: str = "NMB"       # shown to the customer next to the number (override with BANK_NAME in .env)
    BANK_ACCOUNT_NAME: str = "ADMIN SALU"  # the name the account is registered under (override in .env)
    RECEIPT_MAX_MB: int = 5      # largest receipt image/PDF a customer can upload
    RECEIPT_MAX_UPLOADS_PER_DAY: int = 5  # per customer, so nobody floods the review queue

    # ---- phone verification (OTP) for new customers ----
    OTP_TTL_MINUTES: int = 10
    OTP_MAX_ATTEMPTS: int = 5               # wrong guesses allowed per code, then a new code is needed
    OTP_RESEND_COOLDOWN_SECONDS: int = 60   # minimum gap between two codes to the same phone
    OTP_MAX_SENDS_PER_HOUR: int = 5         # per phone number
    SIGNUP_MAX_PER_IP_PER_HOUR: int = 10    # public self-registrations from one address
    OTP_GLOBAL_MAX_PER_HOUR: int = 200      # hard ceiling on OTP SMS triggered by the public pages

    # ---- SMS (Briq) ----
    SMS_PROVIDER: str = "briq"  # "briq", "meseji" (real) or "mock" (prints the SMS in the server console)
    BRIQ_API_KEY: str = ""
    BRIQ_BASE_URL: str = "https://karibu.briq.tz"
    BRIQ_SENDER_ID: str = "BRIQ"  # use your approved sender ID
    MESEJI_API_KEY: str = ""
    MESEJI_BASE_URL: str = "https://meseji.co.tz/api/v1"
    MESEJI_SENDER_ID: str = "MESEJI"  # "MESEJI" is the default sender available to everyone; use your own once approved
    # Wording of the monthly billing SMS. Empty = the built-in text (see app/sms/service.py). To change the
    # wording without touching code, set BILLING_SMS_TEMPLATE in Render. Pieces you can use:
    #   {app} {name} {amount} {period} {bank} {account} {account_name} {url}
    # Keep it short: every 160 characters = 1 SMS charged.
    BILLING_SMS_TEMPLATE: str = ""
    # Same idea for the reminder an admin sends later in the month (empty = built-in wording).
    BILLING_REMINDER_TEMPLATE: str = ""
    # Secret that lets an outside timer (e.g. cron-job.org) start the monthly billing SMS on the 1st.
    # Empty = that door stays CLOSED. Set a long random value in Render to turn it on.
    CRON_SECRET: str = ""

    # ---- IoT bin sensors ----
    SENSOR_API_KEY: str = ""  # sensors send this in the X-Sensor-Key header. Empty = sensors are refused.
    BIN_FULL_THRESHOLD: int = 80  # % fill level at which a bin counts as "full"

    # ---- route optimization ----
    DEPOT_LATITUDE: float = -6.838848  # where trucks start and end the day - SET YOUR REAL DEPOT
    DEPOT_LONGITUDE: float = 39.271071
    FUEL_PRICE_TZS_PER_LITER: int = 3000  # PLACEHOLDER - set today's real pump price
    TRIP_FIXED_COST_TZS: int = 0          # optional extra cost per trip (driver allowance, etc.)
    STOP_SERVICE_MINUTES: int = 3         # time spent at each stop (placeholder)
    ROAD_FACTOR: float = 1.3              # estimate: road distance = straight line x this
    AVG_SPEED_KMH: float = 25.0           # estimate only: average city speed


settings = Settings()
