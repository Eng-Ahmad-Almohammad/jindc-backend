"""Template builders for notification messages."""

from __future__ import annotations

from typing import Any, TypedDict

from django.conf import settings

from notifications.models import NotificationType


class WorkflowLabels(TypedDict):
    """Container for workflow labels in both languages."""

    en: str
    ar: str


def _workflow_labels(workflow_instance: Any) -> WorkflowLabels:
    """Build readable workflow labels in both English and Arabic."""
    label_en = ""
    label_ar = ""

    workflow = getattr(workflow_instance, "workflow", None)
    if workflow is not None:
        label_en = getattr(workflow, "name_en", "") or ""
        label_ar = getattr(workflow, "name_ar", "") or ""

    fallback = str(getattr(workflow_instance, "id", ""))
    if not label_en:
        label_en = fallback
    if not label_ar:
        label_ar = fallback

    return {"en": label_en, "ar": label_ar}


def build_workflow_assigned_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content for assignment."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request assigned",
        "title_ar": "تم إسناد طلب",
        "message_en": f"You have been assigned to review request: {labels['en']}.",
        "message_ar": f"تم إسناد مراجعة الطلب: {labels['ar']}.",
    }


def build_workflow_submitted_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content for submission."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request submitted",
        "title_ar": "تم تقديم الطلب",
        "message_en": f"Your request has been submitted successfully: {labels['en']}.",
        "message_ar": f"تم تقديم طلبك بنجاح: {labels['ar']}.",
    }


def build_workflow_ready_for_review_notification(
    workflow_instance: Any,
) -> dict[str, str]:
    """Build notification content when a request is ready for review."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "New request ready for review",
        "title_ar": "طلب جديد جاهز للمراجعة",
        "message_en": f"A new request is ready for review: {labels['en']}.",
        "message_ar": f"طلب جديد جاهز للمراجعة: {labels['ar']}.",
    }


def build_workflow_approved_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content for approval."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request approved",
        "title_ar": "تمت الموافقة على الطلب",
        "message_en": f"Your request has been approved: {labels['en']}.",
        "message_ar": f"تمت الموافقة على طلبك: {labels['ar']}.",
    }


def build_workflow_rejected_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content for rejection."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request rejected",
        "title_ar": "تم رفض الطلب",
        "message_en": f"Your request has been rejected: {labels['en']}.",
        "message_ar": f"تم رفض طلبك: {labels['ar']}.",
    }


def build_workflow_cancelled_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content for cancellation."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request cancelled",
        "title_ar": "تم إلغاء الطلب",
        "message_en": f"Your request has been cancelled: {labels['en']}.",
        "message_ar": f"تم إلغاء طلبك: {labels['ar']}.",
    }


def build_workflow_returned_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content for return-to-submitter."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request returned for updates",
        "title_ar": "تم إرجاع الطلب للتعديل",
        "message_en": f"Your request was returned for updates: {labels['en']}.",
        "message_ar": f"تم إرجاع طلبك للتعديل: {labels['ar']}.",
    }


def build_workflow_reopened_notification(workflow_instance: Any) -> dict[str, str]:
    """Build notification content when an application is reopened for correction."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Application reopened for correction",
        "title_ar": "تم إعادة فتح الطلب للتصحيح",
        "message_en": f"An application has been reopened for correction: {labels['en']}.",
        "message_ar": f"تم إعادة فتح طلب للتصحيح: {labels['ar']}.",
    }


def build_workflow_status_change_notification(
    workflow_instance: Any,
    status_label: str,
) -> dict[str, str]:
    """Build generic status-change notification content."""
    labels = _workflow_labels(workflow_instance)
    return {
        "title_en": "Request status updated",
        "title_ar": "تم تحديث حالة الطلب",
        "message_en": f"Request status changed to {status_label}: {labels['en']}.",
        "message_ar": f"تم تغيير حالة الطلب إلى {status_label}: {labels['ar']}.",
    }


