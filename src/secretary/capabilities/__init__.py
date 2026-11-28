"""Domain capabilities: agenda, mail, reminders, calendar proposals."""

from secretary.capabilities.agenda import (
    AgendaValidationError,
    generate_agenda,
    load_day_context,
    validate_agenda,
)
from secretary.capabilities.mail_summary import (
    MailValidationError,
    generate_mail_summary,
    validate_mail_summary,
)
from secretary.capabilities.proposals import (
    ProposalValidationError,
    apply_proposal,
    generate_proposal,
    validate_proposal,
)
from secretary.capabilities.reminders import (
    ReminderValidationError,
    default_as_of,
    generate_reminders,
    select_reminder_candidates,
    validate_reminders,
)

__all__ = [
    "AgendaValidationError",
    "MailValidationError",
    "ProposalValidationError",
    "ReminderValidationError",
    "apply_proposal",
    "default_as_of",
    "generate_agenda",
    "generate_mail_summary",
    "generate_proposal",
    "generate_reminders",
    "load_day_context",
    "select_reminder_candidates",
    "validate_agenda",
    "validate_mail_summary",
    "validate_proposal",
    "validate_reminders",
]
