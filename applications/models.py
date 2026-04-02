"""Models for the applications app."""

from typing import Any

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from cms.service_instructions.models import ServiceChoices
from core.models import BaseModel
from identity.models import Role, User
from storage_utils.backends import ProxiedS3DownloadStorage
from utils.upload import (
    external_entity_excel_filled_upload_path,
    external_entity_excel_template_upload_path,
    request_data_output_upload_path,
    researcher_proof_upload_path,
)


class ServiceApplicationBase(BaseModel):
    """Abstract base model for service applications with auto-generated application number."""

    application_number = models.CharField(
        _("Application Number"),
        max_length=12,
        unique=True,
        editable=False,
        help_text=_("Auto-generated application number in format yyyymm0001"),
    )

    class Meta:
        """Meta options."""

        abstract = True

    def save(self: "ServiceApplicationBase", *args: Any, **kwargs: Any) -> None:
        """Override save to generate application_number if not set."""
        if not self.application_number:
            self.application_number = self._generate_application_number()
        super().save(*args, **kwargs)

    @classmethod
    def _generate_application_number(cls: type["ServiceApplicationBase"]) -> str:
        """Generate application number in format yyyymm0001.

        Scans all concrete subclasses of ServiceApplicationBase to ensure
        the sequence is globally unique across all service application types.
        """
        from django.apps import apps

        now = timezone.now()
        year_month = now.strftime("%Y%m")

        # Collect all application numbers for this year-month across all
        # concrete models that inherit from ServiceApplicationBase.
        all_numbers: list[str] = []
        for model in apps.get_models():
            if issubclass(model, ServiceApplicationBase) and not model._meta.abstract:
                numbers = model.objects.filter(
                    application_number__startswith=year_month,
                ).values_list("application_number", flat=True)
                all_numbers.extend(numbers)

        # Find the max sequence number for this month
        max_number = 0
        for app_num in all_numbers:
            try:
                sequence = int(app_num[-4:])
                max_number = max(max_number, sequence)
            except (ValueError, IndexError):
                continue

        next_number = max_number + 1
        return f"{year_month}{next_number:04d}"


class ResearcherApplication(ServiceApplicationBase):
    """Application model for citizens requesting researcher capabilities."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="researcher_applications",
        verbose_name=_("User"),
    )
    reason = models.TextField(
        _("Reason for Request"),
        help_text=_("Reason for requesting researcher capabilities"),
    )
    terms_accepted = models.BooleanField(
        _("Terms Accepted"),
        default=False,
    )
    proof_document = models.FileField(
        _("Proof Document"),
        storage=ProxiedS3DownloadStorage(),
        upload_to=researcher_proof_upload_path,
        help_text=_(
            "Document or image proving the user is a researcher (e.g. certificate, ID card)",
        ),
    )
    service_instruction = models.ForeignKey(
        "cms.ServiceInstruction",
        on_delete=models.PROTECT,
        limit_choices_to={"service": ServiceChoices.TRANSFER_TO_RESEARCHER},
        help_text=_("Service instruction terms that were accepted"),
        verbose_name=_("Service Instruction"),
    )

    @property
    def workflow_status(self: "ResearcherApplication") -> str | None:
        """Get workflow status from WorkflowInstance if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(ResearcherApplication),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    class Meta:
        """Meta options."""

        verbose_name = _("Researcher Application")
        verbose_name_plural = _("Researcher Applications")
        ordering = ["-created_at"]

    def __str__(self: "ResearcherApplication") -> str:
        """Return string representation."""
        return f"{self.application_number} - {self.user}"


class RequestDataReasonChoices(models.TextChoices):
    """Reason choices for requesting statistical data."""

    STUDIES_AND_RESEARCH = "studies_and_research", _("Studies and research")
    STANDARD_COMPARISONS = "standard_comparisons", _("Standard comparisons")
    FOR_PUBLICATION = "for_publication", _("For publication")
    OTHER = "other", _("Other")


