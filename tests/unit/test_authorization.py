from open_civic_domain.authorization import Permission, authorize
from open_civic_domain.enums import Role


def test_viewer_cannot_manage_sources() -> None:
    assert not authorize(Role.VIEWER, Permission.SOURCE_MANAGE).allowed


def test_data_manager_can_manage_sources() -> None:
    assert authorize(Role.DATA_MANAGER, Permission.SOURCE_MANAGE).allowed