def build_registration_otp_notification(otp_code: str) -> dict[str, str]:
    """Build notification content for registration OTP.

    Args:
        otp_code: The OTP code to include in the message

    Returns:
        Dictionary with title_en, title_ar, message_en, message_ar
    """
    expires_in_minutes = getattr(settings, "OTP_EXPIRES_IN_MINUTES", 10)
    return {
        "title_en": "Verify Your Email - Registration Code",
        "title_ar": "تحقق من بريدك الإلكتروني - رمز التسجيل",
        "message_en": (
            f"Your registration verification code is: {otp_code}\n\n"
            f"This code will expire in {expires_in_minutes} minutes."
        ),
        "message_ar": (
            f"رمز التحقق من التسجيل الخاص بك هو: {otp_code}\n\n"
            f"سينتهي صلاحية هذا الرمز خلال {expires_in_minutes} دقائق."
        ),
    }


def build_login_otp_notification(otp_code: str) -> dict[str, str]:
    """Build notification content for login OTP.

    Args:
        otp_code: The OTP code to include in the message

    Returns:
        Dictionary with title_en, title_ar, message_en, message_ar
    """
    expires_in_minutes = getattr(settings, "OTP_EXPIRES_IN_MINUTES", 10)
    return {
        "title_en": "Your Login Verification Code",
        "title_ar": "رمز التحقق من تسجيل الدخول",
        "message_en": (
            f"Your login verification code is: {otp_code}\n\n"
            f"This code will expire in {expires_in_minutes} minutes.\n\n"
            "If you did not request this code, please ignore this message."
        ),
        "message_ar": (
            f"رمز التحقق من تسجيل الدخول الخاص بك هو: {otp_code}\n\n"
            f"سينتهي صلاحية هذا الرمز خلال {expires_in_minutes} دقائق.\n\n"
            "إذا لم تطلب هذا الرمز، يرجى تجاهل هذه الرسالة."
        ),
    }


def build_password_reset_otp_notification(otp_code: str) -> dict[str, str]:
    """Build notification content for password reset OTP.

    Args:
        otp_code: The OTP code to include in the message

    Returns:
        Dictionary with title_en, title_ar, message_en, message_ar
    """
    expires_in_minutes = getattr(settings, "OTP_EXPIRES_IN_MINUTES", 10)
    return {
        "title_en": "Your Password Reset Verification Code",
        "title_ar": "رمز التحقق من إعادة تعيين كلمة المرور",
        "message_en": (
            f"Your password reset verification code is: {otp_code}\n\n"
            f"This code will expire in {expires_in_minutes} minutes.\n\n"
            "If you did not request a password reset, please ignore this message."
        ),
        "message_ar": (
            f"رمز التحقق من إعادة تعيين كلمة المرور الخاص بك هو: {otp_code}\n\n"
            f"سينتهي صلاحية هذا الرمز خلال {expires_in_minutes} دقائق.\n\n"
            "إذا لم تطلب إعادة تعيين كلمة المرور، يرجى تجاهل هذه الرسالة."
        ),
    }


def build_password_changed_notification() -> dict[str, str]:
    """Build notification content for successful password change."""
    return {
        "title_en": "Your password has been changed",
        "title_ar": "تم تغيير كلمة المرور الخاصة بك",
        "message_en": (
            "This is a confirmation that your account password has been changed successfully.\n\n"
            "If you did not perform this change, please contact support immediately."
        ),
        "message_ar": (
            "هذه رسالة تأكيد بأنه تم تغيير كلمة المرور لحسابك بنجاح.\n\n"
            "إذا لم تقم بهذا التغيير، يرجى الاتصال بالدعم فوراً."
        ),
    }