class RequestDataApplication(ServiceApplicationBase):
    """Application model for citizens requesting statistical data."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="request_data_applications",
        verbose_name=_("User"),
    )
    details = models.TextField(
        _("Details"),
        help_text=_("Detailed description of the data request"),
    )
    reason = models.CharField(
        _("Reason"),
        max_length=20,
        choices=RequestDataReasonChoices.choices,
        help_text=_("Reason for requesting the data"),
    )
    directorate = models.ForeignKey(
        "Directorate",
        on_delete=models.PROTECT,
        related_name="request_data_applications",
        verbose_name=_("Directorate"),
    )
    department = models.ForeignKey(
        "Department",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="request_data_applications",
        verbose_name=_("Department"),
        help_text=_("Set by the Directorate Manager during workflow review"),
    )
    terms_accepted = models.BooleanField(
        _("Terms Accepted"),
        default=False,
    )
    service_instruction = models.ForeignKey(
        "cms.ServiceInstruction",
        on_delete=models.PROTECT,
        limit_choices_to={"service": ServiceChoices.STATISTICAL_DATA_REQUEST},
        help_text=_("Service instruction terms that were accepted"),
        verbose_name=_("Service Instruction"),
    )

    @property
    def workflow_status(self: "RequestDataApplication") -> str | None:
        """Get workflow status from WorkflowInstance if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(RequestDataApplication),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    class Meta:
        """Meta options."""

        verbose_name = _("Request Data Application")
        verbose_name_plural = _("Request Data Applications")
        ordering = ["-created_at"]

    def __str__(self: "RequestDataApplication") -> str:
        """Return string representation."""
        return f"{self.application_number} - {self.user}"


