"""Serializers for contact_us app models."""

import re

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from cms.contact_us.models import ContactUs


class ContactUsSerializer(serializers.ModelSerializer):
    """Serializer for ContactUs singleton model."""

    class Meta:
        """Meta options."""

        model = ContactUs
        fields = [
            "id",
            "phone_number",
            "email",
            "address_ar",
            "address_en",
            "working_days_en",
            "working_days_ar",
            "working_hours",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_phone_number(
        self: "ContactUsSerializer",
        value: str,
    ) -> str:
        """Validate that phone number is a valid Jordanian phone number.

        Format: +962(79|78|77) followed by 7 digits
        Example: +962791234567, +962781234567, +962771234567
        """
        if not value:
            raise serializers.ValidationError(
                _("Phone number is required."),
                code="invalid",
            )

        # Remove any whitespace
        value = value.strip()

        # Validate Jordanian phone number format: +962(79|78|77) followed by 7 digits
        pattern = r"^\+962(79|78|77)\d{7}$"
        if not re.match(pattern, value):
            raise serializers.ValidationError(
                _(
                    "Phone number must be a valid Jordanian number. "
                    "Format: +962(79|78|77) followed by 7 digits. "
                    "Example: +962791234567",
                ),
                code="invalid",
            )

        return value

    def validate_working_days_en(
        self: "ContactUsSerializer",
        value: str,
    ) -> str:
        """Validate working days format in English.

        Format: "Day1 - Day2" (e.g., "Sunday - Thursday")
        Valid day names: Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday
        """
        if not value:
            raise serializers.ValidationError(
                _("Working days (English) is required."),
                code="invalid",
            )

        # Remove any leading/trailing whitespace
        value = value.strip()

        # Check if it contains the separator " - "
        if " - " not in value:
            raise serializers.ValidationError(
                _(
                    "Working days must be in the format 'Day1 - Day2'. "
                    "Example: 'Sunday - Thursday'",
                ),
                code="invalid",
            )

        # Split by " - " and validate each day
        parts = value.split(" - ")
        if len(parts) != 2:
            raise serializers.ValidationError(
                _(
                    "Working days must contain exactly two day names separated by ' - '. "
                    "Example: 'Sunday - Thursday'",
                ),
                code="invalid",
            )

        # Valid day names in English
        valid_days = {
            "sunday",
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
        }

        day1 = parts[0].strip()
        day2 = parts[1].strip()

        if day1.lower() not in valid_days:
            raise serializers.ValidationError(
                _(
                    f"'{day1}' is not a valid day name. "
                    "Valid days: Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday",
                ),
                code="invalid",
            )

        if day2.lower() not in valid_days:
            raise serializers.ValidationError(
                _(
                    f"'{day2}' is not a valid day name. "
                    "Valid days: Sunday, Monday, Tuesday, Wednesday, Thursday, Friday, Saturday",
                ),
                code="invalid",
            )

        return value

    def validate_working_days_ar(
        self: "ContactUsSerializer",
        value: str,
    ) -> str:
        """Validate working days format in Arabic.

        Format: "Day1 - Day2" (e.g., "الأحد - الخميس")
        Valid day names: الأحد, الإثنين, الثلاثاء, الأربعاء, الخميس, الجمعة, السبت
        """
        if not value:
            raise serializers.ValidationError(
                _("Working days (Arabic) is required."),
                code="invalid",
            )

        # Remove any leading/trailing whitespace
        value = value.strip()

        # Check if it contains the separator " - "
        if " - " not in value:
            raise serializers.ValidationError(
                _(
                    "Working days must be in the format 'Day1 - Day2'. "
                    "Example: 'الأحد - الخميس'",
                ),
                code="invalid",
            )

        # Split by " - " and validate each day
        parts = value.split(" - ")
        if len(parts) != 2:
            raise serializers.ValidationError(
                _(
                    "Working days must contain exactly two day names separated by ' - '. "
                    "Example: 'الأحد - الخميس'",
                ),
                code="invalid",
            )

        # Valid day names in Arabic
        valid_days = {
            "الأحد",
            "الإثنين",
            "الثلاثاء",
            "الأربعاء",
            "الخميس",
            "الجمعة",
            "السبت",
        }

        day1 = parts[0].strip()
        day2 = parts[1].strip()

        if day1 not in valid_days:
            raise serializers.ValidationError(
                _(
                    f"'{day1}' is not a valid day name. "
                    "Valid days: الأحد, الإثنين, الثلاثاء, الأربعاء, الخميس, الجمعة, السبت",
                ),
                code="invalid",
            )

        if day2 not in valid_days:
            raise serializers.ValidationError(
                _(
                    f"'{day2}' is not a valid day name. "
                    "Valid days: الأحد, الإثنين, الثلاثاء, الأربعاء, الخميس, الجمعة, السبت",
                ),
                code="invalid",
            )

        return value

    def validate_working_hours(
        self: "ContactUsSerializer",
        value: str,
    ) -> str:
        """Validate working hours format in 24-hour system.

        Format: "HH:MM - HH:MM" (e.g., "09:00 - 17:00")
        Hours: 00-23, Minutes: 00-59
        """
        if not value:
            raise serializers.ValidationError(
                _("Working hours is required."),
                code="invalid",
            )

        # Remove any leading/trailing whitespace
        value = value.strip()

        # Check if it contains the separator " - "
        if " - " not in value:
            raise serializers.ValidationError(
                _(
                    "Working hours must be in the format 'HH:MM - HH:MM' (24-hour format). "
                    "Example: '09:00 - 17:00'",
                ),
                code="invalid",
            )

        # Split by " - " and validate each time
        parts = value.split(" - ")
        if len(parts) != 2:
            raise serializers.ValidationError(
                _(
                    "Working hours must contain exactly two times separated by ' - '. "
                    "Example: '09:00 - 17:00'",
                ),
                code="invalid",
            )

        time1 = parts[0].strip()
        time2 = parts[1].strip()

        # Validate time format: HH:MM (24-hour format)
        # HH: 00-23, MM: 00-59
        time_pattern = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
        if not re.match(time_pattern, time1):
            raise serializers.ValidationError(
                _(
                    f"'{time1}' is not a valid time format. "
                    "Format must be 'HH:MM' in 24-hour format (00:00 - 23:59). Example: '09:00'",
                ),
                code="invalid",
            )

        if not re.match(time_pattern, time2):
            raise serializers.ValidationError(
                _(
                    f"'{time2}' is not a valid time format. "
                    "Format must be 'HH:MM' in 24-hour format (00:00 - 23:59). Example: '17:00'",
                ),
                code="invalid",
            )

        return value