def build_feedback_received_notification(feedback: Any) -> dict[str, str]:
    """Build notification content for new feedback received."""
    from django.utils import timezone

    reference_number = getattr(feedback, "reference_number", "")
    subject = getattr(feedback, "subject", "")
    sender_name = getattr(feedback, "name", "")
    created_at = getattr(feedback, "created_at", None)

    # Truncate subject to 20 characters
    if subject and len(subject) > 20:
        subject = subject[:20] + "..."

    # Format creation date
    if created_at:
        if timezone.is_aware(created_at):
            created_at = timezone.localtime(created_at)
        date_str = created_at.strftime("%Y-%m-%d %H:%M")
    else:
        date_str = ""

    # Build message with all feedback details
    parts_en = []
    parts_ar = []

    if reference_number:
        parts_en.append(f"Ref: {reference_number}")
        parts_ar.append(f"الرقم المرجعي: {reference_number}")

    if subject:
        parts_en.append(f"Subject: {subject}")
        parts_ar.append(f"الموضوع: {subject}")

    if sender_name:
        parts_en.append(f"From: {sender_name}")
        parts_ar.append(f"من: {sender_name}")

    if date_str:
        parts_en.append(f"Date: {date_str}")
        parts_ar.append(f"التاريخ: {date_str}")

    # Combine parts
    if parts_en:
        message_en = "New feedback received. " + " | ".join(parts_en)
        message_ar = "تم استلام ملاحظة جديدة. " + " | ".join(parts_ar)
    else:
        message_en = "New feedback received"
        message_ar = "تم استلام ملاحظة جديدة"

    return {
        "title_en": "New feedback received",
        "title_ar": "تم استلام ملاحظة جديدة",
        "message_en": message_en,
        "message_ar": message_ar,
    }


def build_feedback_replied_notification(feedback: Any) -> dict[str, str]:
    """Build notification content for when an existing feedback is replied to."""
    from django.utils import timezone

    reference_number = getattr(feedback, "reference_number", "")
    subject = getattr(feedback, "subject", "")
    submitter_name = getattr(feedback, "name", "")
    reply = getattr(feedback, "reply", "") or ""
    category = getattr(feedback, "category", None)

    category_en = getattr(category, "name_en", "") if category else ""
    category_ar = getattr(category, "name_ar", "") if category else ""

    created_at = getattr(feedback, "created_at", None)
    if created_at:
        if timezone.is_aware(created_at):
            created_at = timezone.localtime(created_at)
        date_str = created_at.strftime("%Y-%m-%d %H:%M")
    else:
        date_str = ""

    # Truncate subject to keep emails concise
    if subject and len(subject) > 20:
        subject = subject[:20] + "..."

    header = f"Replied to your feedback (Reference: {reference_number})."
    if category_en:
        header += f" Category: {category_en}."
    if date_str:
        header += f" Submitted: {date_str}."

    header_ar = "تم الرد على ملاحظتك. "
    if reference_number:
        header_ar += f"(الرقم المرجعي: {reference_number}). "
    if category_ar:
        header_ar += f"الفئة: {category_ar}. "
    if date_str:
        header_ar += f"تاريخ الإرسال: {date_str}."

    greeting_en = f"Dear {submitter_name}," if submitter_name else "Dear Customer,"
    greeting_ar = (
        f"عزيزي/عزيزتي {submitter_name}," if submitter_name else "عزيزي/عزيزتي العميل,"
    )

    message_en = (
        f"{greeting_en}\n\n"
        f"{header}\n"
        f"Subject: {subject}\n\n"
        f"Reply:\n{reply}\n\n"
        f"---\n"
        f"Reference: {reference_number}\n"
        f"Subject: {subject}\n"
        f"Category: {category_en}\n"
        f"Submitted: {date_str}\n"
        f"\n"
        f"Best regards,\n"
        f"Support Team"
    )

    message_ar = (
        f"{greeting_ar}\n\n"
        f"{header_ar}\n"
        f"الموضوع: {subject}\n\n"
        f"نص الرد:\n{reply}\n\n"
        f"---\n"
        f"الرقم المرجعي: {reference_number}\n"
        f"الموضوع: {subject}\n"
        f"الفئة: {category_ar}\n"
        f"تاريخ الإرسال: {date_str}\n"
        f"\n"
        f"مع خالص التحية،\n"
        f"فريق الدعم"
    )

    return {
        "title_en": "Feedback replied",
        "title_ar": "تم الرد على ملاحظتك",
        "message_en": message_en,
        "message_ar": message_ar,
    }


