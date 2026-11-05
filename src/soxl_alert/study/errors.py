"""Exceptions of the study firewall."""


class StudyRefused(PermissionError):
    """A firewall rule refused the request (missing approval, sealed data, changed records...)."""


class EvaluationDataSealed(StudyRefused):
    """Evaluation-store data were requested outside the evaluator or the approved sample gate."""
