from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APPLIED_MIGRATIONS = (
    "20261228111552_user_data_isolation_and_private_evidence.sql",
    "20261230082847_user_owned_cctv_camera_registry.sql",
    "20261230084247_account_scoped_remote_cctv_frame_relay.sql",
    "20261230084429_owner_folder_storage_policies_for_private_evidence.sql",
)


def test_every_applied_supabase_migration_is_versioned_in_repository():
    migration_dir = ROOT / "supabase" / "migrations"
    for name in APPLIED_MIGRATIONS:
        assert (migration_dir / name).is_file(), f"Missing applied migration: {name}"


def test_migration_versions_are_in_chronological_order():
    versions = [name.split("_", 1)[0] for name in APPLIED_MIGRATIONS]
    assert versions == sorted(versions)