def _build_workflow_notification(
    notification_type: str,
    workflow_instance: Any,
    status_label: str | None = None,
) -> dict[str, str]:
    """Build workflow notification content based on type."""
    workflow_builders = {
        NotificationType.WORKFLOW_ASSIGNED: build_workflow_assigned_notification,
        NotificationType.WORKFLOW_SUBMITTED: build_workflow_submitted_notification,
        NotificationType.WORKFLOW_READY_FOR_REVIEW: build_workflow_ready_for_review_notification,
        NotificationType.WORKFLOW_APPROVED: build_workflow_approved_notification,
        NotificationType.WORKFLOW_REJECTED: build_workflow_rejected_notification,
        NotificationType.WORKFLOW_CANCELLED: build_workflow_cancelled_notification,
        NotificationType.WORKFLOW_RETURNED: build_workflow_returned_notification,
        NotificationType.WORKFLOW_REOPENED: build_workflow_reopened_notification,
    }

    builder = workflow_builders.get(notification_type)
    if builder:
        return builder(workflow_instance)

    if notification_type == NotificationType.WORKFLOW_STATUS_CHANGE:
        return build_workflow_status_change_notification(
            workflow_instance,
            status_label=status_label or "updated",
        )

    # Default fallback
    return {
        "title_en": "Notification",
        "title_ar": "إشعار",
        "message_en": "You have a new notification.",
        "message_ar": "لديك إشعار جديد.",
    }


def _build_otp_notification(
    notification_type: str,
    otp_code: str | None,
) -> dict[str, str]:
    """Build notification content for OTP-related notifications."""
    if notification_type == NotificationType.REGISTRATION_OTP:
        if otp_code:
            return build_registration_otp_notification(otp_code)
        return {
            "title_en": "Verify Your Email - Registration Code",
            "title_ar": "تحقق من بريدك الإلكتروني - رمز التسجيل",
            "message_en": "Your registration verification code has been sent.",
            "message_ar": "تم إرسال رمز التحقق من التسجيل.",
        }

    if notification_type == NotificationType.LOGIN_OTP:
        if otp_code:
            return build_login_otp_notification(otp_code)
        return {
            "title_en": "Your Login Verification Code",
            "title_ar": "رمز التحقق من تسجيل الدخول",
            "message_en": "Your login verification code has been sent.",
            "message_ar": "تم إرسال رمز التحقق من تسجيل الدخول.",
        }

    if notification_type == NotificationType.PASSWORD_RESET_OTP:
        if otp_code:
            return build_password_reset_otp_notification(otp_code)
        return {
            "title_en": "Your Password Reset Verification Code",
            "title_ar": "رمز التحقق من إعادة تعيين كلمة المرور",
            "message_en": "Your password reset verification code has been sent.",
            "message_ar": "تم إرسال رمز التحقق من إعادة تعيين كلمة المرور.",
        }

    # Fallback (should not normally be hit)
    return {
        "title_en": "Notification",
        "title_ar": "إشعار",
        "message_en": "You have a new notification.",
        "message_ar": "لديك إشعار جديد.",
    }


