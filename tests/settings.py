from pathlib import Path
from secrets import token_urlsafe

SECRET_KEY = token_urlsafe()
ROOT_URLCONF = "urls"
INSTALLED_APPS = ["parks", "django.contrib.staticfiles", "django_record_picker"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
TEMPLATES = [
    {"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [Path(__file__).parent / "templates"], "APP_DIRS": True}
]
STATIC_URL = "/static/"
