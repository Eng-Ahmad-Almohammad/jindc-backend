"""Captcha settings for the core django project."""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    CAPTCHA_SECRET_KEY=(str, ""),
)

REST_CAPTCHA = {
    "CAPTCHA_CACHE": "default",
    "CAPTCHA_TIMEOUT": 300,  # 5 minutes
    "CAPTCHA_LENGTH": 6,
    "CAPTCHA_FONT_SIZE": 30,
    "CAPTCHA_IMAGE_SIZE": (200, 50),
    "CAPTCHA_LETTER_ROTATION": (-35, 35),
    "CAPTCHA_FOREGROUND_COLOR": "#236962",
    "CAPTCHA_BACKGROUND_COLOR": "#ffffff",
    "FILTER_FUNCTION": "rest_captcha.captcha.filter_default",
    "NOISE_FUNCTION": "rest_captcha.captcha.noise_default",
}