def build_topic_updated_notification(
    topic: Any,
    content_object: Any,
    change_type: str,
) -> dict[str, str]:
    """Build notification content for topic updates.

    Args:
        topic: ContentNode topic that was updated
        content_object: The content object that changed
        change_type: Type of change (e.g., "topic", "section", "folder")

    Returns:
        Dictionary with title_en, title_ar, message_en, message_ar
    """
    topic_name_en = getattr(topic, "name_en", "Topic")
    topic_name_ar = getattr(topic, "name_ar", "الموضوع")

    content_name_en = getattr(content_object, "name_en", "Content")
    content_name_ar = getattr(content_object, "name_ar", "المحتوى")

    def topic_message() -> dict[str, str]:
        return {
            "title_en": f"Topic Updated: {topic_name_en}",
            "title_ar": f"تم تحديث الموضوع: {topic_name_ar}",
            "message_en": f"The topic '{topic_name_en}' has been updated.",
            "message_ar": f"تم تحديث الموضوع '{topic_name_ar}'.",
        }

    def section_message() -> dict[str, str]:
        return {
            "title_en": f"Section Updated in {topic_name_en}",
            "title_ar": f"تم تحديث القسم في {topic_name_ar}",
            "message_en": (
                f"A section '{content_name_en}' in topic '{topic_name_en}' has been updated."
            ),
            "message_ar": (
                f"تم تحديث القسم '{content_name_ar}' في الموضوع '{topic_name_ar}'."
            ),
        }

    def folder_message() -> dict[str, str]:
        return {
            "title_en": f"Folder Updated in {topic_name_en}",
            "title_ar": f"تم تحديث المجلد في {topic_name_ar}",
            "message_en": (
                f"A folder '{content_name_en}' in topic '{topic_name_en}' has been updated."
            ),
            "message_ar": (
                f"تم تحديث المجلد '{content_name_ar}' في الموضوع '{topic_name_ar}'."
            ),
        }

    def dataset_message() -> dict[str, str]:
        return {
            "title_en": f"Dataset Updated in {topic_name_en}",
            "title_ar": f"تم تحديث مجموعة البيانات في {topic_name_ar}",
            "message_en": (
                f"A dataset '{content_name_en}' in topic '{topic_name_en}' "
                "has been updated."
            ),
            "message_ar": (
                f"تم تحديث مجموعة البيانات '{content_name_ar}' في الموضوع "
                f"'{topic_name_ar}'."
            ),
        }

    def kpi_message() -> dict[str, str]:
        return {
            "title_en": f"KPI Updated in {topic_name_en}",
            "title_ar": f"تم تحديث مؤشر الأداء في {topic_name_ar}",
            "message_en": (
                f"A KPI '{content_name_en}' in topic '{topic_name_en}' has been updated."
            ),
            "message_ar": (
                f"تم تحديث مؤشر الأداء '{content_name_ar}' في الموضوع '{topic_name_ar}'."
            ),
        }

    def kpi_trends_message() -> dict[str, str]:
        return {
            "title_en": f"KPI Trends Updated in {topic_name_en}",
            "title_ar": f"تم تحديث اتجاهات مؤشر الأداء في {topic_name_ar}",
            "message_en": (
                f"KPI trends '{content_name_en}' in topic '{topic_name_en}' "
                "has been updated."
            ),
            "message_ar": (
                f"تم تحديث اتجاهات مؤشر الأداء '{content_name_ar}' في الموضوع "
                f"'{topic_name_ar}'."
            ),
        }

    def dashboard_message() -> dict[str, str]:
        return {
            "title_en": f"Dashboard Updated in {topic_name_en}",
            "title_ar": f"تم تحديث لوحة المعلومات في {topic_name_ar}",
            "message_en": (
                f"A dashboard '{content_name_en}' in topic '{topic_name_en}' "
                "has been updated."
            ),
            "message_ar": (
                f"تم تحديث لوحة المعلومات '{content_name_ar}' في الموضوع "
                f"'{topic_name_ar}'."
            ),
        }

    def calendar_event_message() -> dict[str, str]:
        return {
            "title_en": f"Calendar Event Updated in {topic_name_en}",
            "title_ar": f"تم تحديث حدث التقويم في {topic_name_ar}",
            "message_en": (
                f"A calendar event '{content_name_en}' in topic '{topic_name_en}' "
                "has been updated."
            ),
            "message_ar": (
                f"تم تحديث حدث التقويم '{content_name_ar}' في الموضوع "
                f"'{topic_name_ar}'."
            ),
        }

    builders: dict[str, callable] = {
        "topic": topic_message,
        "section": section_message,
        "folder": folder_message,
        "dataset": dataset_message,
        "kpi": kpi_message,
        "kpi_trends": kpi_trends_message,
        "dashboard": dashboard_message,
        "calendar_event": calendar_event_message,
    }

    builder = builders.get(change_type)
    if builder:
        return builder()

    # Fallback
    return {
        "title_en": f"Content Updated in {topic_name_en}",
        "title_ar": f"تم تحديث المحتوى في {topic_name_ar}",
        "message_en": f"Content in topic '{topic_name_en}' has been updated.",
        "message_ar": f"تم تحديث المحتوى في الموضوع '{topic_name_ar}'.",
    }