class RequestDataApplicationOutput(BaseModel):
    """Output produced by the Department Manager for a request data application."""

    application = models.OneToOneField(
        RequestDataApplication,
        on_delete=models.CASCADE,
        related_name="output",
        verbose_name=_("Application"),
    )
    output_text = models.TextField(
        _("Output Text"),
        blank=True,
        help_text=_("Text response / notes from the Department Manager"),
    )
    is_published = models.BooleanField(
        _("Published"),
        default=False,
        help_text=_(
            "Set to True after the final approval so the applicant can see the output.",
        ),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Request Data Application Output")
        verbose_name_plural = _("Request Data Application Outputs")

    def __str__(self: "RequestDataApplicationOutput") -> str:
        """Return string representation."""
        return f"Output for {self.application.application_number}"


class RequestDataApplicationOutputAttachment(BaseModel):
    """File attachment on the output of a request data application."""

    output = models.ForeignKey(
        RequestDataApplicationOutput,
        on_delete=models.CASCADE,
        related_name="attachments",
        verbose_name=_("Output"),
    )
    file = models.FileField(
        _("File"),
        storage=ProxiedS3DownloadStorage(),
        upload_to=request_data_output_upload_path,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Output Attachment")
        verbose_name_plural = _("Output Attachments")

    def __str__(self: "RequestDataApplicationOutputAttachment") -> str:
        """Return string representation."""
        return f"Attachment {self.id} for {self.output}"


class ExternalEntityExcelApplication(ServiceApplicationBase):
    """Employee workflow: Excel templates to external liaison organizations."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="external_entity_excel_applications",
        verbose_name=_("User"),
    )
    note = models.TextField(
        _("Note"),
        help_text=_("Note submitted with the application"),
    )
    directorate = models.ForeignKey(
        "Directorate",
        on_delete=models.PROTECT,
        related_name="external_entity_excel_applications",
        verbose_name=_("Directorate"),
    )
    liaison_officer_role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="external_entity_excel_applications_as_liaison",
        verbose_name=_("Liaison officer role"),
    )

    @property
    def workflow_status(self: "ExternalEntityExcelApplication") -> str | None:
        """Get workflow status from WorkflowInstance if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(
                    ExternalEntityExcelApplication,
                ),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    class Meta:
        """Meta options."""

        verbose_name = _("External Entity Excel Application")
        verbose_name_plural = _("External Entity Excel Applications")
        ordering = ["-created_at"]

    def __str__(self: "ExternalEntityExcelApplication") -> str:
        """Return string representation."""
        return f"{self.application_number} - {self.user}"


class ExternalEntityExcelTemplateFile(BaseModel):
    """Original Excel template uploaded by the employee (step 1)."""

    application = models.ForeignKey(
        ExternalEntityExcelApplication,
        on_delete=models.CASCADE,
        related_name="template_files",
        verbose_name=_("Application"),
    )
    file = models.FileField(
        _("File"),
        storage=ProxiedS3DownloadStorage(),
        upload_to=external_entity_excel_template_upload_path,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("External Entity Excel Template File")
        verbose_name_plural = _("External Entity Excel Template Files")

    def __str__(self: "ExternalEntityExcelTemplateFile") -> str:
        """Return string representation."""
        return f"Template {self.id} for {self.application_id}"


class ExternalEntityExcelFilledFile(BaseModel):
    """Filled Excel files uploaded by the liaison officer (step 2)."""

    application = models.ForeignKey(
        ExternalEntityExcelApplication,
        on_delete=models.CASCADE,
        related_name="filled_files",
        verbose_name=_("Application"),
    )
    file = models.FileField(
        _("File"),
        storage=ProxiedS3DownloadStorage(),
        upload_to=external_entity_excel_filled_upload_path,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("External Entity Excel Filled File")
        verbose_name_plural = _("External Entity Excel Filled Files")

    def __str__(self: "ExternalEntityExcelFilledFile") -> str:
        """Return string representation."""
        return f"Filled file {self.id} for {self.application_id}"


class Directorate(BaseModel):
    """Organizational directorate that can be linked to roles."""

    name_ar = models.CharField(_("Name (Arabic)"), max_length=255, unique=True)
    name_en = models.CharField(_("Name (English)"), max_length=255, unique=True)
    is_active = models.BooleanField(
        _("Active"),
        default=True,
        help_text=_(
            "Inactive directorates are hidden from public endpoints; use deactivate instead of delete.",
        ),
    )
    roles = models.ManyToManyField(
        Role,
        related_name="directorates",
        blank=True,
        help_text=_("Roles that belong to this directorate."),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Directorate")
        verbose_name_plural = _("Directorates")
        ordering = ["name_en"]

    def __str__(self: "Directorate") -> str:
        """Return string representation."""
        return self.name_en or self.name_ar


class Department(BaseModel):
    """Organizational department within a directorate that can be linked to roles."""

    directorate = models.ForeignKey(
        Directorate,
        on_delete=models.CASCADE,
        related_name="departments",
        verbose_name=_("Directorate"),
    )
    name_ar = models.CharField(_("Name (Arabic)"), max_length=255)
    name_en = models.CharField(_("Name (English)"), max_length=255)
    is_active = models.BooleanField(
        _("Active"),
        default=True,
        help_text=_(
            "Inactive departments are hidden from public endpoints; use deactivate instead of delete.",
        ),
    )
    roles = models.ManyToManyField(
        Role,
        related_name="departments",
        blank=True,
        help_text=_("Roles that belong to this department."),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Department")
        verbose_name_plural = _("Departments")
        ordering = ["name_en"]
        constraints = [
            models.UniqueConstraint(
                fields=("directorate", "name_en"),
                name="applications_department_unique_name_en_per_directorate",
            ),
            models.UniqueConstraint(
                fields=("directorate", "name_ar"),
                name="applications_department_unique_name_ar_per_directorate",
            ),
        ]

    def __str__(self: "Department") -> str:
        """Return string representation."""
        return self.name_en or self.name_ar
