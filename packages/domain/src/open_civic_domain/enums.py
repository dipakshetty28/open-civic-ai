from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMINISTRATOR = "administrator"
    DATA_MANAGER = "data_manager"
    ANALYST = "analyst"
    VIEWER = "viewer"
    AUDITOR = "auditor"


class SourceType(StrEnum):
    CKAN = "ckan"
    SOCRATA = "socrata"
    ARCGIS = "arcgis"
    FILE = "file"
    GENERIC_REST = "generic_rest"


class JobState(StrEnum):
    REQUESTED = "requested"
    DISCOVERING = "discovering"
    DOWNLOADING = "downloading"
    VALIDATING = "validating"
    NORMALIZING = "normalizing"
    INDEXING = "indexing"
    EVALUATING = "evaluating"
    PUBLISHING = "publishing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowState(StrEnum):
    REQUESTED = "requested"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