def build_step_deadline_exceeded_notification(
    *,
    workflow_name_en: str,
    workflow_name_ar: str,
    step_name_en: str,
    step_name_ar: str,
    required_days: int,
    elapsed_days: int,
    overdue_by: int,
    application_number: str | None = None,
) -> dict[str, str]:
    """Build notification for a workflow step that has exceeded its deadline."""
    app_ref_en = f" (#{application_number})" if application_number else ""
    app_ref_ar = f" (#{application_number})" if application_number else ""

    return {
        "title_en": "Step deadline exceeded",
        "title_ar": "تم تجاوز المهلة الزمنية للخطوة",
        "message_en": (
            f"Step '{step_name_en}' in workflow '{workflow_name_en}'{app_ref_en} "
            f"has exceeded its deadline. Allowed: {required_days} business days, "
            f"elapsed: {elapsed_days}, overdue by: {overdue_by} day(s)."
        ),
        "message_ar": (
            f"خطوة '{step_name_ar}' في سير العمل '{workflow_name_ar}'{app_ref_ar} "
            f"تجاوزت المهلة المحددة. المسموح: {required_days} أيام عمل، "
            f"المنقضي: {elapsed_days}، التأخير: {overdue_by} يوم/أيام."
        ),
    }


def build_calendar_event_reminder_notification(
    event: Any,
    occurrence_date: Any,
) -> dict[str, str]:
    """Build notification content for a calendar event reminder.

    Args:
        event: CalendarEvent instance
        occurrence_date: The occurrence datetime (for recurring events)

    Returns:
        Dictionary with title_en, title_ar, message_en, message_ar
    """
    from django.utils import timezone as dj_timezone

    name_en = getattr(event, "name_en", "Event")
    name_ar = getattr(event, "name_ar", "الحدث")
    place_en = getattr(event, "place_en", "")
    place_ar = getattr(event, "place_ar", "")

    if occurrence_date:
        if dj_timezone.is_aware(occurrence_date):
            occ = dj_timezone.localtime(occurrence_date)
        else:
            occ = occurrence_date
        date_str_en = occ.strftime("%A, %B %d, %Y at %I:%M %p")
        date_str_ar = occ.strftime("%Y-%m-%d %H:%M")
    else:
        date_str_en = ""
        date_str_ar = ""

    message_en = f"Reminder: '{name_en}' is coming up."
    if date_str_en:
        message_en += f" Date and time: {date_str_en}."
    if place_en:
        message_en += f" Place: {place_en}."

    message_ar = f"تذكير: '{name_ar}' قادم قريباً."
    if date_str_ar:
        message_ar += f" التاريخ والوقت: {date_str_ar}."
    if place_ar:
        message_ar += f" المكان: {place_ar}."

    return {
        "title_en": "Calendar event reminder",
        "title_ar": "تذكير بحدث التقويم",
        "message_en": message_en,
        "message_ar": message_ar,
    }


def build_topic_content_notification(
    topic: Any,
    content_object: Any,
    notification_type: str,
) -> dict[str, str]:
    """Build notification content for topic-related content changes.

    Args:
        topic: ContentNode topic
        content_object: The content object that changed
        notification_type: Notification type string

    Returns:
        Dictionary with title_en, title_ar, message_en, message_ar
    """
    from notifications.models import NotificationType

    change_type_map = {
        NotificationType.TOPIC_UPDATED: "topic",
        NotificationType.TOPIC_SECTION_UPDATED: "section",
        NotificationType.TOPIC_FOLDER_UPDATED: "folder",
        NotificationType.TOPIC_DATASET_UPDATED: "dataset",
        NotificationType.TOPIC_KPI_UPDATED: "kpi",
        NotificationType.TOPIC_KPI_TRENDS_UPDATED: "kpi_trends",
        NotificationType.TOPIC_DASHBOARD_UPDATED: "dashboard",
        NotificationType.TOPIC_CALENDAR_EVENT_UPDATED: "calendar_event",
    }

    change_type = change_type_map.get(notification_type, "content")
    return build_topic_updated_notification(topic, content_object, change_type)


def build_notification_content(  # noqa: C901
    notification_type: str,
    *,
    template_context: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Dispatch template builder by notification type."""
    from content.models import ContentNode

    context = template_context or {}
    workflow_instance = context.get("workflow_instance")
    status_label = context.get("status_label")
    feedback = context.get("feedback")
    otp_code = context.get("otp_code")

    # Handle calendar event reminder (citizen reminder for an event)
    if notification_type == NotificationType.CALENDAR_EVENT_REMINDER:
        event = context.get("event")
        occurrence_date = context.get("occurrence_date")
        if event:
            return build_calendar_event_reminder_notification(
                event,
                occurrence_date,
            )
        return {
            "title_en": "Calendar event reminder",
            "title_ar": "تذكير بحدث التقويم",
            "message_en": "You have an upcoming calendar event.",
            "message_ar": "لديك حدث تقويم قادم.",
        }

    # Handle topic follow notifications
    if notification_type in {
        NotificationType.TOPIC_UPDATED,
        NotificationType.TOPIC_SECTION_UPDATED,
        NotificationType.TOPIC_FOLDER_UPDATED,
        NotificationType.TOPIC_DATASET_UPDATED,
        NotificationType.TOPIC_KPI_UPDATED,
        NotificationType.TOPIC_KPI_TRENDS_UPDATED,
        NotificationType.TOPIC_DASHBOARD_UPDATED,
        NotificationType.TOPIC_CALENDAR_EVENT_UPDATED,
    }:
        if context:
            content_object = context.get("content_object")
            topic_ids = context.get("topic_ids", [])

            # Get the first topic for the notification (usually there's one primary topic)
            if topic_ids and content_object:
                try:
                    topic = ContentNode.objects.get(id=topic_ids[0], type="topic")
                    return build_topic_content_notification(
                        topic,
                        content_object,
                        notification_type,
                    )
                except ContentNode.DoesNotExist:
                    pass

        # Fallback if topic not found
        return {
            "title_en": "Topic Content Updated",
            "title_ar": "تم تحديث محتوى الموضوع",
            "message_en": "Content in a topic you follow has been updated.",
            "message_ar": "تم تحديث المحتوى في موضوع تتابعه.",
        }

    # Handle step deadline exceeded
    if notification_type == NotificationType.WORKFLOW_STEP_DEADLINE_EXCEEDED:
        return build_step_deadline_exceeded_notification(
            workflow_name_en=context.get("workflow_name_en", ""),
            workflow_name_ar=context.get("workflow_name_ar", ""),
            step_name_en=context.get("step_name_en", ""),
            step_name_ar=context.get("step_name_ar", ""),
            required_days=context.get("required_days", 0),
            elapsed_days=context.get("elapsed_days", 0),
            overdue_by=context.get("overdue_by", 0),
            application_number=context.get("application_number"),
        )

    # Handle OTP notifications (registration, login, password reset)
    if notification_type in {
        NotificationType.REGISTRATION_OTP,
        NotificationType.LOGIN_OTP,
        NotificationType.PASSWORD_RESET_OTP,
    }:
        return _build_otp_notification(notification_type, otp_code)

    # Handle password changed notifications
    if notification_type == NotificationType.PASSWORD_CHANGED:
        return build_password_changed_notification()

    # Handle feedback notifications
    if notification_type == NotificationType.FEEDBACK_RECEIVED:
        return build_feedback_received_notification(feedback)
    if notification_type == NotificationType.FEEDBACK_REPLIED:
        return build_feedback_replied_notification(feedback)
    # Handle workflow notifications
    if not workflow_instance:
        return {
            "title_en": "Notification",
            "title_ar": "إشعار",
            "message_en": "You have a new notification.",
            "message_ar": "لديك إشعار جديد.",
        }

    return _build_workflow_notification(
        notification_type,
        workflow_instance,
        status_label,
    )
